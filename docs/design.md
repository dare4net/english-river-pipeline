# Design (v2, 3 Nov 2026) – English River Pipeline

*Copied from the project design file. Written with Claude's help, section by section, with the owner explaining each section back. The owner must be able to explain every line.*

## 1. Problem and question
**Question:** How often do English rivers rise above their normal range, and in which catchments does it happen most?
**Problem:** The EA publishes river readings every 15 minutes but keeps them only for a few weeks. Anyone who wants patterns over months must collect and store the data themselves. This pipeline does that, cleans it, and answers the question.

## 2. Why this source
- A complete daily file of every reading → a reliable daily batch pipeline, the most common real-world pattern.
- Short retention → storing history is the pipeline's real job, and missing a day may lose it for good.
- Reference data (typical ranges) only exists per station → real API work: ~4,000 throttled, retried, resumable calls.
- Realistically messy → data tests have real work.
- Free, no sign-up, Open Government Licence → anyone can run the repo.

## 3. Scope
**In:** collect every day's archive file for all of England (~700k readings/day); collect stations, measures and typical ranges from the API; keep raw data as received; answer the question for river level (Stage) measures that have a typical range.
**Out (for now):** live / sub-daily data (not needed for a monthly question), flood-warning history (stretch), rain response (backlog), revised flow values (limitation), dashboards.

## 4. Architecture
```
 SOURCES                        JOBS (Python)                         STORAGE / PROCESSING
 EA archive (daily CSV) ──► [A] Archive job, daily 06:00 UTC ──┐
 EA API: stations, measures ─► [B] Reference job, daily ───────┼──► raw files ──► [C] Load ──► DuckDB raw ──► [D] dbt staging → marts + tests
 EA API: stageScale ×~4,000 ─► [S] Typical-range job, weekly ──┘                                                       └─► answer: % of time above normal, by catchment
 Around it all: Airflow (in Docker) schedules, retries and alerts.
```
- **Three jobs by how often the data changes:** readings → daily (the file is published once a day); stations and measures → daily (two cheap list calls); typical ranges → weekly (they barely change, and it's ~4,000 calls).
- **Layers:** raw files (exact copies, the source of truth) → DuckDB raw tables → dbt staging (clean, typed, deduped) → dbt marts (answer).
- **Later:** raw files → cloud bucket; DuckDB → cloud warehouse.

## 5. Run logic
**[A] Archive job (daily, 06:00 UTC)**
1. Read the checkpoint: last day successfully downloaded.
2. For each missing day from the next one up to yesterday: download `readings-full-YYYY-MM-DD.csv` (streamed, not held in memory), gzip it, save it.
3. After each day is saved, move the checkpoint to that day. A crash on day 3 of 5 resumes at day 3.
4. **404 on the newest day** = not published yet (files appear ~22 h after the day ends) → stop quietly; tomorrow's run catches up. **A file more than 2 days late** → fail and alert.
- Timeouts / 5xx → retry 3× with backoff (10s, 30s, 90s). Retries exhausted → fail; checkpoint unchanged; next run resumes.

**[B] Reference job (daily)**
- Fetch `/id/stations` and `/id/measures` (page with `_limit` / `_offset` if needed: stop when a page is shorter than the limit). Save raw.

**[S] Typical-range job (weekly)**
1. Build the to-do list: river (level/Stage) stations from the latest stations file.
2. Read the checkpoint: stations already done this run.
3. For each remaining station: GET its `stageScale`, save it, record the station as done.
4. **Throttle:** ~1 call per second (~4,000 calls ≈ 1 hour). **Retries** with backoff for timeouts / 5xx / 429; other 4xx (e.g. a station with no stageScale) → log and skip.
5. A crash at station 2,800 resumes at 2,801, not at 1.
- `User-Agent: ea-river-pipeline/0.1 (+repo URL)` on every API call.

**Idempotent everywhere:** re-running a day or a station re-saves the same data; staging dedupes on its key.

## 6. Storage
```
data/raw/archive/reading_date=YYYY-MM-DD/readings-full.csv.gz
data/raw/stations|measures/fetched_date=YYYY-MM-DD/*.json.gz
data/raw/stage_scales/fetched_date=YYYY-MM-DD/<station_id>.json.gz
data/state/archive_checkpoint.json        {"last_day": "2026-11-01"}
data/state/stage_scale_progress.json      {"run": "2026-11-09", "done": ["1029TH", ...]}
data/warehouse/river.duckdb
```
- Raw files never edited; gzip only. `data/` in `.gitignore`.
- DuckDB reads the gzipped CSV and JSON directly; adds `_source_file` and `_loaded_at`.
- Size ≈ 15–20 MB/day gzipped (~5–7 GB/year). Convert old raw to Parquet if needed.

## 7. Data model
*Each dbt model = one SELECT saved as one table/view. Raw = as delivered; staging = cleaned, one per raw table; marts = dims (describe things) + facts (events) + report tables (answer).*

**Raw:** `raw_readings_archive`, `raw_stations`, `raw_measures`, `raw_stage_scales`

| Staging model | Grain | Key | Cleaning |
|---|---|---|---|
| `stg_readings` | measure × timestamp | (measure_id, reading_at) | short measure ID from the URL; UTC timestamp; numeric value; dedupe |
| `stg_measures` | measure | measure_id | `''`/`'None'`/`'---'` → NULL; `Knot` → `Knots` |
| `stg_stations` | station | station_id | IDs, names, river, location |
| `stg_station_catchments` | station × catchment | (station_id, catchment_name) | bridge table: string-or-list → one row per pair; missing → `Unknown` |
| `stg_stage_scales` | station | station_id | `typicalRangeHigh/Low`, `maxOnRecord`, `minOnRecord`, `datum` |

**Marts:** `dim_station`, `dim_measure`, `fct_reading` (measure × 15-min timestamp);
`mart_station_month` (river station × month: readings, above_typical_high, pct_above, coverage_pct; level/Stage in metres with a typical high only);
`mart_catchment_month` (catchment × month) → **answers the question**.
**Definition:** "how often" = share of 15-min readings above the station's `typicalRangeHigh`.
**Rule:** a station-month counts only if coverage_pct ≥ 80% (a chosen, tunable threshold).

## 8. Data quality checks (dbt)
| Test | Where | Severity |
|---|---|---|
| (measure_id, reading_at) unique and not null | fct_reading | error |
| Readings → measures → stations all link | marts | error |
| No `''`, `'None'`, `'---'` left | stg_measures | error |
| valueType ∈ {instantaneous, total} | stg_measures | warn |
| **Freshness:** newest reading less than 2 days old | raw_readings_archive | error |
| Every day since the start has a file (no gaps) | raw_readings_archive | error |
| Level within record min/max + margin | stg_readings | warn |
| Stuck gauge: same value > 24 h | stg_readings | warn |
| Silent measure: no reading for > 1 day | stg_readings | warn |

error = build stops, bad data never reaches the marts; warn = build continues, logged.

## 9. Known limitations
- Data is about 1.5 days behind (the archive's publication delay). Fine for a monthly question.
- History starts 23 Oct 2026 (archive start) and only grows while the pipeline runs; missed days may be lost if the archive is rolling.
- Revised values not re-fetched.
- Typical ranges are today's, applied to past readings; refreshed weekly.
- No typical range → excluded; no catchment → `Unknown`; level in volts → excluded.
- stageScale dates have no time zone.
- Beta service: format could change.
