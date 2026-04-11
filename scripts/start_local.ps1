Param(
    [string]$ApiHost = "127.0.0.1",
    [string]$ProbeHost = "127.0.0.1",
    [int]$ApiPort = 8000,
    [int]$WebPort = 3000,
    [int]$TimeoutSeconds = 180,
    [switch]$ApiOnly,
    [switch]$OpenBrowser,
    [switch]$VerboseStatus,
    [switch]$NoMonitor
)

$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $PSScriptRoot
$apiDir = Join-Path $root "apps\api"
$webDir = Join-Path $root "apps\web"
$runtimeDir = Join-Path $root ".runtime"
$venvDir = Join-Path $root ".venv"
$venvPython = Join-Path $venvDir "Scripts\python.exe"
$apiRequirements = Join-Path $apiDir "requirements.txt"
$apiReqStamp = Join-Path $runtimeDir "api_requirements.sha256"
$webNodeModules = Join-Path $webDir "node_modules"
$apiLogFile = Join-Path $runtimeDir "api.log"
$apiErrLogFile = Join-Path $runtimeDir "api.err.log"
$webLogFile = Join-Path $runtimeDir "web.log"
$webErrLogFile = Join-Path $runtimeDir "web.err.log"

if (-not (Test-Path $runtimeDir)) {
    New-Item -ItemType Directory -Path $runtimeDir | Out-Null
}

if (-not $PSBoundParameters.ContainsKey('OpenBrowser')) {
    $OpenBrowser = $true
}

function Test-UrlHealthy([string]$url) {
    try {
        $resp = Invoke-WebRequest -Uri $url -UseBasicParsing -TimeoutSec 30
        return (($resp.StatusCode -ge 200) -and ($resp.StatusCode -lt 400))
    } catch {
        return $false
    }
}

function Test-ApiHealthy([string]$HostName, [int]$PortNumber) {
    $base = "http://$HostName`:$PortNumber"

    # Primary signal: dedicated health endpoint
    if (Test-UrlHealthy "$base/health") { return $true }

    # Fallbacks: some local configs may disable docs or load it slowly.
    # Root should still be available if FastAPI is serving.
    if (Test-UrlHealthy "$base/") { return $true }
    if (Test-UrlHealthy "$base/docs") { return $true }

    return $false
}

function Test-PortOpen([string]$HostName, [int]$PortNumber) {
    $client = New-Object System.Net.Sockets.TcpClient
    try {
        $iar = $client.BeginConnect($HostName, $PortNumber, $null, $null)
        $ok = $iar.AsyncWaitHandle.WaitOne(800)
        if (-not $ok) { return $false }
        $client.EndConnect($iar)
        return $true
    } catch {
        return $false
    } finally {
        $client.Close()
    }
}

function Stop-ProcessByPidFile([string]$pidFile) {
    if (-not (Test-Path $pidFile)) { return }
    try {
        $pid = Get-Content $pidFile -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($pid) {
            Stop-Process -Id ([int]$pid) -Force -ErrorAction SilentlyContinue
        }
    } catch {
        # ignore
    }
}

function Stop-ProcessOnPort([int]$port) {
    try {
        if (Get-Command Get-NetTCPConnection -ErrorAction SilentlyContinue) {
            $owners = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue |
                Select-Object -ExpandProperty OwningProcess -Unique
            foreach ($owner in $owners) {
                if ($owner -and $owner -gt 0) {
                    Stop-Process -Id $owner -Force -ErrorAction SilentlyContinue
                }
            }
        }
    } catch {
        # best effort
    }
}

function Ensure-Command([string]$commandName, [string]$hint) {
    if (-not (Get-Command $commandName -ErrorAction SilentlyContinue)) {
        throw "Missing required command '$commandName'. $hint"
    }
}

function Get-FileSha256([string]$filePath) {
    if (-not (Test-Path $filePath)) { return "" }
    return (Get-FileHash -Algorithm SHA256 -Path $filePath).Hash
}

