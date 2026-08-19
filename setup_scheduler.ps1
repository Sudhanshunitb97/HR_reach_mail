$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$BatchScript = Join-Path $Root "run_scheduled_batch.ps1"
$EnvExample = Join-Path $Root "email_config.env.example"
$EnvFile = Join-Path $Root "email_config.env"

if (-not (Test-Path $EnvFile)) {
    Copy-Item $EnvExample $EnvFile
    Write-Host "Created $EnvFile"
    Write-Host "Edit it and add your Gmail app password, then run this script again."
    exit 1
}

$times = @("09:37", "12:53", "15:18", "18:41", "21:07")
$taskPrefix = "Sudhanshu HR Email"
$action = New-ScheduledTaskAction `
    -Execute "powershell.exe" `
    -Argument "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$BatchScript`""

foreach ($time in $times) {
    $label = $time.Replace(":", "")
    $taskName = "$taskPrefix $label"
    $trigger = New-ScheduledTaskTrigger -Daily -At $time
    $settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries

    Unregister-ScheduledTask -TaskName $taskName -Confirm:$false -ErrorAction SilentlyContinue
    Register-ScheduledTask `
        -TaskName $taskName `
        -Action $action `
        -Trigger $trigger `
        -Settings $settings `
        -Description "Send a small batch of HR outreach emails with random jitter." | Out-Null

    Write-Host "Scheduled: $taskName at $time daily (+ up to 20 min random delay before send)"
}

Write-Host ""
Write-Host "Done. Windows Task Scheduler will run 5 batches per day."
Write-Host "Logs: $Root\logs"
Write-Host "Progress: $Root\sent_progress.json"
Write-Host ""
Write-Host "Test one batch now:"
Write-Host "  powershell -ExecutionPolicy Bypass -File `"$BatchScript`""
