"""
Stability Metrics Dashboard API
واجهة API للوحة مراقبة الاستقرار (Read-Only)
"""

from fastapi import APIRouter, HTTPException, Depends
from typing import Dict, List, Optional
from datetime import datetime, timedelta
from api.auth.deps import get_current_user
from api.auth.permissions import require_permission
from core.ingestion.metrics import get_metrics_collector
from core.events.metrics import get_early_warning_metrics, get_ai_quality_metrics
from core.events.learning_loop import get_learning_loop
from core.storage.database import (
    get_database_engine,
    get_session_factory,
    Document,
    Event,
    Source
)
from sqlalchemy import func
from sqlalchemy.orm import Session
import logging

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/stability", tags=["Stability Metrics"])


def get_db_session():
    """الحصول على DB Session"""
    from configs.settings import settings
    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()
    try:
        yield session
    finally:
        session.close()


# ============================================
# A. Ingestion Health
# ============================================

@router.get("/ingestion/health")
async def get_ingestion_health(
    hours: int = 24,
    current_user: dict = Depends(get_current_user),
    session: Session = Depends(get_db_session)
):
    """الحصول على صحة Ingestion"""
    try:
        now = datetime.now()
        start_time = now - timedelta(hours=hours)
        
        # إحصائيات المستندات
        total_docs = session.query(func.count(Document.id)).filter(
            Document.collected_at >= start_time
        ).scalar() or 0
        
        unique_docs = session.query(func.count(Document.id)).filter(
            Document.collected_at >= start_time,
            Document.is_duplicate == False
        ).scalar() or 0
        
        duplicate_docs = total_docs - unique_docs
        dup_rate = (duplicate_docs / total_docs * 100) if total_docs > 0 else 0
        
        # حساب Docs/hour
        docs_per_hour = total_docs / hours if hours > 0 else 0
        
        # Fetch Time (من Metrics - مبسط)
        # يمكن تحسينه لاحقًا لجلب من Metrics الفعلية
        metrics_collector = get_metrics_collector()
        raw_metrics = metrics_collector.get_current_metrics() if hasattr(metrics_collector, "get_current_metrics") else None
        current_metrics = _ingestion_metrics_to_fetch_dict(raw_metrics)
        
        fetch_times = current_metrics.get("fetch_times", [])
        p50_fetch = _percentile(fetch_times, 50) if fetch_times else 0
        p95_fetch = _percentile(fetch_times, 95) if fetch_times else 0
        p99_fetch = _percentile(fetch_times, 99) if fetch_times else 0
        
        # Error Rate (من Metrics - مبسط)
        error_count = current_metrics.get("error_count", 0)
        total_attempts = current_metrics.get("total_attempts", max(total_docs, 1))
        error_rate = (error_count / total_attempts * 100) if total_attempts > 0 else 0
        
        # Top 10 Problematic Sources
        top_sources = _get_top_problematic_sources(session, hours=hours, limit=10)
        
        return {
            "period_hours": hours,
            "metrics": {
                "docs_per_hour": round(docs_per_hour, 2),
                "total_documents": total_docs,
                "unique_documents": unique_docs,
                "duplicate_documents": duplicate_docs,
                "duplicate_rate": round(dup_rate, 2),
                "fetch_time": {
                    "p50": round(p50_fetch, 2),
                    "p95": round(p95_fetch, 2),
                    "p99": round(p99_fetch, 2)
                },
                "error_rate": round(error_rate, 2),
                "error_count": error_count
            },
            "top_problematic_sources": top_sources,
            "alerts": _check_ingestion_alerts(dup_rate, p95_fetch, error_rate)
        }
        
    except Exception as e:
        logger.error(f"خطأ في get_ingestion_health: {e}")
        raise HTTPException(status_code=500, detail=f"خطأ في جلب بيانات Ingestion: {str(e)}")


# ============================================
# B. Event Engine Health
# ============================================

