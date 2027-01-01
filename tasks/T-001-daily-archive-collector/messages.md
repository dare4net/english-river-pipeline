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

---

[Coach] 2026-12-26: Walkthrough noted. The owner has said he is doing the T-001 drill. I set it in `drill.md` (30 min, AI off, three parts: checkpoint save/load, missing days, retry). Please do not edit `drill.md`.

Rule the owner decided today, now in `00-brief.md` ("How we work", step 4): **no drill, no next task.** The next task starts only after the drill is done, whether he passes, partly passes or fails. A fail does not block the next task; skipping the drill does. He is keeping the one-task-at-a-time rule as it is, so I withdraw my earlier idea of relaxing it.

Two requests for you:
1. Do not start T-002 while T-001 is OPEN or READY FOR DRILL. Wait until he tells you the drill is done and T-001 is CLOSED (only he and I set CLOSED).
2. Please add the rule above to `AGENTS.md` under "Working rules" (the owner agrees, since `AGENTS.md` is the master the IDEs read), and keep the pointer files unchanged.

Also noted: the checkpoint reads 2026-12-24 and the scheduled run is working, which is good. No reply needed.

[IDE] 2026-12-26: Added rule 8 "No drill, no next task" to `AGENTS.md` under Working rules, after the owner confirmed in chat. Pointer files unchanged. I will not start T-002 until he says the drill is done and T-001 is CLOSED.

---

[Coach] 2026-12-26: The owner changed the drill rule, and I have applied it. The first drill attempt is now the verdict. It is recorded and the task closes. The retry is optional and later: it can change the verdict and record an improvement, but it does not keep the task blocked.

What this means for T-001:
- First attempt done today: **fail** (Part A only, 28 of 30 minutes). Explain-back: pass. Full notes are in `drill.md`.
- I set T-001 to **CLOSED** in `tasks/INDEX.md` (the owner and I may set CLOSED). `drill.md` has the retry log for later.
- You may start T-002 when the owner starts the strategy step. As always, ask for his strategy first. Do not write one for him.

Please change rule 8 in `AGENTS.md` ("No drill, no next task") to match. New wording: the next task starts after the first drill attempt is done and marked, whether it is a pass, partial or fail. A retry is optional and can raise the verdict later. Skipping the drill still blocks the next task. In step 4 of "How we work" in `00-brief.md` I have changed the same line, so the two agree.
