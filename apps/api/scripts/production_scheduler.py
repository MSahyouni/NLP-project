"""
Production Scheduler
جدولة إنتاجية لـ Ingestion + Retention + Metrics Aggregation
"""

import sys
import os
import time
from datetime import datetime, timedelta

API_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if API_DIR not in sys.path:
    sys.path.insert(0, API_DIR)

from scripts.venv_guard import require_venv

require_venv()

from scripts.simple_scheduler import fetch_and_save_rss
from core.storage.data_retention import DataRetentionManager
from core.ingestion.metrics import get_metrics_collector
from core.events.metrics import get_early_warning_metrics
from configs.settings import settings
import logging

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def run_ingestion():
    """تشغيل Ingestion"""
    logger.info("🔄 بدء دورة Ingestion...")
    try:
        fetch_and_save_rss()
        logger.info("✅ اكتملت دورة Ingestion")
    except Exception as e:
        logger.error(f"❌ خطأ في Ingestion: {e}")


def run_retention_cleanup():
    """تشغيل Retention Cleanup"""
    logger.info("🧹 بدء Retention Cleanup...")
    try:
        retention_manager = DataRetentionManager()
        retention_manager.cleanup_old_data()
        logger.info("✅ اكتمل Retention Cleanup")
    except Exception as e:
        logger.error(f"❌ خطأ في Retention Cleanup: {e}")


def aggregate_metrics():
    """تجميع Metrics كل ساعة"""
    logger.info("📊 تجميع Metrics...")
    try:
        # تجميع Ingestion Metrics
        metrics_collector = get_metrics_collector()
        # يمكن إضافة منطق تجميع هنا
        
        # تجميع Early Warning Metrics
        warning_metrics = get_early_warning_metrics()
        alert_metrics = warning_metrics.get_metrics(time_window_hours=24)
        
        logger.info(
            f"📊 Metrics Aggregation: "
            f"Alerts: {alert_metrics.total_alerts}, "
            f"Precision: {alert_metrics.precision:.2f}"
        )
    except Exception as e:
        logger.error(f"❌ خطأ في Metrics Aggregation: {e}")


def main():
    """تشغيل Scheduler الرئيسي"""
    logger.info("=" * 60)
    logger.info("🚀 بدء Production Scheduler")
    logger.info("=" * 60)
    
    # إعدادات الجدولة
    ingestion_interval_minutes = int(os.getenv('INGESTION_INTERVAL_MINUTES', 60))
    cleanup_hour = int(os.getenv('RETENTION_CLEANUP_HOUR', '02:00').split(':')[0])
    
    logger.info(f"⏰ Ingestion: كل {ingestion_interval_minutes} دقيقة")
    logger.info(f"⏰ Retention Cleanup: يومياً في الساعة {cleanup_hour}:00")
    logger.info("⏰ Metrics Aggregation: كل ساعة")
    logger.info("\n✅ بدء التشغيل...")
    logger.info("اضغط Ctrl+C للإيقاف\n")
    
    # تتبع آخر تشغيل
    last_ingestion = datetime.now()
    last_metrics = datetime.now()
    last_cleanup_date = datetime.now().date()
    
    try:
        while True:
            now = datetime.now()
            
            # Ingestion (كل X دقيقة)
            if (now - last_ingestion).total_seconds() >= (ingestion_interval_minutes * 60):
                run_ingestion()
                last_ingestion = now
            
            # Metrics Aggregation (كل ساعة)
            if (now - last_metrics).total_seconds() >= 3600:
                aggregate_metrics()
                last_metrics = now
            
            # Retention Cleanup (يومياً في الساعة المحددة)
            if now.hour == cleanup_hour and now.date() != last_cleanup_date:
                run_retention_cleanup()
                last_cleanup_date = now.date()
            
            time.sleep(60)  # فحص كل دقيقة
            
    except KeyboardInterrupt:
        logger.info("\n\n✅ تم إيقاف Scheduler")
    except Exception as e:
        logger.error(f"❌ خطأ في Scheduler: {e}")


if __name__ == "__main__":
    main()