function Ensure-PythonEnvironment {
    Ensure-Command -commandName "python" -hint "Install Python 3.10+ and ensure it is on PATH."

    if (-not (Test-Path $venvPython)) {
        Write-Host "[bootstrap] Creating Python virtual environment at $venvDir ..."
        & python -m venv $venvDir
        if ($LASTEXITCODE -ne 0) {
            throw "Failed to create virtual environment."
        }
    }

    $currentReqHash = Get-FileSha256 $apiRequirements
    $savedReqHash = ""
    if (Test-Path $apiReqStamp) {
        $savedReqHash = (Get-Content $apiReqStamp -ErrorAction SilentlyContinue | Select-Object -First 1)
    }

    if (($currentReqHash -ne $savedReqHash) -or -not (Test-Path (Join-Path $venvDir "Scripts\uvicorn.exe"))) {
        Write-Host "[bootstrap] Installing API dependencies (this may take a while the first time) ..."
        & $venvPython -m pip install --upgrade pip
        if ($LASTEXITCODE -ne 0) { throw "Failed to upgrade pip in virtual environment." }

        & $venvPython -m pip install -r $apiRequirements
        if ($LASTEXITCODE -ne 0) { throw "Failed to install API requirements." }

        Set-Content -Path $apiReqStamp -Value $currentReqHash
    }
}

function Ensure-WebDependencies {
    Ensure-Command -commandName "npm" -hint "Install Node.js (includes npm) and ensure it is on PATH."

    if (-not (Test-Path $webNodeModules)) {
        Write-Host "[bootstrap] Installing Web dependencies ..."
        Push-Location $webDir
        try {
            & npm install
            if ($LASTEXITCODE -ne 0) { throw "Failed to install Web dependencies." }
        } finally {
            Pop-Location
        }
    }
}

Write-Host "[0/6] Bootstrapping local environment ..."
Ensure-PythonEnvironment
if (-not $ApiOnly) {
    Ensure-WebDependencies
}

$apiAlreadyUp = Test-ApiHealthy -HostName $ProbeHost -PortNumber $ApiPort
$webAlreadyUp = if ($ApiOnly) { $true } else { Test-UrlHealthy "http://${ProbeHost}:$WebPort" }
$apiPidFile = Join-Path $runtimeDir "api.pid"
$webPidFile = Join-Path $runtimeDir "web.pid"

if ($apiAlreadyUp) {
    Write-Host "[1/6] API already running on http://$ApiHost`:$ApiPort"
} else {
    if (Test-PortOpen -HostName $ApiHost -PortNumber $ApiPort) {
        Write-Host "[1/6] API port busy but unhealthy. Restarting API ..."
        Stop-ProcessByPidFile -pidFile $apiPidFile
        Stop-ProcessOnPort -port $ApiPort
        Start-Sleep -Seconds 1
    } else {
        Write-Host "[1/6] Starting API on http://$ApiHost`:$ApiPort ..."
    }

    # Avoid stale diagnostics from previous runs.
    Set-Content -Path $apiLogFile -Value ""
    Set-Content -Path $apiErrLogFile -Value ""

    $apiProc = Start-Process -FilePath $venvPython `
        -ArgumentList "-m uvicorn app.main:app --app-dir `"$apiDir`" --host $ApiHost --port $ApiPort" `
        -WorkingDirectory $root `
        -WindowStyle Hidden `
        -RedirectStandardOutput $apiLogFile `
        -RedirectStandardError $apiErrLogFile `
        -PassThru
    Set-Content -Path $apiPidFile -Value $apiProc.Id
}

if (-not $ApiOnly) {
    if ($webAlreadyUp) {
        Write-Host "[2/6] Web already running on http://127.0.0.1:$WebPort"
    } else {
        if (Test-PortOpen -HostName "127.0.0.1" -PortNumber $WebPort) {
            Write-Host "[2/6] Web port busy but unhealthy. Restarting Web ..."
            Stop-ProcessByPidFile -pidFile $webPidFile
            Stop-ProcessOnPort -port $WebPort
            Start-Sleep -Seconds 1
        } else {
            Write-Host "[2/6] Starting Web on http://127.0.0.1:$WebPort ..."
        }

        Set-Content -Path $webLogFile -Value ""
        Set-Content -Path $webErrLogFile -Value ""

        $webProc = Start-Process -FilePath "cmd.exe" `
            -ArgumentList "/c npm run dev -- -p $WebPort" `
            -WorkingDirectory $webDir `
            -WindowStyle Hidden `
            -RedirectStandardOutput $webLogFile `
            -RedirectStandardError $webErrLogFile `
            -PassThru
        Set-Content -Path $webPidFile -Value $webProc.Id
    }
}

Write-Host "[3/6] Waiting for services to become healthy ..."
$deadline = (Get-Date).AddSeconds($TimeoutSeconds)

# Require stability (more than one successful probe) before declaring ready.
$apiOk = $false
$webOk = $ApiOnly
$apiStableCount = 0
$webStableCount = if ($ApiOnly) { 2 } else { 0 }
$requiredStableChecks = 2