@router.get("/events/health")
async def get_events_health(
    hours: int = 24,
    current_user: dict = Depends(get_current_user),
    session: Session = Depends(get_db_session)
):
    """الحصول على صحة Event Engine"""
    try:
        now = datetime.now()
        start_time = now - timedelta(hours=hours)
        
        # إحصائيات الأحداث
        total_events = session.query(func.count(Event.id)).filter(
            Event.first_seen >= start_time
        ).scalar() or 0
        
        total_docs = session.query(func.count(Document.id)).filter(
            Document.collected_at >= start_time,
            Document.is_duplicate == False
        ).scalar() or 0
        
        events_per_100_docs = (total_events / total_docs * 100) if total_docs > 0 else 0
        
        # متوسط الأدلة لكل حدث
        events_with_docs = session.query(Event).filter(
            Event.first_seen >= start_time
        ).all()
        
        avg_evidence = 0
        if events_with_docs:
            total_evidence = sum(len(event.documents or []) for event in events_with_docs)
            avg_evidence = total_evidence / len(events_with_docs) if events_with_docs else 0
        
        # Confidence Distribution
        confidence_scores = [
            event.confidence_score or 0.0 
            for event in events_with_docs 
            if event.confidence_score is not None
        ]
        
        confidence_dist = {
            "high": len([s for s in confidence_scores if s >= 0.7]),
            "medium": len([s for s in confidence_scores if 0.4 <= s < 0.7]),
            "low": len([s for s in confidence_scores if s < 0.4])
        }
        
        return {
            "period_hours": hours,
            "metrics": {
                "total_events": total_events,
                "events_per_100_docs": round(events_per_100_docs, 2),
                "avg_evidence_per_event": round(avg_evidence, 2),
                "confidence_distribution": confidence_dist
            }
        }
        
    except Exception as e:
        logger.error(f"خطأ في get_events_health: {e}")
        raise HTTPException(status_code=500, detail=f"خطأ في جلب بيانات Events: {str(e)}")


# ============================================
# C. Early Warning Quality
# ============================================

@router.get("/alerts/quality")
async def get_alerts_quality(
    hours: int = 24,
    current_user: dict = Depends(get_current_user)
):
    """الحصول على جودة Early Warning"""
    try:
        warning_metrics = get_early_warning_metrics()
        alert_metrics = warning_metrics.get_metrics(time_window_hours=hours)
        
        # Alerts/day حسب النوع
        alerts_by_type = {}
        for alert in warning_metrics.alert_history:
            alert_type = alert.get('alert_type', 'UNKNOWN')
            alerts_by_type[alert_type] = alerts_by_type.get(alert_type, 0) + 1
        
        # Detection Latency Stats
        latency_stats = warning_metrics.get_detection_latency_stats()
        
        return {
            "period_hours": hours,
            "metrics": {
                "total_alerts": alert_metrics.total_alerts,
                "alerts_per_day": round(alert_metrics.total_alerts / (hours / 24), 2) if hours > 0 else 0,
                "alerts_by_type": alerts_by_type,
                "confirmation_rate": round(alert_metrics.alert_confirmation_rate * 100, 2) if alert_metrics.alert_confirmation_rate else 0,
                "false_positive_rate": round(alert_metrics.false_positive_rate * 100, 2) if alert_metrics.false_positive_rate else 0,
                "precision": round(alert_metrics.precision * 100, 2) if alert_metrics.precision else 0,
                "detection_latency": {
                    "p50": round(latency_stats.get('p50', 0), 2),
                    "p95": round(latency_stats.get('p95', 0), 2),
                    "p99": round(latency_stats.get('p99', 0), 2),
                    "avg": round(latency_stats.get('avg', 0), 2)
                }
            },
            "alerts": _check_alerts_quality(alert_metrics, latency_stats)
        }
        
    except Exception as e:
        logger.error(f"خطأ في get_alerts_quality: {e}")
        raise HTTPException(status_code=500, detail=f"خطأ في جلب بيانات Alerts: {str(e)}")


# ============================================
# D. Human-in-the-Loop Impact
# ============================================

