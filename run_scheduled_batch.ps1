$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$EnvFile = Join-Path $Root "email_config.env"
$LogDir = Join-Path $Root "logs"
$PythonScript = Join-Path $Root "send_hr_emails.py"
$CsvFile = Join-Path $Root "Collated_emails - Sheet1.csv"
$ProgressFile = Join-Path $Root "sent_progress.json"
$LogFile = Join-Path $Root "send_log.csv"

if (-not (Test-Path $EnvFile)) {
    throw "Missing $EnvFile. Copy email_config.env.example to email_config.env and add your Gmail app password."
}

Get-Content $EnvFile | ForEach-Object {
    if ($_ -match '^\s*([^#=]+)=(.*)$') {
        $name = $matches[1].Trim()
        $value = $matches[2].Trim()
        Set-Item -Path "Env:$name" -Value $value
    }
}

if (-not $env:GMAIL_ADDRESS -or -not $env:GMAIL_APP_PASSWORD) {
    throw "GMAIL_ADDRESS and GMAIL_APP_PASSWORD must be set in email_config.env"
}

$batchMin = [int]($env:BATCH_MIN)
$batchMax = [int]($env:BATCH_MAX)
if ($batchMin -le 0 -or $batchMax -lt $batchMin) {
    $batchMin = 15
    $batchMax = 35
}

$randomDelay = if ($env:RANDOM_DELAY) { $env:RANDOM_DELAY } else { "4-15" }
$jitterMax = [int]($env:JITTER_MAX_MINUTES)
if ($jitterMax -lt 0) { $jitterMax = 20 }

$batchSize = Get-Random -Minimum $batchMin -Maximum ($batchMax + 1)
$jitterSeconds = if ($jitterMax -gt 0) { Get-Random -Minimum 0 -Maximum (($jitterMax * 60) + 1) } else { 0 }

New-Item -ItemType Directory -Force -Path $LogDir | Out-Null
$stamp = Get-Date -Format "yyyyMMdd_HHmmss"
$logFile = Join-Path $LogDir "batch_$stamp.log"

function Write-Log($Message) {
    $line = "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') $Message"
    Add-Content -Path $logFile -Value $line
    Write-Output $line
}

Write-Log "Starting scheduled batch"
Write-Log "Batch size: $batchSize | Jitter: $jitterSeconds sec | Delay: $randomDelay"

if ($jitterSeconds -gt 0) {
    Write-Log "Sleeping $jitterSeconds seconds before sending..."
    Start-Sleep -Seconds $jitterSeconds
}

$args = @(
    $PythonScript,
    "--csv", $CsvFile,
    "--from-email", $env:GMAIL_ADDRESS,
    "--send-all",
    "--max", $batchSize,
    "--shuffle",
    "--random-delay", $randomDelay,
    "--progress-file", $ProgressFile,
    "--log-file", $LogFile
)

Write-Log "Running: python $($args -join ' ')"
& python @args *>&1 | Tee-Object -FilePath $logFile -Append
Write-Log "Batch finished"
