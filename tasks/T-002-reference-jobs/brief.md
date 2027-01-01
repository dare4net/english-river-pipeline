# T-002 – Reference jobs (stations and measures) – brief

**Milestone:** M2   **Status:** READY TO START (go given by the owner on 2027-01-01; the IDE assistant sets OPEN when it begins)
**Opened:** 2026-12-26

> **Go given 2027-01-01.** The hold is lifted. Before building, ask the owner to confirm points 6 to 8 (Claude's proposals). See the `[Coach] go` note in `messages.md`.

## Goal (one or two lines)
Every day, save a raw copy of the Environment Agency's two reference lists, `/id/stations` and `/id/measures`, exactly as the API sends them. The lists have no date in their address, so a missed day cannot be fetched later. History only exists if the job runs.

## My strategy (in my own words)
*Written down by Claude on 26 Dec 2026 from the owner's answers in the coach chat. Points 1 to 5 are the owner's own ideas (Claude tidied the wording). Points 6 to 8 were NOT answered by the owner: he said he had no idea and asked Claude to decide, so they are Claude's proposal and the owner may change any of them. Owner: please correct anything that is not what you meant.*

1. **Paging (owner).** Each list comes a page at a time. Ask with `_limit` (page size) and `_offset` (where the page starts), and move the offset on by the page size. A page with fewer rows than the limit, or no rows, is the last page, so stop.
2. **A page fails halfway (owner, wording by Claude).** Pages already fetched wait in a temp folder. Retry only the failed page, with waiting times. Nothing goes in the final folder until every page of that list is in. Only then is the complete set moved across.
3. **Which errors to retry (owner).** It depends on the error. Timeouts, dropped connections and server errors (5xx) are retried with waits of 10s, 30s and 90s, as in T-001. A 4xx error (a bad request) will fail the same way again, so it is not retried.
4. **Retries run out (owner's idea, wording by Claude).** Delete that list's temp pages, write nothing to the final folder, log which page failed and why, and exit with an error code. The next scheduled run starts again from the first page. A missed day cannot be recovered, because the lists have no date in the address (owner's point). Stations and measures change slowly, so one missed day rarely changes the results.
5. **Alert (owner: 3 days).** If a list fails 3 runs in a row, raise an alert, as T-001 does (a clear warning in the log or printed output). Reason, offered by Claude: a job that fails three days running usually has a real cause (the address changed or the API is down), and that does not fix itself. Three days ignores a blip and still catches a real fault. It matches T-001.
6. **What is saved and where (Claude's proposal).** Follow `docs/design.md` section 6: `data/raw/stations/fetched_date=YYYY-MM-DD/` and `data/raw/measures/fetched_date=YYYY-MM-DD/`. Each page is saved exactly as received (raw JSON, gzipped, never cleaned), one file per page (`page-0000.json.gz`, `page-0001.json.gz`, and so on). The two lists are independent: if stations succeeds and measures fails, the stations copy is kept. The run exits with an error if either list failed. Page size: the IDE checks the API docs, picks a size, and says what it picked in `report.md`.
7. **Running it again (Claude's proposal).** If today's folder for a list already exists, the run does nothing for that list and exits 0. A crash can never leave a half-filled final folder (point 2). Use an append-only log (JSON lines, `data/state/reference_download_log.jsonl`, one line per list per run) so the "3 runs in a row" check has something to read.
8. **When it runs (Claude's proposal).** Once a day, as its own script (`ingest/ingest_reference.py`), independent of the archive collector: one failing must not stop the other. Schedule it with the same Windows Task Scheduler pattern T-001 used, at a different time from the collector. T-009 replaces both with Airflow later.

## Constraints
- Python with `requests`. Follow the pipeline rules in `AGENTS.md` (User-Agent on every call, no secrets, UTC dates, about 1 call per second, raw files never edited).
- Data goes under `/data`, which is git-ignored. Do not commit data files.
- Reuse the T-001 patterns where they fit (temp folder, safe move, retry waits, JSON-lines log), and say in `report.md` what you reused. Do not change the T-001 collector.

## Done when
- Run from a clean start, it saves both lists, each as one folder of raw page files for today's date, and the last page is the one with fewer rows than the limit (or empty).
- Running it again the same day does nothing and exits 0.
- A simulated failure on a middle page (timeout, then 5xx, then a 4xx) behaves as points 2 to 4 say: the temp pages go, no final folder appears, the error is logged, the exit code is not 0. A 4xx is not retried.
- A failure of one list does not throw away the other list's copy.
- The log shows every run per list, and the 3-in-a-row alert fires in a test.
- Scheduled to run daily on its own (stop-gap, like T-001).

## Out of scope (not this task)
- The typical-range job (T-003), loading into DuckDB (T-004), dbt cleaning and dedupe (T-005 and T-006).
- Parsing catchments or fixing messy values (that is staging).
- Airflow (T-009), email or Slack alerts, cloud storage.
- Any change to the T-001 collector.

## Strategy changes
*The IDE assistant adds an entry whenever the owner agrees to change the strategy. Keep the original strategy text above unchanged.*

| Date | What changed | Why | Suggested by (owner / IDE) |
|---|---|---|---|
| 2027-01-01 | Point 1: the page size is 10,000, bigger than either list, so each list normally fits in one page. The stop rule (a short page is the last page) stays. | The stations API returns short pages in the middle of the list. At page size 2000, page 1 had 1172 rows, so the rule would have stopped there and saved 1172 of 5563 stations with no error. All three pages together held only 3800 different stations. At 10,000, both lists matched the unpaged lists (5563 stations, 7524 measures). | IDE, agreed by owner |
| 2027-01-01 | Points 6 to 8 confirmed as written. The run time is 07:30 UK time, 30 minutes after the archive collector. | They were the coach's proposals and needed the owner's yes. Point 8 left the time open. | Coach (points), IDE (time), agreed by owner |