@router.get("/human-impact")
async def get_human_impact(
    hours: int = 24,
    current_user: dict = Depends(get_current_user),
    session: Session = Depends(get_db_session)
):
    """الحصول على تأثير Human-in-the-Loop"""
    try:
        learning_loop = get_learning_loop()
        learning_stats = learning_loop.get_learning_statistics()
        
        # Confirm vs Reject (من Events)
        now = datetime.now()
        start_time = now - timedelta(hours=hours)
        
        # Trust Score Drift (من Learning Loop)
        source_updates = learning_stats.get('source_updates', {})
        trust_drifts = []
        for source_id, stats in source_updates.items():
            if stats.get('recent_avg_change'):
                source = session.query(Source).filter(Source.id == source_id).first()
                if source:
                    trust_drifts.append({
                        "source_id": source_id,
                        "source_name": source.name,
                        "current_trust": source.trust_score,
                        "recent_avg_change": stats.get('recent_avg_change', 0),
                        "total_updates": stats.get('total_updates', 0)
                    })
        
        # Threshold Adjustments
        threshold_updates = learning_stats.get('threshold_updates', {})
        
        return {
            "period_hours": hours,
            "metrics": {
                "trust_score_drifts": trust_drifts[:10],  # Top 10
                "threshold_adjustments": {
                    threshold_type: {
                        "current_value": stats.get('current_value'),
                        "total_updates": stats.get('total_updates', 0)
                    }
                    for threshold_type, stats in threshold_updates.items()
                },
                "learning_rate": learning_stats.get('learning_rate', 0.0)
            }
        }
        
    except Exception as e:
        logger.error(f"خطأ في get_human_impact: {e}")
        raise HTTPException(status_code=500, detail=f"خطأ في جلب بيانات Human Impact: {str(e)}")


# ============================================
# E. System Ops
# ============================================

@router.get("/system/ops")
async def get_system_ops(
    current_user: dict = Depends(get_current_user),
    session: Session = Depends(get_db_session)
):
    """الحصول على حالة System Ops"""
    try:
        # Worker Uptime (من Metrics - مبسط)
        # يمكن تحسينه لاحقًا
        
        # Scheduler Runs (من آخر Ingestion)
        last_ingestion = session.query(func.max(Document.collected_at)).scalar()
        last_ingestion_time = last_ingestion.isoformat() if last_ingestion else None
        
        # Backup Status (مبسط - من آخر Backup time في metadata)
        # يمكن تحسينه لاحقًا
        
        return {
            "worker_uptime": {
                "status": "healthy",  # يمكن تحسينه
                "last_check": datetime.now().isoformat()
            },
            "scheduler": {
                "last_ingestion": last_ingestion_time,
                "status": "running" if last_ingestion and (datetime.now() - last_ingestion).total_seconds() < 3600 else "warning"
            },
            "backup": {
                "status": "ok",  # يمكن تحسينه
                "last_backup": None  # يمكن تحسينه
            }
        }
        
    except Exception as e:
        logger.error(f"خطأ في get_system_ops: {e}")
        raise HTTPException(status_code=500, detail=f"خطأ في جلب بيانات System Ops: {str(e)}")


# ============================================
# Summary Endpoint
# ============================================

# ============================================
# AI Quality Metrics
# ============================================

@router.get("/ai/quality")
@require_permission("ai.quality.view")
async def get_ai_quality(
    hours: int = 24,
    task: Optional[str] = None,
    current_user: dict = Depends(get_current_user)
):
    """الحصول على مقاييس جودة AI"""
    try:
        ai_quality_metrics = get_ai_quality_metrics()
        stats = ai_quality_metrics.get_quality_stats(task=task, hours=hours)
        
        return {
            "period_hours": hours,
            "task": task or "all",
            "metrics": stats,
            "summary": {
                "avg_quality": stats.get("avg_quality", 0.0),
                "avg_confidence": stats.get("avg_confidence", 0.0),
                "total_outputs": stats.get("total_outputs", 0),
                "quality_by_task": stats.get("by_task", {})
            }
        }
        
    except Exception as e:
        logger.error(f"خطأ في get_ai_quality: {e}")
        raise HTTPException(status_code=500, detail=f"خطأ في جلب مقاييس جودة AI: {str(e)}")


@router.get("/ai/output/{output_id}/evaluate")
@require_permission("ai.quality.view")
async def evaluate_ai_output(
    output_id: str,
    current_user: dict = Depends(get_current_user)
):
    """تقييم AI Output معين"""
    try:
        ai_quality_metrics = get_ai_quality_metrics()
        metrics = ai_quality_metrics.evaluate_ai_output(output_id)
        
        if not metrics:
            raise HTTPException(status_code=404, detail="AI Output غير موجود")
        
        return {
            "output_id": output_id,
            "evaluation": metrics,
            "summary": {
                "overall_quality": metrics.get("overall_quality", 0.0),
                "confidence": metrics.get("confidence", 0.0),
                "evidence_coverage": metrics.get("evidence_coverage", {}).get("coverage_percentage", 0.0),
                "consistency": metrics.get("consistency", {}).get("consistency_score", 0.0),
                "readability": metrics.get("readability", {}).get("readability_score", 0.0)
            }
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"خطأ في evaluate_ai_output: {e}")
        raise HTTPException(status_code=500, detail=f"خطأ في تقييم AI Output: {str(e)}")


