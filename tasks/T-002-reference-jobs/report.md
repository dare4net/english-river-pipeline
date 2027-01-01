# T-002 – Reference jobs (stations and measures) – report

*Written by the IDE assistant, appended as the task goes. Newest at the bottom.*

## Files changed and why
- `ingest/ingest_reference.py` (new): the job. Fetches both lists, page by page, and saves them raw.
- `tests/check_reference_job.py` (new): 11 offline checks, including the simulated failures from "Done when".
- `scripts/run_reference.cmd` (new): runs the job once and keeps its output in `data/logs/reference_runs.log`.
- `scripts/register_reference_task.ps1` (new): registers the daily 07:30 Windows task.
- `AGENTS.md`: rule 8 reworded, as the coach asked on 2026-12-26.
- `tasks/INDEX.md`: T-002 set to OPEN.
- `brief.md`: two entries under "Strategy changes".

## Commands run
```
python tests/check_reference_job.py
python tests/check_archive_collector.py
powershell -ExecutionPolicy Bypass -File scripts\register_reference_task.ps1
Start-ScheduledTask EnglishRiverPipeline-ReferenceJob
python ingest\ingest_reference.py
```
Before building, the live API was probed with `curl` at page sizes 500, 2000 and 10,000, and with no limit.

## Results (2027-01-01)
- Offline checks: 11 of 11 pass. T-001's 10 checks still pass.
- First live run, started by Task Scheduler with no earlier data: exit 0, 5563 stations (425 KB gzipped) and 7524 measures (322 KB gzipped), one page each.
- Second run the same day: `already_saved` for both lists, exit 0.

## Concepts, libraries and functions used
- Paging with `_limit` and `_offset` in a `while True` loop that stops on a short page
- `requests.get` with `params`, `headers` and `timeout`; `response.content` (raw bytes); `raise_for_status()`
- Counting rows with `json.loads` while saving the original bytes
- Choosing which errors to retry: `isinstance` with a tuple of error types, and the status code on `HTTPError`
- Retries with waits: a `for` loop over `(10, 30, 90)`, then one last try
- Custom exceptions, and `raise ... from exc` to add which page failed
- `gzip.compress` with `mtime=0`
- Saving safely: write into a temp folder, then move it with one `Path.rename`
- `shutil.rmtree` to delete a folder and its contents
- Returning several values as a tuple
- Append-only JSON-lines log; reading it back to count failures in a row
- Exit codes with `raise SystemExit(main())`
- Testing without a network: `unittest.mock.patch.object` and a fake `requests.get`
- Windows Task Scheduler and a `.cmd` wrapper that passes on the exit code

## Reused from T-001
The patterns, copied rather than imported: temp folder then move, the 10/30/90 waits, the JSON-lines log, the `User-Agent`, and the Task Scheduler scripts. The two scripts do not import each other, so a fault in one cannot stop the other. The T-001 collector is unchanged.

## What failed, and what fixed it
- **Paging stations with page size 2000.** Pages came back with 1172, 879 and 1750 rows. The short first page would have ended the run with most stations missing and no error. All three pages held only 3800 different stations out of 5563. At page size 500, the first page had 343 rows. Measures paged correctly. Fix, agreed with the owner: page size 10,000.
- One `measures?_limit=10000` call got no answer within 60 seconds. Two later calls worked. This is what the retries are for.

## Decisions and why
- **Page size 10,000:** returned the same IDs as the unpaged list for both lists.
- **Timeout 60 seconds** (T-001 uses 30): whole-list calls took up to 13 seconds in the probe.
- **An unreadable page, or a first page with no rows, counts as an error and is retried.** The brief does not cover this. Without it, an empty list would be saved as a good copy and that day would be lost. T-001 treats an empty body the same way.
- **The folder date is the UTC date**, read once at the start of a run.
- **"3 runs in a row" counts runs, not days**, as the brief says. Three failed manual runs in one day would also raise the alert.

## Open issues / things the owner should know
- If stations ever grows past 10,000 rows, the job would ask for a second page and the API's paging fault could lose rows. It is at 5563 now. The fix would be a bigger `PAGE_SIZE`.
- The alert is a line in the log. Nobody is notified.
- The schedule needs the PC to be on at some point that day. A day when it stays off is lost.
- Not tested: a real API failure, or the PC losing power during a run. Failures were simulated.

## Walkthrough (2027-01-01)
Done with the owner in six parts: entry point, safe move, paging, retries, log and alert, schedule and tests. He said he follows. He moved on with "next" without answering the quick-check questions, so his understanding has not been tested yet.
