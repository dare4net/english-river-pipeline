# T-001 – Daily archive collector – drill

*Set by Claude after the task works, from the report. Done with AI OFF, timed. Closes the task.*

## Task (set by Claude, 2026-12-26)
**Time limit:** 30 minutes, one sitting, timer on. **AI OFF.** Do not open `ingest/ingest_readings.py` or the tests. Python docs and your own notes are fine.
**Concepts covered:** JSON checkpoint with a safe write (temp file, then replace); a day list from a checkpoint to yesterday; retry with waiting times, and which errors to retry.

**File:** create `drills/t001_drill.py` (new, from scratch). Standard library only, no network.

### Part A, about 8 min: checkpoint
Write `save_checkpoint(day, path)` and `load_checkpoint(path)`.
- The file holds `{"last_day": "YYYY-MM-DD"}`.
- `load_checkpoint` returns a `date`, or `None` when the file does not exist.
- A crash in the middle of saving must never leave a half-written checkpoint.

### Part B, about 7 min: days still to collect
Write `missing_days(last_day, today)` and return a list of dates.
- It starts the day after `last_day`. If `last_day` is `None`, it starts at `date(2026, 10, 23)`.
- It ends at yesterday, inclusive. Today is never in the list.
- Example: `missing_days(date(2026, 12, 20), date(2026, 12, 24))` gives 21, 22 and 23 Dec.
- If there is nothing missing, return an empty list.

### Part C, about 10 min: retry
Write `fetch_with_retry(fetch, waits=(10, 30, 90), sleep=time.sleep)`.
- It calls `fetch()` and returns what it returns.
- If `fetch()` raises `ConnectionError`, it waits (using `sleep`) and tries again. That is 4 attempts in all, with the waits in order.
- If all 4 attempts fail, it raises the last error.
- If `fetch()` raises `ValueError` (stand-in for an HTTP 400), it does not retry. The error goes straight up.

### Your own checks, about 5 min
Write at least 5 asserts or a tiny `unittest` at the bottom of the file, including:
- a missing checkpoint file gives `None`;
- a save then a load gives the same date;
- `missing_days` with `None` starts on 23 Oct;
- retry sleeps `[10, 30]` when two failures come before a success (pass a fake `sleep` that appends to a list);
- a `ValueError` is not retried (the fake `sleep` list stays empty).

### How I will mark it
- **Pass:** all three parts work, your checks run clean, and you finished inside 30 minutes.
- **Partial:** two parts work, or all three work but you went over time.
- **Fail:** fewer than two parts work. You then get one smaller retry (Part A and B only).
- Write down your start and stop times, and anything you looked up.

## My answer
*Paste or link the file in `drills/`.*

## Result (Claude fills in)
**Result:** FAIL (first attempt, 2026-12-26)     **Time taken:** about 28 of 30 minutes (started 19:30, stopped about 19:58)

**Notes:**
Only Part A was written. Parts B and C were not started, because the time ran out. Fewer than two parts work, so under the marking rules this is a fail. The owner stopped at the limit, which was the right call.

The owner said the 28 minutes went on looking up basic file handling in Python (opening files, writing JSON, paths). That is the real gap: the IDE wrote this part of T-001, so he has not practised it by hand.

**What was right in Part A:** the central idea. Write to a temp file, then `os.replace` it over the real file, so a crash cannot leave a half-written checkpoint. `with open(...)` and `json.load` were also right.

**What was wrong in Part A (his words, the fix, a sample line):**
1. `f.write(data)` — `data` is a dict, and `write` only takes text. `day` is a `date`, which JSON cannot store directly. Fix: use `json.dump`, and turn the date into text with `day.isoformat()`. Sample: `json.dump({"last_day": day.isoformat()}, f)`
2. `f"{os.path.dirname(path)}/tmp_checkpoint.json"` — if `path` is just `"checkpoint.json"`, `dirname` is an empty string, so this becomes `/tmp_checkpoint.json` at the root of the drive. Fix: build the temp name from `path` itself, so it always sits next to the real file. Sample: `tmp_path = str(path) + ".tmp"`
3. `os.replace(f"{path}/tmp_checkpoint.json", "checkpoint.json")` — `path` is the file, so `{path}/...` points inside a file; the destination is hard-coded as `"checkpoint.json"` instead of `path`; and it sits inside the `with` block, so the temp file is not closed yet. Fix: de-indent it so it runs after the `with` block, and replace into `path`. Sample: `os.replace(tmp_path, path)`
4. `data.get("last_days")` — typo. The key is `"last_day"`, so this always returns `None`. It also returns text, but the spec says to return a `date`. Fix: use the right key and convert with `date.fromisoformat(...)` (needs `from datetime import date`).
5. `with open(path, "r") as f:` in `load_checkpoint` — crashes if the file does not exist. The spec says to return `None`. Fix: check the file exists first, or catch `FileNotFoundError`.

**Own checks:** none written. The owner said he does not yet know how to write tests. Plain `assert` lines are enough (for example `assert double(3) == 6`). This is logged as a gap.

**Retry (optional, one smaller version):** OPEN, not done yet. It does not keep the task blocked. The first verdict (fail) stands until a retry changes it. If the owner does it: Parts A and B only, about 20 minutes, AI off, starting fresh in a new file (do not copy the first answer). Claude marks it, and if it is better, the verdict is updated and the improvement is recorded below. Suggested practice before it (not about the collector): save a small dict to a JSON file and read it back; return `None` when the file is missing; write to a `.tmp` file first and then `os.replace` it.

**Retry log (add a line per retry: date, parts done, time, new verdict, what improved):**
- *(none yet)*

## Explain-back (two minutes, my own words)
*Why did I choose each approach?*

**Owner's words (2026-12-26):** "if the checkpoint moves when the file isnt fully saved and anything happends there after the next run have no way of returning since it assume all if well and starts from the written checkpoint so its even better we have the file and stale chekpoint which we will detect when we try to re download the file than skipping the failed or corrupt day bcs the chekpoint already moved"

**Claude's note: pass.** The idea is right: if the checkpoint moves first and the download then breaks, the next run starts after that day and skips it for good. A finished file with an old checkpoint is the safe way round.
One fix. "which we will detect when we try to re download the file" — the collector does not re-download in that case. It sees the finished file already in the final folder, skips the download, and moves the checkpoint forward (the `already_saved` path in `report.md`). Also missing: the temp folder, which is why a file in the final folder is always complete.
Sample rewrite: "The checkpoint moves only after the full file is saved. If it moved first and the download then broke, the next run would start after that day and skip it for good. If it moves last and the program crashes in between, the finished file is already there with an old checkpoint. The next run sees the file, skips the download, and moves the checkpoint. The temp folder is why that file is always complete: a day only reaches the final folder after it is fully downloaded."

## Closed
**Date:** 2026-12-26, with the first attempt's verdict: **fail** (Part A only, 28 of 30 minutes; explain-back pass). T-001 is closed and T-002 may start. The optional retry stays open and can change the verdict later.   **Logged in 03-skills-gap and 09-session-log:** yes (26 Dec 2026)
