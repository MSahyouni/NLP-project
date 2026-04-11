Param(
    [string]$ApiBase = "http://127.0.0.1:8000",
    [int]$PollSeconds = 3,
    [int]$TimeoutSeconds = 900
)

$ErrorActionPreference = "Stop"

function Invoke-ApiJson {
    Param(
        [ValidateSet("GET", "POST")]
        [string]$Method,
        [string]$Url,
        [int]$TimeoutSec = 60
    )

    $resp = Invoke-RestMethod -Method $Method -Uri $Url -TimeoutSec $TimeoutSec
    return $resp
}

Write-Host "[1/4] Triggering refresh job..."
$startResp = Invoke-ApiJson -Method "POST" -Url "$ApiBase/documents/refresh" -TimeoutSec 120

if ($startResp.status -notin @("started", "running")) {
    Write-Warning "Unexpected refresh start response: $($startResp | ConvertTo-Json -Depth 5)"
}

Write-Host "[2/4] Polling refresh status..."
$deadline = (Get-Date).AddSeconds($TimeoutSeconds)
$lastPrinted = ""

while ((Get-Date) -lt $deadline) {
    $status = Invoke-ApiJson -Method "GET" -Url "$ApiBase/documents/refresh/status" -TimeoutSec 30

    $line = "phase=$($status.phase) inserted=$($status.inserted_so_far) total=$($status.total_fetched) skipped=$($status.skipped) running=$($status.running)"
    if ($line -ne $lastPrinted) {
        Write-Host "  $line"
        $lastPrinted = $line
    }

    if (-not $status.running) {
        if ($status.error) {
            throw "Refresh failed: $($status.error)"
        }
        break
    }

    Start-Sleep -Seconds $PollSeconds
}

if ((Get-Date) -ge $deadline) {
    throw "Refresh did not finish within $TimeoutSeconds seconds."
}

Write-Host "[3/4] Fetching summary stats..."
$stats = Invoke-ApiJson -Method "GET" -Url "$ApiBase/documents/stats" -TimeoutSec 60

Write-Host "[4/4] Done."
Write-Host "  total_documents : $($stats.total_documents)"
Write-Host "  total_categories: $($stats.total_categories)"
if ($stats.kpis) {
    Write-Host "  documents_24h   : $($stats.kpis.documents_24h)"
    Write-Host "  documents_7d    : $($stats.kpis.documents_7d)"
    Write-Host "  events_24h      : $($stats.kpis.events_24h)"
}
