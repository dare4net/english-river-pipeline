"""Download the Environment Agency daily readings archive.

A day is streamed into a temporary folder and gzipped there. It is moved into
the final folder only when that gzip is complete. The checkpoint moves only
after that, so a file in the final folder is always a full day, and a crash
leaves the checkpoint on the last finished day.

The archive URL comes from the earlier probe in this file.
"""

import gzip
import json
import shutil
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import requests
from requests.exceptions import ChunkedEncodingError, ConnectionError, HTTPError, Timeout

REPO_URL = "https://github.com/dare4net/english-river-pipeline"
USER_AGENT = f"ea-river-pipeline/0.1 (+{REPO_URL})"
ARCHIVE_URL = (
    "https://environment.data.gov.uk/flood-monitoring/archive/"
    "readings-full-{day}.csv"
)
# First day the archive still had when this collector was written.
ARCHIVE_START = date(2026, 10, 23)
TIMEOUT_SECONDS = 30
# One try, then three retries. The wait happens before each retry.
RETRY_WAITS_SECONDS = (10, 30, 90)
# The brief asks for about one call per second. This gap is between days.
REQUEST_GAP_SECONDS = 1
# A missing older day raises an alert once it is this many calendar days behind.
ALERT_AFTER_DAYS = 3

ROOT = Path(__file__).resolve().parents[1]
DATA_ROOT = ROOT / "data"
FINAL_ROOT = DATA_ROOT / "raw" / "archive"
TEMP_ROOT = DATA_ROOT / "tmp" / "archive"
STATE_ROOT = DATA_ROOT / "state"
CHECKPOINT_PATH = STATE_ROOT / "archive_checkpoint.json"
LOG_PATH = STATE_ROOT / "archive_download_log.jsonl"


class NotPublished(Exception):
    """The archive returned 404 for this day."""

    def __init__(self, day: date):
        self.day = day
        super().__init__(f"{day.isoformat()} was not published")


class TransientDownloadError(Exception):
    """A download that should be tried again from the start."""


def utc_today() -> date:
    return datetime.now(timezone.utc).date()


def utc_stamp(moment: datetime) -> str:
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def final_path(day: date) -> Path:
    return FINAL_ROOT / f"reading_date={day.isoformat()}" / "readings-full.csv.gz"


def temp_csv_path(day: date) -> Path:
    return TEMP_ROOT / f"readings-full-{day.isoformat()}.csv"


def temp_gz_path(day: date) -> Path:
    return TEMP_ROOT / f"readings-full-{day.isoformat()}.csv.gz"


def clear_temp(day: date) -> None:
    """Drop a half-finished day. The next attempt starts from the beginning."""
    for path in (temp_csv_path(day), temp_gz_path(day)):
        path.unlink(missing_ok=True)


def load_checkpoint(path: Path = CHECKPOINT_PATH) -> date | None:
    if not path.exists():
        return None
    raw = json.loads(path.read_text(encoding="utf-8"))
    return date.fromisoformat(raw["last_day"])


def save_checkpoint(day: date, path: Path = CHECKPOINT_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    # Write aside and replace, so a crash cannot leave a half-written checkpoint.
    temporary = path.with_suffix(".json.tmp")
    temporary.write_text(
        json.dumps({"last_day": day.isoformat()}) + "\n",
        encoding="utf-8",
    )
    temporary.replace(path)


def iter_missing_days(last_day: date | None, today: date):
    """Days after the checkpoint, up to yesterday UTC.

    Yesterday is the newest day that might exist. The file appears about 22
    hours after the day ends, so yesterday often 404s. That case is handled
    by the caller and is not a failure.
    """
    start = ARCHIVE_START if last_day is None else last_day + timedelta(days=1)
    yesterday = today - timedelta(days=1)
    day = start
    while day <= yesterday:
        yield day
        day += timedelta(days=1)


def should_alert_for_missing_day(missing_day: date, today: date) -> bool:
    """True when an older day is still missing three calendar days later.

    Yesterday is "not published yet" and must not raise this alert. A gap of
    three days matches the brief. The design text says "more than 2 days late".
    """
    if missing_day >= today - timedelta(days=1):
        return False
    return (today - missing_day).days >= ALERT_AFTER_DAYS


def log_attempt(
    day: date,
    started_at: datetime,
    finished_at: datetime,
    success: bool,
    error: str | None,
    action: str,
    alert: bool,
    path: Path = LOG_PATH,
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    record = {
        "day": day.isoformat(),
        "started_at": utc_stamp(started_at),
        "finished_at": utc_stamp(finished_at),
        "success": success,
        "error": error,
        "action": action,
        "alert": alert,
    }
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record) + "\n")


def _is_server_error(exc: HTTPError) -> bool:
    response = exc.response
    return response is not None and 500 <= response.status_code <= 599


def _stream_once(day: date, destination: Path) -> int:
    url = ARCHIVE_URL.format(day=day.isoformat())
    headers = {"User-Agent": USER_AGENT}
    with requests.get(
        url,
        headers=headers,
        stream=True,
        timeout=TIMEOUT_SECONDS,
    ) as response:
        if response.status_code == 404:
            raise NotPublished(day)
        response.raise_for_status()
        written = 0
        with destination.open("wb") as handle:
            for chunk in response.iter_content(chunk_size=1024 * 1024):
                if not chunk:
                    continue
                handle.write(chunk)
                written += len(chunk)
        if written == 0:
            raise TransientDownloadError(f"empty body for {day.isoformat()}")
        return written


