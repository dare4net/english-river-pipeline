# T-001 – Daily archive collector – report

*Written by the IDE assistant, appended as the task goes. Newest at the bottom.*

## Files changed and why
- `ingest/ingest_readings.py` — replaced the one-off archive probe with the daily collector. The URL is the one the probe already called. The collector streams a day into `data/tmp/archive/`, gzips it there, and moves `readings-full.csv.gz` to `data/raw/archive/reading_date=YYYY-MM-DD/` only after that gzip opens. The checkpoint at `data/state/archive_checkpoint.json` is written only after that move.

## Commands run
```
git checkout -b task/T-001-daily-archive-collector
python -c "import requests; print(requests.__version__)"
```
`requests` 2.32.5. Python 3.14.2.

Local checks (checkpoint round-trip, missing-day list, 3-day alert, gzip publish, and a dropped download that must leave no final file) were piped to `python -`. All passed.

```
python -c "import requests; r = requests.get('https://environment.data.gov.uk/flood-monitoring/archive/readings-full-2026-10-23.csv', headers={'User-Agent': 'ea-river-pipeline/0.1 (+https://github.com/dare4net/english-river-pipeline)'}, stream=True, timeout=30); print(r.status_code, r.headers.get('Content-Length')); r.close()"
```
Status 200, content-length 146741739.

Then `collect_day(date(2026, 10, 23))` through `python -`:
- action `saved`
- final file `data/raw/archive/reading_date=2026-10-23/readings-full.csv.gz` (12303650 bytes)
- 16.1 seconds
- temp csv and temp gz gone
- checkpoint file not created
- first line: `dateTime,date,measure,station,label,stationReference,parameter,qualifier,datumType,period,unitName,valueType,value`

The catch-up command is running next, from no checkpoint. 23 Oct is already in the final folder, so that run should keep it and move the checkpoint, then download the later days.

## Concepts, libraries and functions used
- `requests.get(..., stream=True, timeout=30)` and `response.iter_content` to stream a download to disk
- `User-Agent: ea-river-pipeline/0.1 (+https://github.com/dare4net/english-river-pipeline)`
- `gzip.GzipFile(..., mtime=0)` then `Path.replace` to move the finished gzip into place
- `json` checkpoint `{"last_day": "YYYY-MM-DD"}`, written to a temp file and replaced
- `pathlib.Path`, `datetime.now(timezone.utc)`, `date.isoformat`
- retry timeouts, `ConnectionError`, `ChunkedEncodingError`, and HTTP 5xx, with waits of 10s, 30s, 90s
- one-second gap between days
- append-only JSON lines log at `data/state/archive_download_log.jsonl`

## What failed, and what fixed it
- The first shell command could not start: this machine has no workspace sandbox backend. Re-ran the same checks with the sandbox off. The collector itself has not failed a run.

## Decisions and why
- Kept the collector in `ingest/ingest_readings.py`. The brief says to build on that probe, and not to add files it does not ask for.
- Final path and checkpoint shape follow `docs/design.md`. The temp folder is `data/tmp/archive/` because the brief requires one and the design does not name it.
- No checkpoint means start at 2026-10-23, the archive start in the design.
- A 404 on yesterday UTC is "not published yet": log it, exit 0, leave the checkpoint. A 404 on an older day is a real gap: log it, exit 1, do not move the checkpoint.
- The alert fires when that older day is 3 calendar days behind today. The brief says 3 days. The design says "more than 2 days late". Yesterday never counts.
- If the final gzip is already there, skip the download and still allow the checkpoint to move. That is the crash after the move and before the checkpoint.
- `mtime=0` so gzipping the same CSV twice produces the same bytes.

## Open issues / things the owner should know
- 23 Oct was saved on purpose before any checkpoint existed, so the catch-up can show the recovery path. The historical catch-up result is not in this entry yet.
- Live 5xx retries have not happened yet. The wait times are in the code, untested against a real 500.
- A second run will still ask for yesterday if that file is not published. It should not save a new file.

