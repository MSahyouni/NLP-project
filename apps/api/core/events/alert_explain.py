"""
Alert Explanation - AI Reasoning Note للتنبيهات
AI-powered explanation for alerts
"""

import logging
import json
from typing import Dict, List, Optional, Any
from datetime import datetime

from core.ai import get_ai_cfg, explain_alert as ai_explain_alert_func, AIExplainAlert
from core.ai.schemas import AlertExplanation  # Backward compatibility
from configs.settings import settings
from core.storage.database import (
    get_session_factory,
    get_database_engine,
    Alert,
    Event,
    Document,
    EventDocument
)

logger = logging.getLogger(__name__)


def build_alert_context(alert_id: str) -> Dict[str, Any]:
    """
    بناء سياق التنبيه من الحدث والمقاييس
    
    Returns:
        Dict containing: alert, event, metrics, sources, baseline
    """
    engine = get_database_engine(settings.DATABASE_URL)
    session_factory = get_session_factory(engine)
    with session_factory() as session:
        # جلب التنبيه من قاعدة البيانات
        alert = session.query(Alert).filter(Alert.id == alert_id).first()
        
        # إذا لم يُوجد في قاعدة البيانات، جرب EarlyWarningMetrics (للـ Spike Alerts المؤقتة)
        if not alert:
            try:
                from core.events.metrics import get_early_warning_metrics
                warning_metrics = get_early_warning_metrics()
                
                # البحث في alert_history
                alert_record = None
                for alert_data in warning_metrics.alert_history:
                    if alert_data.get('alert_id') == alert_id:
                        alert_record = alert_data
                        break
                
                if alert_record:
                    # إنشاء Alert object مؤقت من البيانات
                    from core.storage.database import Alert as AlertModel
                    alert = AlertModel(
                        id=alert_id,
                        event_id=alert_record.get('event_id', ''),
                        alert_type=alert_record.get('alert_type', 'UNKNOWN'),
                        level='TACTICAL',  # افتراضي
                        severity='MEDIUM',  # افتراضي
                        message=f"تنبيه {alert_record.get('alert_type', 'UNKNOWN')}",
                        explanation=None,
                        created_at=alert_record.get('detection_time', datetime.now()),
                        meta_data={'from_memory': True, 'alert_record': alert_record}
                    )
                else:
                    raise ValueError(f"Alert not found: {alert_id}")
            except Exception as e:
                logger.warning(f"Failed to find alert in memory: {e}")
                raise ValueError(f"Alert not found: {alert_id}")
        
        # التحقق إذا كان Alert مؤقت (من الذاكرة)
        is_temporary = alert.meta_data and alert.meta_data.get('from_memory', False) if alert.meta_data else False
        
        # جلب الحدث المرتبط
        event = None
        if alert.event_id:
            event = session.query(Event).filter(Event.id == alert.event_id).first()
        
        # جلب المستندات المرتبطة بالحدث
        event_docs = []
        if event:
            event_docs = (
                session.query(Document)
                .join(EventDocument)
                .filter(EventDocument.event_id == alert.event_id)
                .order_by(EventDocument.relevance_score.desc())
                .limit(10)
                .all()
            )
        
        # للمنبهات المؤقتة (Spike Alerts)، جلب مستندات حديثة
        if is_temporary and not event_docs:
            event_docs = (
                session.query(Document)
                .order_by(Document.collected_at.desc())
                .limit(10)
                .all()
            )
        
        # المصادر الرئيسية
        sources = []
        if event_docs:
            source_counts = {}
            for doc in event_docs:
                source = doc.source or "غير معروف"
                source_counts[source] = source_counts.get(source, 0) + 1
            sources = [
                {"name": name, "count": count}
                for name, count in sorted(source_counts.items(), key=lambda x: x[1], reverse=True)[:5]
            ]
        
        # المقاييس (من metadata أو من الحدث)
        metrics = alert.meta_data.get("metrics", {}) if alert.meta_data else {}
        if not metrics:
            if event:
                metrics = {
                    "source_count": event.source_count or 0,
                    "confidence_score": event.confidence_score or 0.0,
                    "trend_score": event.trend_score or 0.0
                }
            elif is_temporary:
                # للمنبهات المؤقتة، استخدام metadata من alert_record
                alert_record = alert.meta_data.get('alert_record', {}) if alert.meta_data else {}
                metrics = {
                    "source_count": len(event_docs),
                    "confidence_score": 0.5,
                    "trend_score": 0.0
                }
        
        # Baseline (من metadata أو افتراضي)
        baseline = alert.meta_data.get("baseline", {}) if alert.meta_data else {}
        if not baseline:
            baseline = {
                "avg_sources_per_hour": 2.0,
                "avg_confidence": 0.5,
                "normal_pattern": "نشاط عادي"
            }
        
        return {
            "alert": alert,
            "event": event,
            "metrics": metrics,
            "sources": sources,
            "baseline": baseline
        }


