$ErrorActionPreference = "SilentlyContinue"

$root = Split-Path -Parent $PSScriptRoot
$runtimeDir = Join-Path $root ".runtime"
$apiDir = Join-Path $root "apps\api"
$webDir = Join-Path $root "apps\web"

function Stop-ByPidFile([string]$name) {
    $pidFile = Join-Path $runtimeDir "$name.pid"
    if (Test-Path $pidFile) {
        $pidValue = Get-Content $pidFile | Select-Object -First 1
        if ($pidValue) {
            Stop-Process -Id ([int]$pidValue) -Force
            Write-Host "Stopped $name (PID=$pidValue)"
        }
        Remove-Item $pidFile -Force
    }
}

function Stop-ByCommandPattern([string]$name, [string[]]$patterns) {
    $procs = Get-CimInstance Win32_Process | Where-Object {
        if (-not $_.CommandLine) { return $false }
        $cmd = $_.CommandLine.ToLower()
        foreach ($pattern in $patterns) {
            if ($pattern -and $cmd.Contains($pattern.ToLower())) {
                return $true
            }
        }
        return $false
    }
    foreach ($p in $procs) {
        try {
            Stop-Process -Id $p.ProcessId -Force
            Write-Host "Stopped $name by match (PID=$($p.ProcessId))"
        } catch {}
    }
}

Stop-ByPidFile "api"
Stop-ByPidFile "web"

# Fallback: في حال غابت ملفات PID أو كانت قديمة
Stop-ByCommandPattern "api" @(
    "-m uvicorn app.main:app",
    "--app-dir `"$apiDir`""
)
Stop-ByCommandPattern "web" @(
    "next\\dist\\bin\\next start -p",
    "npm run start -- -p",
    "$webDir"
)

Write-Host "Local services stopped."