# Registers a Windows Task Scheduler job that runs the reference job daily.
# Stop-gap until T-009 (Airflow) takes over scheduling.
# Run once from the repo root:  powershell -ExecutionPolicy Bypass -File scripts\register_reference_task.ps1
# Running it again replaces the task, so it is safe to repeat.

$TaskName = "EnglishRiverPipeline-ReferenceJob"
$Wrapper = Join-Path $PSScriptRoot "run_reference.cmd"
$RepoRoot = Split-Path -Parent $PSScriptRoot

$action = New-ScheduledTaskAction -Execute $Wrapper -WorkingDirectory $RepoRoot

# Task Scheduler uses local (UK) time. 07:30 keeps this job clear of the
# archive collector, which starts at 07:00.
$trigger = New-ScheduledTaskTrigger -Daily -At "07:30"

# StartWhenAvailable: if the PC was off or asleep at 07:30, run as soon as it
# can. A missed day cannot be fetched later, so a late run still matters.
# IgnoreNew: never run two reference jobs at once on the same files.
$settings = New-ScheduledTaskSettingsSet `
    -StartWhenAvailable `
    -MultipleInstances IgnoreNew `
    -ExecutionTimeLimit (New-TimeSpan -Hours 2) `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries

Register-ScheduledTask `
    -TaskName $TaskName `
    -Description "Daily EA stations and measures copy (english-river-pipeline, T-002)" `
    -Action $action `
    -Trigger $trigger `
    -Settings $settings `
    -Force | Out-Null

Write-Host "Registered '$TaskName' to run daily at 07:30 local time."
Write-Host "Output log: $RepoRoot\data\logs\reference_runs.log"
