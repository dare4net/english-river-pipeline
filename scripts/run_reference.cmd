@echo off
rem Runs the reference job once and appends its output to a log.
rem Task Scheduler calls this daily. Printed output would be lost
rem without the log, so a failure or ALERT line stays visible.

rem Run from the repo root so ingest\ingest_reference.py is found.
cd /d "%~dp0.."

if not exist data\logs mkdir data\logs
echo ==== run started %date% %time% ==== >> data\logs\reference_runs.log
python -u ingest\ingest_reference.py >> data\logs\reference_runs.log 2>&1
set RESULT=%errorlevel%
echo ==== exit code %RESULT% ==== >> data\logs\reference_runs.log

rem Pass the job's exit code on, so Task Scheduler shows a failed run.
exit /b %RESULT%