while ((Get-Date) -lt $deadline) {
    $apiNow = Test-ApiHealthy -HostName $ProbeHost -PortNumber $ApiPort
    $webNow = if ($ApiOnly) { $true } else { Test-UrlHealthy "http://${ProbeHost}:$WebPort" }

    if ($apiNow) { $apiStableCount++ } else { $apiStableCount = 0 }
    if ($webNow) { $webStableCount++ } else { $webStableCount = 0 }

    $apiOk = ($apiStableCount -ge $requiredStableChecks)
    $webOk = ($webStableCount -ge $requiredStableChecks)

    if ($VerboseStatus) {
        $remainingSeconds = [Math]::Max(0, [int](($deadline - (Get-Date)).TotalSeconds))
        Write-Host "[wait] apiNow=$apiNow webNow=$webNow stable(API=$apiStableCount/$requiredStableChecks,WEB=$webStableCount/$requiredStableChecks) remaining=${remainingSeconds}s"
    }

    if ($apiOk -and $webOk) { break }
    Start-Sleep -Seconds 2
}

if (-not ($apiOk -and $webOk)) {
    $apiHealthNow = Test-UrlHealthy "http://$ProbeHost`:$ApiPort/health"
    $apiRootNow = Test-UrlHealthy "http://$ProbeHost`:$ApiPort/"
    $apiDocsNow = Test-UrlHealthy "http://$ProbeHost`:$ApiPort/docs"
    $webNow = if ($ApiOnly) { $true } else { Test-UrlHealthy "http://${ProbeHost}:$WebPort" }

    Write-Host "[debug] ProbeHost=$ProbeHost ApiHost=$ApiHost ApiPort=$ApiPort WebPort=$WebPort"
    Write-Host "[debug] Stable counts: API=$apiStableCount/$requiredStableChecks WEB=$webStableCount/$requiredStableChecks"
    Write-Host "[debug] Immediate probes: api(/health=$apiHealthNow /=$apiRootNow /docs=$apiDocsNow) web(/=$webNow)"

    if (Test-Path $apiErrLogFile) {
        Write-Host "[debug] Last API stderr lines:"
        Get-Content $apiErrLogFile -Tail 40
    }

    if ((-not $ApiOnly) -and (Test-Path $webErrLogFile)) {
        Write-Host "[debug] Last Web stderr lines:"
        Get-Content $webErrLogFile -Tail 40
    }

    Write-Error "Startup check failed. API healthy=$apiOk, WEB healthy=$webOk"
}

if ($OpenBrowser) {
    Write-Host "[4/6] Opening browser..."
    if ($ApiOnly) {
        Start-Process "http://$ApiHost`:$ApiPort/docs"
    } else {
        Start-Process "http://127.0.0.1:$WebPort"
    }
}

Write-Host "[5/6] Ready"
if (-not $ApiOnly) {
    Write-Host "WEB: http://127.0.0.1:$WebPort"
}
Write-Host "API: http://$ApiHost`:$ApiPort"
Write-Host "DOCS: http://$ApiHost`:$ApiPort/docs"
Write-Host "PID files: $runtimeDir"
if ($ApiOnly) {
    Write-Host "Logs: $apiLogFile | $apiErrLogFile"
    Write-Host "Monitor (PowerShell): Get-Content '$apiLogFile','$apiErrLogFile' -Wait"
} else {
    Write-Host "Logs: $apiLogFile | $apiErrLogFile | $webLogFile | $webErrLogFile"
    Write-Host "Monitor (PowerShell): Get-Content '$apiLogFile','$apiErrLogFile','$webLogFile','$webErrLogFile' -Wait"
}
Write-Host "[6/6] Done"

if (-not $NoMonitor) {
    if (-not (Test-Path $apiLogFile)) { New-Item -ItemType File -Path $apiLogFile -Force | Out-Null }
    if (-not (Test-Path $apiErrLogFile)) { New-Item -ItemType File -Path $apiErrLogFile -Force | Out-Null }
    if (-not $ApiOnly) {
        if (-not (Test-Path $webLogFile)) { New-Item -ItemType File -Path $webLogFile -Force | Out-Null }
        if (-not (Test-Path $webErrLogFile)) { New-Item -ItemType File -Path $webErrLogFile -Force | Out-Null }
    }

    Write-Host "[monitor] Live logs started (Ctrl+C to stop monitoring only)."
    if ($ApiOnly) {
        Get-Content $apiLogFile, $apiErrLogFile -Wait
    } else {
        Get-Content $apiLogFile, $apiErrLogFile, $webLogFile, $webErrLogFile -Wait
    }
}
