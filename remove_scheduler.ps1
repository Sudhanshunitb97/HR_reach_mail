$taskPrefix = "Sudhanshu HR Email"
$labels = @("0937", "1253", "1518", "1841", "2107")

foreach ($label in $labels) {
    $taskName = "$taskPrefix $label"
    Unregister-ScheduledTask -TaskName $taskName -Confirm:$false -ErrorAction SilentlyContinue
    Write-Host "Removed: $taskName"
}

Write-Host "All HR email scheduled tasks removed."
