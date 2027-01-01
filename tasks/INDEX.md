# tasks/INDEX.md – outline of all Project 1 tasks

*Outline only. A task's detailed brief and folder are created just before it starts (copy `_templates/`). Tasks can be added, split or re-scoped, but only with the owner's approval.*
**Statuses:** OPEN, READY FOR DRILL (IDE assistant sets), CLOSED (owner + Claude set), BLOCKED.
**Last updated:** 1 Jan 2027 (T-002 READY FOR DRILL)

| ID | Task | Done when | Milestone | Status |
|---|---|---|---|---|
| T-001 | Daily archive collector | Run from a clean start, it downloads and gzips each missing day's `readings-full-YYYY-MM-DD.csv`, moves a day-based checkpoint only after saving, treats 404 on the newest day as "not published yet", and retries timeouts with backoff. A re-run does nothing new; a simulated crash resumes. **Aim: running daily by early Dec 2026** | M2 | CLOSED (2026-12-26; drill verdict: fail on the first attempt; optional retry open to update the verdict) |
| T-002 | Reference jobs (stations, measures) | Daily raw save of `/id/stations` and `/id/measures`, paged until a short page | M2 | READY FOR DRILL (2027-01-01; walkthrough done) |
| T-003 | Typical-range job (stageScale) | About 4,000 per-station calls, throttled, with retries, resumable after a crash, raw JSON saved per station | M2 | not started |
| T-004 | Load raw into DuckDB | Raw tables with `_source_file` and `_loaded_at`; first SQL sanity checks | M3 | not started |
| T-005 | dbt staging models + tests | Cleaned, typed, deduped staging models; key and no-placeholder-value tests pass | M4 | not started |
| T-006 | dbt marts | `dim_station`, `dim_measure`, `fct_reading`, `mart_station_month`, `mart_catchment_month`; the question can be answered from the catchment mart | M4 | not started |
| T-007 | Data quality checks | Freshness, gaps, stuck gauges, silent measures as dbt tests with error/warn severity | M4 | not started |
| T-008 | Docker packaging | Whole pipeline runs from one command in containers | M5 | not started |
| T-009 | Airflow schedule + alerts | Jobs scheduled, retries and failure alerts working | M5 | not started |
| T-010 | Cloud swap | Raw files and warehouse moved to the chosen cloud platform (chosen from tracker data) | M6 | not started |
| T-011 | README + architecture diagram | "What I would do differently" written, AI-assisted workflow stated honestly, repo public | M7 | not started |

**Parked (after the core is public):** flood-warning history (stretch), rain response (backlog).
**Coverage check:** about every 4 tasks, Claude lists interview-core skills not yet practised and sets extra drills.