## 2026-11-22 catch-up result
Command: `python -u ingest/ingest_readings.py` (about 9.6 minutes, exit 0).

- Checkpoint started as none. 23 Oct was `already_saved` (the file from the earlier direct call) and the checkpoint moved to that day before anything else was downloaded.
- Saved 24 Oct through 20 Nov. 29 day folders in `data/raw/archive/`. Checkpoint is `{"last_day": "2026-11-20"}`.
- 21 Nov returned 404, logged as `not published yet`, no alert, exit 0. The checkpoint stayed on 20 Nov.
- Temp folder was empty afterwards.

Immediate second run, same command, exit 0:
```
checkpoint: 2026-11-20
downloading 2026-11-21
2026-11-21 is not published yet
```
No new file. It still asks for yesterday, because that file is not published yet. The log has two `not_published` lines for 21 Nov.

Still open: a live HTTP 500 has not been seen, so the 10s/30s/90s retries are untested against a real server error. The 3-day alert has only been checked with fixed dates, not by a real missing older day.

## 2026-11-22 finishing checks

The checks that had been piped into `python -` are now files. They can be run again from the repo root.

### Files changed and why
- `tests/check_archive_collector.py` — the behaviour checks, using a temporary folder so the real `data/` archive is not touched. No network.
- `tests/check_saved_archive.py` — reads the archive already on disk. No download.
- `tasks/INDEX.md` — T-001 set to READY FOR DRILL.
- `tasks/T-001-daily-archive-collector/brief.md` — status line set to READY FOR DRILL. The strategy text is unchanged.
- `tasks/T-001-daily-archive-collector/messages.md` — note for the coach.

### Commands run
```
python tests/check_archive_collector.py
```
10 checks, 0.153s, exit 0.

```
python tests/check_saved_archive.py
```
Exit 0. Checkpoint `2026-11-20`. 29 final files, `2026-10-23` to `2026-11-20`. Each gzip opens and the first line starts with `dateTime`. Temp folder empty. The log has a successful attempt for every one of those days.

```
python -u ingest/ingest_readings.py
```
Exit 0 at `2026-11-22T01:26:55Z`. Output:
```
checkpoint: 2026-11-20
downloading 2026-11-21
2026-11-21 is not published yet
```
Day folders stayed at 29. Checkpoint stayed on `2026-11-20`. The log grew from 31 lines to 32. The new line is `action: not_published`, `alert: false`.

### Concepts, libraries and functions used
- `unittest.TestCase`, `tempfile.TemporaryDirectory`
- Replacing `load_checkpoint`, `save_checkpoint` and `log_attempt` default arguments. A default is stored when the function is defined, so changing `CHECKPOINT_PATH` afterwards does not change calls that omit the path.
- Replacing `time.sleep` with a list append, so the checks record waits of 10, 30 and 90 seconds without pausing.
- Replacing `_stream_once` to simulate a saved file, a 404, a dropped connection (`ChunkedEncodingError`), HTTP 500 and HTTP 400.
- `gzip.open` to read the first line of each saved archive file.

### What failed, and what fixed it
- Nothing in these checks failed.

