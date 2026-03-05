"""
Weekly Report Generator
مولد التقرير الأسبوعي
"""

import sys
import os
import json
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.events.metrics import get_early_warning_metrics
from core.ingestion.metrics import get_metrics_collector
from core.storage.database import (
    get_database_engine,
    get_session_factory,
    Document,
    Event
)
from sqlalchemy import func
from configs.settings import settings


def generate_weekly_report(week_number: int) -> dict:
    """
    إنشاء تقرير أسبوعي
    
    Args:
        week_number: رقم الأسبوع (1, 2, 3, 4)
        
    Returns:
        Dictionary مع التقرير
    """
    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()
    
    try:
        # حساب تاريخ البداية والنهاية
        now = datetime.now()
        days_back = (week_number - 1) * 7
        start_date = now - timedelta(days=days_back + 7)
        end_date = now - timedelta(days=days_back)
        
        # 1. Alerts/Day
        warning_metrics = get_early_warning_metrics()
        alerts = [
            alert for alert in warning_metrics.alert_history
            if alert.get('detection_time') and 
            start_date <= datetime.fromisoformat(alert['detection_time']) <= end_date
        ]
        alerts_per_day = len(alerts) / 7 if len(alerts) > 0 else 0
        
        # 2. False Positive Rate
        alert_metrics = warning_metrics.get_metrics(time_window_hours=24 * 7)
        false_positive_rate = alert_metrics.false_positive_rate or 0.0
        
        # 3. Detection Latency P95
        latency_stats = warning_metrics.get_detection_latency_stats()
        detection_latency_p95 = latency_stats.get('p95', 0) / 3600  # تحويل إلى ساعات
        
        # 4. Confirmation Rate
        confirmed = sum(1 for alert in alerts if alert.get('confirmed'))
        confirmation_rate = (confirmed / len(alerts) * 100) if len(alerts) > 0 else 0
        
        # 5. إحصائيات إضافية
        total_docs = session.query(func.count(Document.id)).filter(
            Document.collected_at >= start_date,
            Document.collected_at < end_date
        ).scalar() or 0
        
        total_events = session.query(func.count(Event.id)).filter(
            Event.first_seen >= start_date,
            Event.first_seen < end_date
        ).scalar() or 0
        
        report = {
            "week": week_number,
            "date": now.isoformat(),
            "period": {
                "start": start_date.isoformat(),
                "end": end_date.isoformat()
            },
            "metrics": {
                "alerts_per_day": round(alerts_per_day, 2),
                "false_positive_rate": round(false_positive_rate * 100, 2),
                "detection_latency_p95_hours": round(detection_latency_p95, 2),
                "confirmation_rate": round(confirmation_rate, 2),
                "total_documents": total_docs,
                "total_events": total_events
            },
            "summary": {
                "status": "healthy" if false_positive_rate < 0.2 and detection_latency_p95 < 2 else "needs_attention",
                "notes": ""
            }
        }
        
        return report
        
    finally:
        session.close()


def save_weekly_report(report: dict, output_dir: str = "reports"):
    """حفظ التقرير الأسبوعي"""
    report_dir = Path(output_dir)
    report_dir.mkdir(exist_ok=True)
    
    report_file = report_dir / f"weekly_report_week{report['week']}_{datetime.now().strftime('%Y%m%d')}.json"
    
    with open(report_file, 'w', encoding='utf-8') as f:
        json.dump(report, f, indent=2, ensure_ascii=False, default=str)
    
    print(f"✅ تم حفظ التقرير: {report_file}")
    return report_file


def print_weekly_report(report: dict):
    """طباعة التقرير الأسبوعي"""
    print("\n" + "=" * 60)
    print(f"📊 التقرير الأسبوعي - الأسبوع {report['week']}")
    print("=" * 60)
    
    print(f"\n📅 الفترة:")
    print(f"   من: {report['period']['start']}")
    print(f"   إلى: {report['period']['end']}")
    
    print(f"\n📈 Metrics:")
    metrics = report['metrics']
    print(f"   • Alerts/Day: {metrics['alerts_per_day']}")
    print(f"   • False Positive Rate: {metrics['false_positive_rate']}%")
    print(f"   • Detection Latency P95: {metrics['detection_latency_p95_hours']} ساعة")
    print(f"   • Confirmation Rate: {metrics['confirmation_rate']}%")
    print(f"   • Total Documents: {metrics['total_documents']}")
    print(f"   • Total Events: {metrics['total_events']}")
    
    print(f"\n📊 الحالة:")
    status = report['summary']['status']
    status_icon = "✅" if status == "healthy" else "⚠️"
    print(f"   {status_icon} {status.upper()}")


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Weekly Report Generator")
    parser.add_argument(
        "--week",
        type=int,
        default=1,
        help="رقم الأسبوع (1, 2, 3, 4)"
    )
    parser.add_argument(
        "--output",
        type=str,
        default="reports",
        help="مجلد الإخراج"
    )
    
    args = parser.parse_args()
    
    # إنشاء التقرير
    report = generate_weekly_report(args.week)
    
    # حفظ التقرير
    report_file = save_weekly_report(report, args.output)
    
    # طباعة التقرير
    print_weekly_report(report)
