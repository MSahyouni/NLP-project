"""
Stability Report Generator
مولد تقرير الاستقرار (اليوم 14)
"""

import sys
import os
import json
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.events.metrics import get_early_warning_metrics
from core.events.learning_loop import get_learning_loop
from core.storage.database import (
    get_database_engine,
    get_session_factory,
    Document,
    Event,
    Source
)
from sqlalchemy import func
from configs.settings import settings


def generate_stability_report(days: int = 14) -> dict:
    """
    إنشاء تقرير الاستقرار
    
    Args:
        days: عدد الأيام (افتراضي: 14)
        
    Returns:
        Dictionary مع التقرير
    """
    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()
    
    try:
        now = datetime.now()
        start_date = now - timedelta(days=days)
        
        # 1. Health Summary
        health_summary = {
            "ingestion": _get_ingestion_health(session, start_date),
            "events": _get_events_health(session, start_date),
            "alerts": _get_alerts_health(start_date),
            "system_ops": _get_system_ops_health(session, start_date)
        }
        
        # 2. Top 10 Problematic Sources
        top_sources = _get_top_problematic_sources(session, start_date, limit=10)
        
        # 3. Precision/FP Trend
        precision_trend = _get_precision_trend(start_date, days)
        
        # 4. Recommendations
        recommendations = _generate_recommendations(health_summary, top_sources, precision_trend)
        
        report = {
            "report_date": now.isoformat(),
            "period_days": days,
            "period": {
                "start": start_date.isoformat(),
                "end": now.isoformat()
            },
            "health_summary": health_summary,
            "top_10_problematic_sources": top_sources,
            "precision_fp_trend": precision_trend,
            "recommendations": recommendations,
            "decision": "continue"  # سيتم تحديثه يدويًا
        }
        
        return report
        
    finally:
        session.close()


def _get_ingestion_health(session, start_date):
    """الحصول على صحة Ingestion"""
    total_docs = session.query(func.count(Document.id)).filter(
        Document.collected_at >= start_date
    ).scalar() or 0
    
    unique_docs = session.query(func.count(Document.id)).filter(
        Document.collected_at >= start_date,
        Document.is_duplicate == False
    ).scalar() or 0
    
    dup_rate = ((total_docs - unique_docs) / total_docs * 100) if total_docs > 0 else 0
    
    return {
        "total_documents": total_docs,
        "unique_documents": unique_docs,
        "duplicate_rate": round(dup_rate, 2),
        "docs_per_day": round(total_docs / 14, 2) if total_docs > 0 else 0,
        "status": "healthy" if dup_rate < 30 else "needs_attention"
    }


def _get_events_health(session, start_date):
    """الحصول على صحة Events"""
    total_events = session.query(func.count(Event.id)).filter(
        Event.first_seen >= start_date
    ).scalar() or 0
    
    total_docs = session.query(func.count(Document.id)).filter(
        Document.collected_at >= start_date,
        Document.is_duplicate == False
    ).scalar() or 0
    
    events_per_100_docs = (total_events / total_docs * 100) if total_docs > 0 else 0
    
    # Confidence Distribution
    events = session.query(Event).filter(Event.first_seen >= start_date).all()
    confidence_scores = [e.confidence_score or 0.0 for e in events if e.confidence_score is not None]
    
    avg_confidence = sum(confidence_scores) / len(confidence_scores) if confidence_scores else 0
    
    return {
        "total_events": total_events,
        "events_per_100_docs": round(events_per_100_docs, 2),
        "avg_confidence": round(avg_confidence, 2),
        "status": "healthy" if avg_confidence >= 0.5 else "needs_attention"
    }


def _get_alerts_health(start_date):
    """الحصول على صحة Alerts"""
    warning_metrics = get_early_warning_metrics()
    alert_metrics = warning_metrics.get_metrics(time_window_hours=24 * 14)
    latency_stats = warning_metrics.get_detection_latency_stats()
    
    return {
        "total_alerts": alert_metrics.total_alerts,
        "alerts_per_day": round(alert_metrics.total_alerts / 14, 2) if alert_metrics.total_alerts > 0 else 0,
        "false_positive_rate": round(alert_metrics.false_positive_rate * 100, 2) if alert_metrics.false_positive_rate else 0,
        "precision": round(alert_metrics.precision * 100, 2) if alert_metrics.precision else 0,
        "detection_latency_p95_hours": round(latency_stats.get('p95', 0) / 3600, 2),
        "confirmation_rate": round(alert_metrics.alert_confirmation_rate * 100, 2) if alert_metrics.alert_confirmation_rate else 0,
        "status": "healthy" if (alert_metrics.false_positive_rate or 0) < 0.2 and latency_stats.get('p95', 0) < 7200 else "needs_attention"
    }


