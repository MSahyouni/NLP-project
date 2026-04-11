# PowerShell Script to Start Scheduler
# سكربت PowerShell لتشغيل Scheduler

param(
    [int]$Interval = 60
)

$apiDir = Split-Path -Parent $PSScriptRoot
$rootDir = Split-Path -Parent (Split-Path -Parent $apiDir)

$venvCandidates = @(
    (Join-Path $rootDir ".venv\Scripts\python.exe"),
    (Join-Path $apiDir ".venv\Scripts\python.exe"),
    (Join-Path $apiDir "venv\Scripts\python.exe")
)

$venvPython = $venvCandidates | Where-Object { Test-Path $_ } | Select-Object -First 1

Write-Host "==================================================" -ForegroundColor Cyan
Write-Host "🚀 تشغيل Scheduler - Basir-OSINT" -ForegroundColor Green
Write-Host "==================================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "⏰ الفترة: كل $Interval دقيقة" -ForegroundColor Yellow
Write-Host ""

# فرض البيئة الافتراضية
if (-not $venvPython) {
    Write-Host "❌ لم يتم العثور على Python داخل بيئة افتراضية (.venv/venv)." -ForegroundColor Red
    Write-Host "   أنشئها أولاً من جذر المشروع: python -m venv .venv" -ForegroundColor Yellow
    exit 1
}

# تشغيل Scheduler
$scriptPath = Join-Path $PSScriptRoot "simple_scheduler.py"
& $venvPython $scriptPath --interval $Interval