def ai_explain_alert(alert_id: str, force_regenerate: bool = False) -> AlertExplanation:
    """
    توليد تفسير AI لتنبيه
    
    Args:
        alert_id: معرف التنبيه
        force_regenerate: إجبار إعادة التوليد
    
    Returns:
        AlertExplanation: تفسير منظم
    """
    engine = get_database_engine(settings.DATABASE_URL)
    session_factory = get_session_factory(engine)
    
    with session_factory() as session:
        # التحقق من وجود تفسير سابق
        alert = session.query(Alert).filter(Alert.id == alert_id).first()
        
        # إذا لم يُوجد في قاعدة البيانات، جرب EarlyWarningMetrics (للـ Spike Alerts المؤقتة)
        is_temporary_alert = False
        if not alert:
            try:
                from core.events.metrics import get_early_warning_metrics
                warning_metrics = get_early_warning_metrics()
                
                # البحث في alert_history
                alert_record = None
                for alert_data in warning_metrics.alert_history:
                    if alert_data.get('alert_id') == alert_id:
                        alert_record = alert_data
                        break
                
                if alert_record:
                    # إنشاء Alert object مؤقت من البيانات
                    alert = Alert(
                        id=alert_id,
                        event_id=alert_record.get('event_id', ''),
                        alert_type=alert_record.get('alert_type', 'UNKNOWN'),
                        level='TACTICAL',  # افتراضي
                        severity='MEDIUM',  # افتراضي
                        message=f"تنبيه {alert_record.get('alert_type', 'UNKNOWN')}",
                        explanation=None,
                        created_at=alert_record.get('detection_time', datetime.now()),
                        meta_data={'from_memory': True, 'alert_record': alert_record}
                    )
                    is_temporary_alert = True
                else:
                    raise ValueError(f"Alert not found: {alert_id}")
            except Exception as e:
                logger.warning(f"Failed to find alert in memory: {e}")
                raise ValueError(f"Alert not found: {alert_id}")
        
        # إذا كان هناك تفسير موجود ولا نريد إعادة التوليد (فقط للـ Alerts المحفوظة)
        if not force_regenerate and not is_temporary_alert and alert.ai_explanation:
            try:
                # محاولة تحليل التفسير الموجود
                explanation_data = json.loads(alert.ai_explanation) if isinstance(alert.ai_explanation, str) else alert.ai_explanation
                return AlertExplanation(**explanation_data)
            except Exception as e:
                logger.warning(f"Failed to parse existing explanation, regenerating: {e}")
        
        # بناء السياق
        context = build_alert_context(alert_id)
        
        # بناء context للـ AI (صغير ومركز)
        ai_context = {
            "alert_id": alert_id,
            "alert_type": context["alert"].alert_type or "UNKNOWN",
            "severity": context["alert"].severity or "MEDIUM",
            "region": "غير محدد",
            "metrics": context["metrics"],
            "sources": context["sources"],
            "baseline": context["baseline"],
        }
        
        # المناطق الجغرافية
        if context["event"] and context["event"].geographic_locations:
            locs = context["event"].geographic_locations
            if isinstance(locs, list) and len(locs) > 0:
                if isinstance(locs[0], dict):
                    ai_context["region"] = ", ".join([loc.get("name", "") for loc in locs[:3]])
                else:
                    ai_context["region"] = ", ".join([str(loc) for loc in locs[:3]])
        
        # استدعاء AI باستخدام النظام الجديد
        cfg = get_ai_cfg(settings)
        explanation = ai_explain_alert_func(cfg, ai_context)
        
        # تحويل AIExplainAlert إلى AlertExplanation للتوافق
        explanation_dict = explanation.model_dump()
        legacy_explanation = AlertExplanation(
            why_now=explanation.why_now,
            what_changed="\n".join(explanation.what_changed) if explanation.what_changed else "لا تغيير",
            key_evidence=explanation.key_evidence,
            risks=explanation.risks,
            next_questions=explanation.next_questions,
        )
        
        # حفظ في قاعدة البيانات (فقط للـ Alerts المحفوظة)
        if not is_temporary_alert:
            alert.ai_explanation = json.dumps(legacy_explanation.model_dump(), ensure_ascii=False)
            alert.ai_explained_at = datetime.now()
            session.commit()
        else:
            # للـ Alerts المؤقتة، حفظ في metadata فقط
            logger.info(f"⚠️ Temporary alert explanation generated (not saved to DB) | Alert={alert_id}")
        
        logger.info(f"✅ Alert explanation generated | Alert={alert_id} | Confidence={explanation.confidence}")
        
        return legacy_explanation
