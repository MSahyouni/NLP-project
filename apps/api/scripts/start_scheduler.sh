#!/bin/bash
# Bash Script to Start Scheduler
# سكربت Bash لتشغيل Scheduler

INTERVAL=${1:-60}

echo "=================================================="
echo "🚀 تشغيل Scheduler - Basir-OSINT"
echo "=================================================="
echo ""
echo "⏰ الفترة: كل $INTERVAL دقيقة"
echo ""

# تفعيل البيئة الافتراضية
if [ -d "venv" ]; then
    source venv/bin/activate
elif [ -d ".venv" ]; then
    source .venv/bin/activate
else
    echo "⚠️  لم يتم العثور على البيئة الافتراضية"
    echo "   تأكد من تفعيلها يدوياً"
    echo ""
fi

# تشغيل Scheduler
python scripts/simple_scheduler.py --interval $INTERVAL

