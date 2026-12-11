"""Check the archive already stored under data/. This does not download.

Run from the repo root:

    python tests/check_saved_archive.py
"""

import gzip
import json
import sys
from datetime import timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ingest"))

import ingest_readings as collector  # noqa: E402


def main() -> int:
    problems = []
    checkpoint = collector.load_checkpoint()
    if checkpoint is None:
        problems.append("checkpoint file is missing")
        _finish(problems)
        return 1

    day = collector.ARCHIVE_START
    expected_days = []
    while day <= checkpoint:
        expected_days.append(day)
        final = collector.final_path(day)
        if not final.is_file():
            problems.append(f"missing final file for {day.isoformat()}")
        elif final.stat().st_size == 0:
            problems.append(f"empty final file for {day.isoformat()}")
        else:
            try:
                with gzip.open(final, "rt", encoding="utf-8", newline="") as handle:
                    header = handle.readline()
                if not header.startswith("dateTime"):
                    problems.append(f"unexpected header for {day.isoformat()}")
            except OSError as exc:
                problems.append(f"could not open gzip for {day.isoformat()}: {exc}")
        day += timedelta(days=1)

    if collector.TEMP_ROOT.exists():
        leftovers = sorted(path.name for path in collector.TEMP_ROOT.iterdir())
        if leftovers:
            problems.append(f"temp folder is not empty: {leftovers}")

    if not collector.LOG_PATH.is_file():
        problems.append("download log is missing")
    else:
        rows = [
            json.loads(line)
            for line in collector.LOG_PATH.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        saved = {
            row["day"]
            for row in rows
            if row.get("success") and row.get("action") in {"saved", "already_saved"}
        }
        for saved_day in expected_days:
            if saved_day.isoformat() not in saved:
                problems.append(f"log has no successful attempt for {saved_day.isoformat()}")
        required = {"day", "started_at", "finished_at", "success", "error", "action", "alert"}
        for row in rows:
            missing = required - row.keys()
            if missing:
                problems.append(f"log row for {row.get('day')} is missing {sorted(missing)}")
                break

    print(f"checkpoint: {checkpoint.isoformat()}")
    print(f"final days: {len(expected_days)} ({expected_days[0].isoformat()} to {expected_days[-1].isoformat()})")
    _finish(problems)
    return 1 if problems else 0


def _finish(problems) -> None:
    if problems:
        print("PROBLEMS")
        for problem in problems:
            print(f"- {problem}")
    else:
        print("saved archive looks complete")


if __name__ == "__main__":
    raise SystemExit(main())
