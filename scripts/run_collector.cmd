@echo off
rem Runs the archive collector once and appends its output to a log.
rem Task Scheduler calls this daily. Printed output would be lost
rem without the log, so a failure or ALERT line stays visible.

rem Run from the repo root so ingest\ingest_readings.py is found.
cd /d "%~dp0.."

if not exist data\logs mkdir data\logs
echo ==== run started %date% %time% ==== >> data\logs\collector_runs.log
python -u ingest\ingest_readings.py >> data\logs\collector_runs.log 2>&1
set RESULT=%errorlevel%
echo ==== exit code %RESULT% ==== >> data\logs\collector_runs.log

rem Pass the collector's exit code on, so Task Scheduler shows a failed run.
exit /b %RESULT%