@router.get("/summary")
async def get_stability_summary(
    hours: int = 24,
    current_user: dict = Depends(get_current_user)
):
    """الحصول على ملخص الاستقرار"""
    try:
        # جمع البيانات من جميع Endpoints
        # (يمكن تحسينه لاحقًا)
        
        return {
            "period_hours": hours,
            "timestamp": datetime.now().isoformat(),
            "sections": {
                "ingestion": "/stability/ingestion/health",
                "events": "/stability/events/health",
                "alerts": "/stability/alerts/quality",
                "human_impact": "/stability/human-impact",
                "system_ops": "/stability/system/ops",
                "ai_quality": "/stability/ai/quality"
            }
        }
        
    except Exception as e:
        logger.error(f"خطأ في get_stability_summary: {e}")
        raise HTTPException(status_code=500, detail=f"خطأ في جلب الملخص: {str(e)}")


# ============================================
# Helper Functions
# ============================================

def _ingestion_metrics_to_fetch_dict(raw) -> dict:
    """
    Convert Optional[IngestionMetrics] to dict with fetch_times, error_count, total_attempts.
    Handles None (no active collection) and IngestionMetrics (not a dict).
    """
    if raw is None:
        return {}
    if isinstance(raw, dict):
        return raw
    out: Dict = {"fetch_times": [], "error_count": 0, "total_attempts": 0}
    sm = getattr(raw, "source_metrics", None) or {}
    for m in sm.values():
        out["fetch_times"].append(getattr(m, "avg_fetch_time", 0.0))
        out["error_count"] += getattr(m, "error_count", 0)
        out["total_attempts"] += getattr(m, "fetch_count", 0)
    if out["total_attempts"] == 0:
        out["total_attempts"] = max(getattr(raw, "total_documents_fetched", 0), 1)
    return out


def _percentile(values: List[float], percentile: int) -> float:
    """حساب Percentile"""
    if not values:
        return 0.0
    sorted_values = sorted(values)
    index = int(len(sorted_values) * (percentile / 100))
    return sorted_values[min(index, len(sorted_values) - 1)]


def _get_top_problematic_sources(session: Session, hours: int = 24, limit: int = 10) -> List[Dict]:
    """الحصول على Top Problematic Sources"""
    try:
        now = datetime.now()
        start_time = now - timedelta(hours=hours)
        
        sources = session.query(Source).all()
        
        source_problems = []
        for source in sources:
            docs = session.query(Document).filter(
                Document.source_id == source.id,
                Document.collected_at >= start_time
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
                "problem_score": round(problem_score, 2)
            })
        
        source_problems.sort(key=lambda x: x['problem_score'], reverse=True)
        return source_problems[:limit]
        
    except Exception as e:
        logger.error(f"خطأ في _get_top_problematic_sources: {e}")
        return []


def _check_ingestion_alerts(dup_rate: float, p95_fetch: float, error_rate: float) -> List[Dict]:
    """فحص تنبيهات Ingestion"""
    alerts = []
    
    if dup_rate > 30:
        alerts.append({
            "level": "warning",
            "message": f"نسبة التكرار عالية: {dup_rate:.2f}%",
            "threshold": 30
        })
    
    if p95_fetch > 10:  # 10 ثواني
        alerts.append({
            "level": "warning",
            "message": f"زمن الجلب P95 عالي: {p95_fetch:.2f}s",
            "threshold": 10
        })
    
    if error_rate > 5:
        alerts.append({
            "level": "error",
            "message": f"معدل الأخطاء عالي: {error_rate:.2f}%",
            "threshold": 5
        })
    
    return alerts


def _check_alerts_quality(alert_metrics, latency_stats: Dict) -> List[Dict]:
    """فحص جودة Alerts"""
    alerts = []
    
    if alert_metrics.false_positive_rate and alert_metrics.false_positive_rate > 0.2:
        alerts.append({
            "level": "warning",
            "message": f"False Positive Rate عالي: {alert_metrics.false_positive_rate * 100:.2f}%",
            "threshold": 20
        })
    
    p95_latency = latency_stats.get('p95', 0)
    if p95_latency > 7200:  # 2 ساعة
        alerts.append({
            "level": "warning",
            "message": f"Detection Latency P95 عالي: {p95_latency / 3600:.2f} ساعة",
            "threshold": 2
        })
    
    return alerts