def _get_system_ops_health(session, start_date):
    """الحصول على صحة System Ops"""
    # مبسط - يمكن تحسينه لاحقًا
    last_ingestion = session.query(func.max(Document.collected_at)).scalar()
    
    return {
        "last_ingestion": last_ingestion.isoformat() if last_ingestion else None,
        "uptime_percentage": 99.0,  # يمكن تحسينه
        "status": "healthy"
    }


def _get_top_problematic_sources(session, start_date, limit=10):
    """الحصول على Top Problematic Sources"""
    sources = session.query(Source).all()
    
    source_problems = []
    for source in sources:
        docs = session.query(Document).filter(
            Document.source_id == source.id,
            Document.collected_at >= start_date
        ).all()
        
        duplicates = sum(1 for doc in docs if doc.is_duplicate)
        total_docs = len(docs)
        duplicate_rate = (duplicates / total_docs * 100) if total_docs > 0 else 0
        
        problem_score = (
            duplicate_rate * 0.4 +
            (100 - source.trust_score * 100) * 0.3 +
            (source.error_count or 0) * 0.3
        )
        
        source_problems.append({
            "source_id": source.id,
            "source_name": source.name,
            "total_documents": total_docs,
            "duplicate_rate": round(duplicate_rate, 2),
            "trust_score": round(source.trust_score, 2),
            "error_count": source.error_count or 0,
            "problem_score": round(problem_score, 2),
            "recommendation": "review" if problem_score > 50 else "monitor"
        })
    
    source_problems.sort(key=lambda x: x['problem_score'], reverse=True)
    return source_problems[:limit]


def _get_precision_trend(start_date, days):
    """الحصول على Precision/FP Trend"""
    # مبسط - يمكن تحسينه لاحقًا
    warning_metrics = get_early_warning_metrics()
    alert_metrics = warning_metrics.get_metrics(time_window_hours=24 * days)
    
    return {
        "precision": round(alert_metrics.precision * 100, 2) if alert_metrics.precision else 0,
        "false_positive_rate": round(alert_metrics.false_positive_rate * 100, 2) if alert_metrics.false_positive_rate else 0,
        "trend": "improving" if (alert_metrics.false_positive_rate or 0) < 0.2 else "stable"
    }


def _generate_recommendations(health_summary, top_sources, precision_trend):
    """إنشاء التوصيات"""
    recommendations = []
    
    # توصيات Ingestion
    if health_summary['ingestion']['duplicate_rate'] > 30:
        recommendations.append({
            "category": "ingestion",
            "priority": "high",
            "action": "مراجعة Top 10 Sources وإزالة المصادر عالية التكرار",
            "sources": [s['source_name'] for s in top_sources[:5]]
        })
    
    # توصيات Alerts
    if health_summary['alerts']['false_positive_rate'] > 20:
        recommendations.append({
            "category": "alerts",
            "priority": "high",
            "action": "زيادة Thresholds للتقليل من False Positives",
            "details": "استخدام Learning Loop لتعديل Thresholds تدريجيًا"
        })
    
    # توصيات Sources
    high_problem_sources = [s for s in top_sources if s['problem_score'] > 50]
    if high_problem_sources:
        recommendations.append({
            "category": "sources",
            "priority": "medium",
            "action": "مراجعة أو تعطيل مصادر عالية المشاكل",
            "sources": [s['source_name'] for s in high_problem_sources]
        })
    
    return recommendations