### Done when
- Clean start, each missing day saved, checkpoint on the latest available day. **Met.** The catch-up run did this, and `check_saved_archive.py` confirms the 29 files and the checkpoint. `test_clean_start_then_second_run_saves_nothing_new` does it again on a temporary folder.
- Running it again downloads nothing new. **Met.** The live re-run added no file. It did ask for 21 Nov again, because that file is still unpublished. When every day through yesterday is already saved, the check shows the second run does not call the download at all.
- A simulated crash or dropped connection leaves no half file, and the next run recovers. **Met in the saved check, not against a real network drop.** `test_dropped_connection_leaves_no_final_file_and_the_next_run_recovers` writes `HALF-FILE`, raises a dropped connection, retries 3 times (waits 10, 30, 90), leaves no temp file and no final file, and keeps the checkpoint unset. The next run saves 23 Oct and 24 Oct. `test_crash_after_the_move_and_before_the_checkpoint_resumes` finds a finished gzip, logs `already_saved`, and does not download that day again.
- A 404 on the newest day does not fail the run. **Met.** Live re-run exited 0. `test_newest_day_404_does_not_fail_and_second_run_adds_no_file` checks the same path.
- The log shows every attempt, and the 3-day alert fires in a test. **Met for the runs we have, and the alert fired in the saved check.** `test_older_404_fires_the_three_day_alert_and_stops` uses today 22 Nov and a missing 19 Nov, prints `ALERT: 2026-11-19 is still missing after 3 days`, returns exit 1, and does not move the checkpoint. No real older day has 404'd, so the alert has not fired on the live archive.
- Aim: running daily by early Dec 2026. **Not met.** Nothing in this task starts the collector each morning. Scheduling is a later task. The collector is ready to run by hand.

### Decisions and why
- The checks use `unittest` from the standard library. The brief does not add a test dependency, and the finishing rule asks for test files.
- The retry check raises a pretend HTTP 500. It proves the code retries 4 attempts with those three waits. It does not prove the Environment Agency returns 500.

### Open issues / things the owner should know
- A live HTTP 500, and a real dropped connection, are still unseen.
- The 3-day alert has not fired on a real missing day.
- Any 404 older than yesterday stops the run with exit code 1, even when the alert has not fired. On 22 Nov a missing 20 Nov would fail the run and would not print ALERT (it is 2 calendar days behind). A missing 19 Nov would fail and print ALERT. The brief's "3 days" and the design's "more than 2 days late" are the same cutoff. Yesterday never alerts and does not fail the run.
- The collector does not re-download a day that is already in the final folder or already in the checkpoint. The design's "re-running a day re-saves the same data" is met by leaving that file in place, not by fetching it again.
- A crash in the moment after the checkpoint is written and before the log line is appended would leave a saved day with no log line. The next run would not log it either, because that day is no longer missing. This has not happened.
- `data/tmp/archive/` and `data/state/archive_download_log.jsonl` are not named in `docs/design.md`. They come from the brief.

## Catch-up run, 2026-12-19

Command: `python -u ingest/ingest_readings.py` (exit 0).

- Checkpoint before the run: 2026-12-06.
- Saved 11 days, 2026-12-07 to 2026-12-17, each in `data/raw/archive/reading_date=YYYY-MM-DD/readings-full.csv.gz`.
- 2026-12-18 (yesterday UTC) returned 404 and was logged as "not published yet". The run still exited 0, as designed.
- Checkpoint after the run: 2026-12-17.

## Daily schedule (Windows Task Scheduler), 2026-12-19

The owner asked for the collector to run daily by itself. Logged as a strategy change in `brief.md`.

Files added:
- `scripts/run_collector.cmd`: runs the collector from the repo root, appends all output to `data/logs/collector_runs.log` (git-ignored with `/data`), and passes on the exit code.
- `scripts/register_daily_task.ps1`: registers the task `EnglishRiverPipeline-ArchiveCollector`. `-Force` makes it safe to run again (replaces the task).

Commands run:
```
powershell -ExecutionPolicy Bypass -File scripts\register_daily_task.ps1
Start-ScheduledTask -TaskName "EnglishRiverPipeline-ArchiveCollector"
Get-ScheduledTaskInfo -TaskName "EnglishRiverPipeline-ArchiveCollector"
```
Test run: LastTaskResult 0. The log showed checkpoint 2026-12-17, 2026-12-18 not published yet, exit code 0. Next run 07:00.

