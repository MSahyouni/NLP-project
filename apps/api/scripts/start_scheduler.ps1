# PowerShell Script to Start Scheduler
# سكربت PowerShell لتشغيل Scheduler

param(
    [int]$Interval = 60
)

Write-Host "==================================================" -ForegroundColor Cyan
Write-Host "🚀 تشغيل Scheduler - Basir-OSINT" -ForegroundColor Green
Write-Host "==================================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "⏰ الفترة: كل $Interval دقيقة" -ForegroundColor Yellow
Write-Host ""

# تفعيل البيئة الافتراضية
$venvPath = Join-Path $PSScriptRoot ".." "venv" "Scripts" "Activate.ps1"
if (Test-Path $venvPath) {
    & $venvPath
} else {
    Write-Host "⚠️  لم يتم العثور على البيئة الافتراضية" -ForegroundColor Yellow
    Write-Host "   تأكد من تفعيلها يدوياً" -ForegroundColor Yellow
    Write-Host ""
}

# تشغيل Scheduler
$scriptPath = Join-Path $PSScriptRoot "simple_scheduler.py"
python $scriptPath --interval $Interval