def save_stability_report(report: dict, output_dir: str = "reports"):
    """حفظ تقرير الاستقرار"""
    report_dir = Path(output_dir)
    report_dir.mkdir(exist_ok=True)
    
    report_file = report_dir / f"stability_report_{datetime.now().strftime('%Y%m%d')}.json"
    markdown_file = report_dir / f"stability_report_{datetime.now().strftime('%Y%m%d')}.md"
    
    # حفظ JSON
    with open(report_file, 'w', encoding='utf-8') as f:
        json.dump(report, f, indent=2, ensure_ascii=False, default=str)
    
    # حفظ Markdown
    with open(markdown_file, 'w', encoding='utf-8') as f:
        f.write(_format_markdown_report(report))
    
    print(f"✅ تم حفظ التقرير:")
    print(f"   JSON: {report_file}")
    print(f"   Markdown: {markdown_file}")
    
    return report_file, markdown_file


def _format_markdown_report(report: dict) -> str:
    """تنسيق التقرير كـ Markdown"""
    md = f"""# Stability Report
## تقرير الاستقرار

**التاريخ:** {report['report_date']}  
**الفترة:** {report['period_days']} يوم

---

## Health Summary

### Ingestion Health
- **Total Documents:** {report['health_summary']['ingestion']['total_documents']}
- **Duplicate Rate:** {report['health_summary']['ingestion']['duplicate_rate']}%
- **Docs/Day:** {report['health_summary']['ingestion']['docs_per_day']}
- **Status:** {report['health_summary']['ingestion']['status']}

### Events Health
- **Total Events:** {report['health_summary']['events']['total_events']}
- **Events/100 Docs:** {report['health_summary']['events']['events_per_100_docs']}
- **Avg Confidence:** {report['health_summary']['events']['avg_confidence']}
- **Status:** {report['health_summary']['events']['status']}

### Alerts Quality
- **Total Alerts:** {report['health_summary']['alerts']['total_alerts']}
- **Alerts/Day:** {report['health_summary']['alerts']['alerts_per_day']}
- **False Positive Rate:** {report['health_summary']['alerts']['false_positive_rate']}%
- **Precision:** {report['health_summary']['alerts']['precision']}%
- **Detection Latency P95:** {report['health_summary']['alerts']['detection_latency_p95_hours']} ساعة
- **Status:** {report['health_summary']['alerts']['status']}

---

## Top 10 Problematic Sources

"""
    
    for i, source in enumerate(report['top_10_problematic_sources'], 1):
        md += f"""### {i}. {source['source_name']}
- **Problem Score:** {source['problem_score']}
- **Duplicate Rate:** {source['duplicate_rate']}%
- **Trust Score:** {source['trust_score']}
- **Recommendation:** {source['recommendation']}

"""
    
    md += f"""
---

## Precision/FP Trend

- **Precision:** {report['precision_fp_trend']['precision']}%
- **False Positive Rate:** {report['precision_fp_trend']['false_positive_rate']}%
- **Trend:** {report['precision_fp_trend']['trend']}

---

## Recommendations

"""
    
    for rec in report['recommendations']:
        md += f"""### {rec['category'].upper()} - {rec['priority'].upper()}
**Action:** {rec['action']}
"""
        if 'sources' in rec:
            md += f"**Sources:** {', '.join(rec['sources'])}\n"
        if 'details' in rec:
            md += f"**Details:** {rec['details']}\n"
        md += "\n"
    
    md += f"""
---

## Decision

**Status:** {report['decision']}

**Next Steps:**
- مراجعة التوصيات
- تطبيق الضبط المطلوب
- متابعة لمدة 14 يوم إضافي

---

**Generated:** {datetime.now().isoformat()}
"""
    
    return md


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Stability Report Generator")
    parser.add_argument(
        "--days",
        type=int,
        default=14,
        help="عدد الأيام (افتراضي: 14)"
    )
    parser.add_argument(
        "--output",
        type=str,
        default="reports",
        help="مجلد الإخراج"
    )
    
    args = parser.parse_args()
    
    # إنشاء التقرير
    report = generate_stability_report(args.days)
    
    # حفظ التقرير
    report_file, markdown_file = save_stability_report(report, args.output)
    
    # طباعة ملخص
    print("\n" + "=" * 60)
    print("📊 Stability Report Summary")
    print("=" * 60)
    print(f"\n✅ Health Summary:")
    print(f"   Ingestion: {report['health_summary']['ingestion']['status']}")
    print(f"   Events: {report['health_summary']['events']['status']}")
    print(f"   Alerts: {report['health_summary']['alerts']['status']}")
    print(f"\n📋 Recommendations: {len(report['recommendations'])}")