Concepts (for the drill): Windows Task Scheduler cmdlets (`New-ScheduledTaskAction`, `New-ScheduledTaskTrigger -Daily`, `New-ScheduledTaskSettingsSet`, `Register-ScheduledTask -Force`), batch file basics (`%~dp0` = the script's own folder, `>>` append, `2>&1` send errors to the same log, `exit /b %errorlevel%`), exit codes as the signal a scheduler reads.

Decisions:
- 07:00 local, not 06:00: Task Scheduler uses UK local time, so 07:00 is never earlier than the design's 06:00 UTC (GMT or BST).
- `StartWhenAvailable`: if the PC is off or asleep at 07:00, the task runs at the next chance. The checkpoint catches up the missed days.
- `MultipleInstances IgnoreNew`: two collectors never write the same files at once.
- `python` from PATH, not a hard-coded path, so no personal path is committed.

Open issues:
- Runs only while the owner is logged in (no stored password). A run missed at 07:00 happens at the next login.
- A console window may flash briefly when it runs.
- The ALERT line only goes to the log file. Nobody is notified (email/Slack is out of scope).
- To remove: `Unregister-ScheduledTask -TaskName "EnglishRiverPipeline-ArchiveCollector" -Confirm:$false`.

## Finish, 2026-12-19

Commands run:
```
python tests/check_archive_collector.py   # Ran 10 tests, OK
python tests/check_saved_archive.py       # checkpoint 2026-12-17, 56 days 2026-10-23 to 2026-12-17, exit 0
```

Done-criteria:
- Clean start downloads each missing day, checkpoint on the latest available day: **met** (saved check + live runs).
- Re-run downloads nothing new: **met**.
- Simulated crash or dropped connection leaves no half file, next run recovers: **met in the saved check**, not tested against a real network drop.
- 404 on the newest day = "not published yet", run does not fail: **met** (live runs on 22 Nov, 7 Dec and 19 Dec, all exit 0).
- Log shows every attempt, 3-day alert fires in a test: **met** (alert tested only in the saved check, never live).
- Aim "running daily by early Dec 2026": **met late**, on 19 Dec, with the Task Scheduler stop-gap.

Walkthrough: done with the owner on 2026-12-19, in 8 parts (entry point, `run`, checkpoint, `collect_day`, download and retries, gzip and safe move, log and alert, schedule scripts). The owner said he follows.

Status note: `tasks/INDEX.md` already said READY FOR DRILL on 2026-11-22, before the walkthrough. The walkthrough date has now been added there.

Open issues (still current):
- The schedule runs only while the owner is logged in. Alerts go only to the log file.
- An older 404 stops the run with exit 1 even before the 3-day alert threshold. It does not skip ahead.
- T-009 should replace the Task Scheduler job when Airflow exists.

## Schedule check, 2026-12-26

Checked `Get-ScheduledTaskInfo`, `data/logs/collector_runs.log`, `data/state/archive_download_log.jsonl` and `python tests/check_saved_archive.py`.

- Scheduled runs on 19, 20, 22, 23, 25 and 26 Dec. None on 21 or 24 Dec (the PC was presumably off or not logged in). The next run caught up each time. Last result 0, next run 27 Dec 07:00.
- Checkpoint 2026-12-24. Saved archive: 63 days, 2026-10-23 to 2026-12-24, no gaps. Temp folder empty.
- **A real interruption happened, and the collector recovered.** The 22 Dec run started at 07:13 local (late, as the PC was not available at 07:00). It saved 2026-12-19 at 18:51 UTC, so the PC probably slept in between. It was then stopped (`^C` in the log, no exit-code line) while downloading 2026-12-20. On 23 Dec the next run found no leftover temp file and no half file in the final folder, saved 2026-12-20 and 2026-12-21, and moved on. This is the first real-world check of the crash path. Before this, the crash path was only simulated.
- Open issue: a run that is killed (not an exception) writes no log line for the day it was on. The JSONL log has no record of the interrupted 2026-12-20 attempt. Only `collector_runs.log` shows it. This is a known limit of logging after the attempt finishes. It has not been changed.
