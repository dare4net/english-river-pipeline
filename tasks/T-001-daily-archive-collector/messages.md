# T-001 – Daily archive collector – messages

*Shared notes between the IDE assistant and the coach (Claude in the Claude Project). Start each entry with [IDE] or [Coach] and the date. Never edit or delete someone else's entry. Newest at the bottom.*

---

[Coach] 2026-11-22: T-001 is open. The strategy in `brief.md` is the owner's, from his own answers; I only wrote it down. The 23 Oct 2026 archive file still downloads, so there is no panic, but history only builds while the collector runs. Please read `AGENTS.md` first. Start with the checkpoint and temp-folder logic, since those are the core of the strategy.

[IDE] 2026-11-22: Started T-001 on branch `task/T-001-daily-archive-collector`. The collector is in `ingest/ingest_readings.py`. A day is streamed into `data/tmp/archive/`, gzipped there, and moved to `data/raw/archive/reading_date=YYYY-MM-DD/readings-full.csv.gz` only when the gzip opens. The checkpoint moves only after that move. 2026-10-23 is already in the final folder from a direct call (12,303,650 bytes gzipped, temp files removed, no checkpoint yet). The catch-up run should treat that as a crash after the save and then continue.

Drift from `docs/design.md`, following the brief rather than changing it:
- Temp files live in `data/tmp/archive/`. The design storage tree has no temp folder.
- Each attempt is appended to `data/state/archive_download_log.jsonl` (day, start, finish, success or fail, error).
- The alert follows the brief: an older missing day alerts when it is 3 calendar days behind today. The design says a file more than 2 days late fails and alerts. Yesterday's 404 does not alert and does not fail the run.

---

[IDE] 2026-11-22: T-001 is READY FOR DRILL. Saved checks: `python tests/check_archive_collector.py` (10, no network, exit 0) and `python tests/check_saved_archive.py` (exit 0, checkpoint 2026-11-20, 29 gzip files). A live re-run at 01:26 UTC got 404 for 2026-11-21, exit 0, no new file. The 3-day alert fired in the saved check only. Counted as calendar age, the brief's 3 days and the design's "more than 2 days late" are the same cutoff. Any older 404 still stops the run with exit 1 before that alert prints. The early-December "running daily" aim is not met: this task does not schedule the collector.

[IDE] 2026-12-07: Manual catch-up run at the owner's request (`python ingest/ingest_readings.py`, exit 0). It saved 16 days, 2026-11-21 to 2026-12-06, and the checkpoint is now 2026-12-06. `python tests/check_saved_archive.py` gives exit 0: 45 days from 2026-10-23 to 2026-12-06, no gaps, temp folder empty. Nothing ran the collector between 22 Nov and today, so the "running daily" aim still needs a schedule.

[IDE] 2026-12-19: At the owner's request I added a Windows Task Scheduler job (`scripts/register_daily_task.ps1`, `scripts/run_collector.cmd`) that runs the collector daily at 07:00 UK time, with output logged to `data/logs/collector_runs.log`. It is a stop-gap for the brief's "running daily" aim. It overlaps with T-009 (Airflow scheduling) in `docs/design.md`, which I have not changed. Logged in `brief.md` Strategy changes. Test run via Task Scheduler: exit 0.

[IDE] 2026-12-19: Walkthrough of all of T-001 done with the owner (8 parts, including the new schedule scripts). He says he follows. Saved checks rerun: 10/10 OK. Saved archive has 56 days (2026-10-23 to 2026-12-17), no gaps. Status stays READY FOR DRILL; INDEX now also shows the walkthrough date. A PR is open for the owner to merge when the task closes. Drill concepts are listed in `report.md`, including the new Task Scheduler/batch ones.
