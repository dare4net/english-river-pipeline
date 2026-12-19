# Registers a Windows Task Scheduler job that runs the archive collector daily.
# Stop-gap until T-009 (Airflow) takes over scheduling.
# Run once from the repo root:  powershell -ExecutionPolicy Bypass -File scripts\register_daily_task.ps1
# Running it again replaces the task, so it is safe to repeat.

$TaskName = "EnglishRiverPipeline-ArchiveCollector"
$Wrapper = Join-Path $PSScriptRoot "run_collector.cmd"
$RepoRoot = Split-Path -Parent $PSScriptRoot

$action = New-ScheduledTaskAction -Execute $Wrapper -WorkingDirectory $RepoRoot

# Task Scheduler uses local (UK) time. 07:00 local is 07:00 UTC in winter
# and 06:00 UTC in summer, so it is never earlier than the design's 06:00 UTC.
$trigger = New-ScheduledTaskTrigger -Daily -At "07:00"

# StartWhenAvailable: if the PC was off or asleep at 07:00, run as soon as it
# can. The checkpoint catches up every missed day anyway.
# IgnoreNew: never run two collectors at once on the same files.
$settings = New-ScheduledTaskSettingsSet `
    -StartWhenAvailable `
    -MultipleInstances IgnoreNew `
    -ExecutionTimeLimit (New-TimeSpan -Hours 2) `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries

Register-ScheduledTask `
    -TaskName $TaskName `
    -Description "Daily EA archive download (english-river-pipeline, T-001)" `
    -Action $action `
    -Trigger $trigger `
    -Settings $settings `
    -Force | Out-Null

Write-Host "Registered '$TaskName' to run daily at 07:00 local time."
Write-Host "Output log: $RepoRoot\data\logs\collector_runs.log"