def download_to_temp(day: date) -> int:
    """Stream the CSV into the temp folder. A failed attempt is deleted."""
    destination = temp_csv_path(day)
    destination.parent.mkdir(parents=True, exist_ok=True)
    attempts = 1 + len(RETRY_WAITS_SECONDS)
    last_error: Exception | None = None

    for attempt in range(1, attempts + 1):
        if attempt > 1:
            wait = RETRY_WAITS_SECONDS[attempt - 2]
            print(
                f"retry {attempt - 1} for {day.isoformat()} "
                f"in {wait}s after {last_error}"
            )
            time.sleep(wait)
        # A partial file from the previous try is corrupt. Start again.
        destination.unlink(missing_ok=True)
        try:
            return _stream_once(day, destination)
        except NotPublished:
            destination.unlink(missing_ok=True)
            raise
        except (Timeout, ConnectionError, ChunkedEncodingError, TransientDownloadError) as exc:
            destination.unlink(missing_ok=True)
            last_error = exc
        except HTTPError as exc:
            destination.unlink(missing_ok=True)
            if not _is_server_error(exc):
                raise
            last_error = exc

        if attempt == attempts:
            raise last_error

    raise last_error


def publish_from_temp(day: date) -> Path:
    """Gzip the temp CSV and move it into the final folder.

    The gzip is written in the temp folder first. The final folder receives
    the file only after that gzip can be opened.
    """
    csv_path = temp_csv_path(day)
    gz_temp = temp_gz_path(day)
    gz_temp.unlink(missing_ok=True)
    # mtime=0 keeps a repeat gzip of the same CSV byte-for-byte identical.
    with csv_path.open("rb") as src, gz_temp.open("wb") as raw:
        with gzip.GzipFile(fileobj=raw, mode="wb", mtime=0) as dst:
            shutil.copyfileobj(src, dst, length=1024 * 1024)

    with gzip.open(gz_temp, "rb") as check:
        if check.read(1) == b"":
            gz_temp.unlink(missing_ok=True)
            raise TransientDownloadError(f"gzip for {day.isoformat()} was empty")

    final = final_path(day)
    final.parent.mkdir(parents=True, exist_ok=True)
    gz_temp.replace(final)
    csv_path.unlink(missing_ok=True)
    return final


def collect_day(day: date) -> str:
    """Save one day. Return 'saved' or 'already_saved'.

    'already_saved' covers a crash after the move and before the checkpoint:
    the final file is complete, so the caller can move the checkpoint without
    downloading again.
    """
    final = final_path(day)
    if final.is_file() and final.stat().st_size > 0:
        return "already_saved"
    if final.exists():
        final.unlink()

    clear_temp(day)
    try:
        download_to_temp(day)
        publish_from_temp(day)
    except Exception:
        clear_temp(day)
        raise
    return "saved"


def run(today: date | None = None) -> int:
    """Download every missing day. Return 0 when the run can stop cleanly."""
    today = utc_today() if today is None else today
    yesterday = today - timedelta(days=1)
    last_day = load_checkpoint()
    print(f"checkpoint: {last_day.isoformat() if last_day else 'none'}")

    days = list(iter_missing_days(last_day, today))
    if not days:
        print("nothing new to download")
        return 0

    for index, day in enumerate(days):
        if index > 0:
            time.sleep(REQUEST_GAP_SECONDS)
        started_at = datetime.now(timezone.utc)
        print(f"downloading {day.isoformat()}")
        try:
            action = collect_day(day)
        except NotPublished:
            finished_at = datetime.now(timezone.utc)
            if day == yesterday:
                log_attempt(
                    day,
                    started_at,
                    finished_at,
                    success=False,
                    error="not published yet",
                    action="not_published",
                    alert=False,
                )
                print(f"{day.isoformat()} is not published yet")
                return 0
            alert = should_alert_for_missing_day(day, today)
            log_attempt(
                day,
                started_at,
                finished_at,
                success=False,
                error="404 on an older day",
                action="missing",
                alert=alert,
            )
            if alert:
                age = (today - day).days
                print(f"ALERT: {day.isoformat()} is still missing after {age} days")
            else:
                print(f"missing older day {day.isoformat()}")
            return 1
        except Exception as exc:
            finished_at = datetime.now(timezone.utc)
            log_attempt(
                day,
                started_at,
                finished_at,
                success=False,
                error=str(exc),
                action="failed",
                alert=False,
            )
            print(f"failed {day.isoformat()}: {exc}")
            return 1

        # The final file is in place. This is the only place the checkpoint moves.
        save_checkpoint(day)
        finished_at = datetime.now(timezone.utc)
        log_attempt(
            day,
            started_at,
            finished_at,
            success=True,
            error=None,
            action=action,
            alert=False,
        )
        print(f"{action} {day.isoformat()} -> {final_path(day)}")

    return 0


def main() -> int:
    return run()


if __name__ == "__main__":
    raise SystemExit(main())
