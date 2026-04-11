#!/bin/bash
# Bash Script to Start Scheduler
# سكربت Bash لتشغيل Scheduler

INTERVAL=${1:-60}
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
API_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
ROOT_DIR="$(cd "$API_DIR/../.." && pwd)"

VENV_PYTHON=""
if [ -x "$ROOT_DIR/.venv/bin/python" ]; then
    VENV_PYTHON="$ROOT_DIR/.venv/bin/python"
elif [ -x "$API_DIR/.venv/bin/python" ]; then
    VENV_PYTHON="$API_DIR/.venv/bin/python"
elif [ -x "$API_DIR/venv/bin/python" ]; then
    VENV_PYTHON="$API_DIR/venv/bin/python"
fi

echo "=================================================="
echo "🚀 تشغيل Scheduler - Basir-OSINT"
echo "=================================================="
echo ""
echo "⏰ الفترة: كل $INTERVAL دقيقة"
echo ""

# فرض البيئة الافتراضية
if [ -z "$VENV_PYTHON" ]; then
    echo "❌ لم يتم العثور على Python داخل بيئة افتراضية (.venv/venv)."
    echo "   أنشئها أولاً من جذر المشروع: python3 -m venv .venv"
    exit 1
fi

# تشغيل Scheduler
"$VENV_PYTHON" "$SCRIPT_DIR/simple_scheduler.py" --interval "$INTERVAL"

