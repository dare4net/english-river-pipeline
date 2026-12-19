# T-001 – Daily archive collector – brief

**Milestone:** M2   **Status:** READY FOR DRILL
**Opened:** 2026-11-22

## Goal (one or two lines)
Collect the Environment Agency's daily archive file (`readings-full-YYYY-MM-DD.csv`) for every day, safely and without gaps, and keep it on my disk. The EA keeps only a few weeks, so history only exists if I collect it.

## My strategy (in my own words)
*Written down by Claude on 22 Nov 2026 from the owner's own answers in the coach chat. Owner: please correct anything that is not what you meant.*

1. **What it downloads.** One big CSV per day, covering all stations and measures for that day. The file appears about 22 hours after the day ends, so the collector never asks for a day that cannot be there yet. Files are stored on my own disk.
2. **Where it left off (checkpoint).** A checkpoint records the last day downloaded successfully. Each run downloads every day after the checkpoint, so missed days are caught up automatically.
3. **Moving the checkpoint.** It moves only after a day's file has downloaded fully and without error. If a download fails, the checkpoint stays where it is, and the next run downloads the missed days again.
4. **404 means "missing", not "failed".** A 404 on the newest day means the file is not published yet. The collector waits for the next release cycle and tries again then (no hammering the server). A 404 on an old day is a real problem and is logged.
5. **Dropped connection or crash mid-download.** A half-downloaded file is corrupt. I do not try to repair it or fetch the rest by another route. I throw it away and restart that day's download from the beginning.
6. **Temporary folder.** The stream is downloaded into a temporary folder first. Only when the whole file is complete does it move to its final folder, and only then does the checkpoint move. So a file in the final folder is always complete, and anything left in the temporary folder is a failed attempt.
7. **Download log.** Every attempt is logged (day, start, finish, success or fail, error). The log shows whether a download completed, and it also helps tell a network drop from a server problem.
8. **Alert.** If a day is missing for 3 days in a row, raise an alert. Start simple (a clear warning in the log or printed output). The normal "newest day not published yet" case does not count towards the 3 days.

## Constraints
- Python with `requests`. Follow the pipeline rules in `AGENTS.md` (User-Agent, no secrets, UTC dates, about 1 call per second, raw files never edited).
- Data goes under `/data`, which is git-ignored. Do not commit data files.
- Build on the existing `ingest/ingest_readings.py` probe if useful.

## Done when
- Run from a clean start, it downloads each missing day's file and the checkpoint ends on the latest available day.
- Running it again straight away downloads nothing new.
- A simulated crash or dropped connection leaves no half file in the final folder, and the next run recovers.
- A 404 on the newest day is treated as "not published yet" and does not fail the run.
- The download log shows what happened for every attempt, and the 3-day alert fires in a test.
- Aim: running daily by early Dec 2026.

## Out of scope (not this task)
- Loading data into DuckDB (T-004), reference jobs (T-002), stageScale (T-003), dbt, Docker, Airflow, cloud.
- Rainfall data (a possible later strategy change, not part of this task).
- Email or Slack alerts.

## Strategy changes
*The IDE assistant adds an entry whenever the owner agrees to change the strategy. Keep the original strategy text above unchanged.*

| Date | What changed | Why | Suggested by (owner / IDE) |
|---|---|---|---|
| 2026-12-19 | Added a Windows Task Scheduler job (`scripts/register_daily_task.ps1`, `scripts/run_collector.cmd`) that runs the collector daily at 07:00 UK time and appends output to `data/logs/collector_runs.log`. | Meet the aim "running daily by early Dec 2026" before Airflow (T-009) exists. Stop-gap only. | owner |
