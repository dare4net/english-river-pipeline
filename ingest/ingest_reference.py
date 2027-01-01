"""Save a raw daily copy of the two Environment Agency reference lists.

The lists are stations and measures. Their addresses have no date in them, so
a missed day cannot be fetched later.

The pages of a list wait in a temporary folder. The whole folder is moved to
its final place only when every page is in, so a final folder is always a
complete list. The two lists are independent: one failing does not stop or
undo the other.
"""

import gzip
import json
import shutil
import time
from datetime import date, datetime, timezone
from pathlib import Path

import requests
from requests.exceptions import ChunkedEncodingError, ConnectionError, HTTPError, Timeout

REPO_URL = "https://github.com/dare4net/english-river-pipeline"
USER_AGENT = f"ea-river-pipeline/0.1 (+{REPO_URL})"
BASE_URL = "https://environment.data.gov.uk/flood-monitoring/id"
LIST_NAMES = ("stations", "measures")
# Bigger than either list (5,563 and 7,524 rows on 2027-01-01). The stations
# API returns short pages in the middle of the list when the page size is
# smaller than the list, which would look like the last page.
PAGE_SIZE = 10_000
# The API sometimes takes over 10 seconds to answer for a whole list.
TIMEOUT_SECONDS = 60
# One try, then three retries. The wait happens before each retry.
RETRY_WAITS_SECONDS = (10, 30, 90)
REQUEST_GAP_SECONDS = 1
ALERT_AFTER_FAILURES = 3

ROOT = Path(__file__).resolve().parents[1]
DATA_ROOT = ROOT / "data"


class BadPageError(Exception):
    """The API answered, but the body is not a usable page."""


class PageFailed(Exception):
    """A page could not be fetched. The message says which page and why."""


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def utc_stamp(moment: datetime) -> str:
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def final_folder(name: str, day: date) -> Path:
    return DATA_ROOT / "raw" / name / f"fetched_date={day.isoformat()}"


def temp_folder(name: str) -> Path:
    return DATA_ROOT / "tmp" / "reference" / name


def log_path() -> Path:
    return DATA_ROOT / "state" / "reference_download_log.jsonl"


def clear_temp(name: str) -> None:
    folder = temp_folder(name)
    if folder.exists():
        shutil.rmtree(folder)


def request_page(name: str, offset: int) -> tuple[bytes, int]:
    """Ask for one page once. Return the raw body and its number of rows."""
    response = requests.get(
        f"{BASE_URL}/{name}",
        params={"_limit": PAGE_SIZE, "_offset": offset},
        headers={"User-Agent": USER_AGENT},
        timeout=TIMEOUT_SECONDS,
    )
    response.raise_for_status()
    # The body is parsed only to count rows. The raw bytes are what we save.
    try:
        row_count = len(json.loads(response.content)["items"])
    except (ValueError, KeyError, TypeError) as exc:
        raise BadPageError(f"body is not a list page: {exc!r}") from exc
    if offset == 0 and row_count == 0:
        # An empty list would otherwise be saved as today's good copy.
        raise BadPageError("the first page has no rows")
    return response.content, row_count


def should_retry(error: Exception) -> bool:
    """A 4xx will fail the same way again. The other errors may pass."""
    if isinstance(error, HTTPError):
        return error.response.status_code >= 500
    return isinstance(
        error, (Timeout, ConnectionError, ChunkedEncodingError, BadPageError)
    )


def fetch_page(name: str, offset: int) -> tuple[bytes, int]:
    """Ask for one page, trying again after each wait if the error may pass."""
    for wait in RETRY_WAITS_SECONDS:
        try:
            return request_page(name, offset)
        except Exception as exc:
            if not should_retry(exc):
                raise
            print(f"{name} offset {offset}: {exc}. Retry in {wait}s")
        time.sleep(wait)
    # The last try has no wait after it, so its error goes to the caller.
    return request_page(name, offset)


def save_page(path: Path, body: bytes) -> None:
    # mtime=0 keeps a repeat gzip of the same body byte-for-byte identical.
    path.write_bytes(gzip.compress(body, mtime=0))


def fetch_all_pages(name: str) -> tuple[int, int]:
    """Save every page to the temp folder. Return (pages, rows)."""
    folder = temp_folder(name)
    folder.mkdir(parents=True)
    page = 0
    total_rows = 0
    while True:
        offset = page * PAGE_SIZE
        try:
            body, row_count = fetch_page(name, offset)
        except Exception as exc:
            raise PageFailed(f"page {page} (offset {offset}): {exc}") from exc
        save_page(folder / f"page-{page:04d}.json.gz", body)
        page += 1
        total_rows += row_count
        if row_count < PAGE_SIZE:
            return page, total_rows
        time.sleep(REQUEST_GAP_SECONDS)


def collect_list(name: str, day: date) -> tuple[str, int, int]:
    """Save one list for one day. Return (action, pages, rows)."""
    final = final_folder(name, day)
    if final.exists():
        return "already_saved", 0, 0

    # A crash in an earlier run may have left pages behind.
    clear_temp(name)
    try:
        pages, rows = fetch_all_pages(name)
        final.parent.mkdir(parents=True, exist_ok=True)
        # One rename moves the complete set, so no half-filled final folder.
        temp_folder(name).rename(final)
    except Exception:
        clear_temp(name)
        raise
    return "saved", pages, rows


def count_recent_failures(name: str) -> int:
    """Count this list's failed runs since its last good one."""
    path = log_path()
    if not path.exists():
        return 0
    failures = 0
    for line in path.read_text(encoding="utf-8").splitlines():
        record = json.loads(line)
        if record["list"] == name:
            failures = 0 if record["success"] else failures + 1
    return failures


def log_run(record: dict) -> None:
    path = log_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record) + "\n")


def run_list(name: str, day: date) -> bool:
    """Collect one list and log the result. Return True if it is saved."""
    started_at = utc_now()
    action, pages, rows, error, alert = "failed", 0, 0, None, False
    try:
        action, pages, rows = collect_list(name, day)
        print(f"{name}: {action} (pages: {pages}, rows: {rows})")
    except Exception as exc:
        error = str(exc)
        print(f"{name}: FAILED: {error}")
        failures = count_recent_failures(name) + 1
        alert = failures >= ALERT_AFTER_FAILURES
        if alert:
            print(f"ALERT: {name} has failed {failures} runs in a row")

    log_run(
        {
            "list": name,
            "fetched_date": day.isoformat(),
            "started_at": utc_stamp(started_at),
            "finished_at": utc_stamp(utc_now()),
            "success": error is None,
            "action": action,
            "pages": pages,
            "rows": rows,
            "error": error,
            "alert": alert,
        }
    )
    return error is None


def main() -> int:
    day = utc_now().date()
    all_saved = True
    for index, name in enumerate(LIST_NAMES):
        if index > 0:
            time.sleep(REQUEST_GAP_SECONDS)
        if not run_list(name, day):
            all_saved = False
    return 0 if all_saved else 1


if __name__ == "__main__":
    raise SystemExit(main())
