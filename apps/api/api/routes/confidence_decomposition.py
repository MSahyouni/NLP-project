"""
Confidence Decomposition API
تفكيك الثقة إلى مكونات
"""

import logging
from typing import Dict, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from api.auth.deps import get_current_user
from core.storage.database import (
    get_database_engine,
    get_session_factory,
    Event,
    Alert,
    Document,
    EventDocument,
    AIOutput
)
from configs.settings import settings
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/confidence", tags=["Confidence Decomposition"])


@router.get("/event/{event_id}")
async def get_event_confidence_decomposition(
    event_id: str,
    current_user: dict = Depends(get_current_user)
):
    """
    تفكيك ثقة الحدث إلى مكونات
    
    Returns:
        {
            "total_confidence": 78,
            "components": {
                "source_diversity": {"score": 30, "max": 40, "percentage": 75},
                "evidence_count": {"score": 25, "max": 30, "percentage": 83},
                "consistency": {"score": 15, "max": 20, "percentage": 75},
                "recency": {"score": 8, "max": 10, "percentage": 80}
            }
        }
    """
    try:
        engine = get_database_engine(settings.DATABASE_URL)
        Session = get_session_factory(engine)
        session = Session()
        
        try:
            event = session.query(Event).filter(Event.id == event_id).first()
            if not event:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="الحدث غير موجود"
                )
            
            # 1. Source Diversity (30% من الثقة)
            event_docs = (
                session.query(Document, EventDocument)
                .join(EventDocument, EventDocument.document_id == Document.id)
                .filter(EventDocument.event_id == event_id)
                .all()
            )
            
            unique_sources = set()
            source_trust_scores = []
            for doc, event_doc in event_docs:
                if doc.source:
                    unique_sources.add(doc.source)
                # Trust score من metadata
                if doc.meta_data and isinstance(doc.meta_data, dict):
                    trust = doc.meta_data.get('source_trust_score', 0.5)
                    source_trust_scores.append(trust)
            
            source_diversity_score = min(30, len(unique_sources) * 3)  # 10 مصادر = 30
            source_trust_avg = sum(source_trust_scores) / len(source_trust_scores) if source_trust_scores else 0.5
            source_diversity_score = int(source_diversity_score * source_trust_avg)
            
            # 2. Evidence Count (25% من الثقة)
            evidence_count = len(event_docs)
            evidence_count_score = min(25, evidence_count * 2)  # 12+ أدلة = 25
            
            # 3. Consistency (15% من الثقة)
            # جلب AI Outputs لنفس الحدث
            ai_outputs = session.query(AIOutput).filter(
                AIOutput.object_type == "event",
                AIOutput.object_id == event_id,
                AIOutput.status == "active"
            ).order_by(AIOutput.created_at.desc()).limit(3).all()
            
            consistency_score = 15  # افتراضي
            if len(ai_outputs) >= 2:
                # مقارنة بسيطة
                confidences = [out.confidence or 0 for out in ai_outputs]
                if confidences:
                    avg_confidence = sum(confidences) / len(confidences)
                    std_dev = (sum((c - avg_confidence) ** 2 for c in confidences) / len(confidences)) ** 0.5
                    # كلما قل الانحراف المعياري، زادت الثقة
                    consistency_score = max(5, 15 - int(std_dev / 10))
            
            # 4. Recency (10% من الثقة)
            now = datetime.now()
            if event.last_updated:
                hours_ago = (now - event.last_updated).total_seconds() / 3600
                # كلما كان أحدث، زادت النقاط
                if hours_ago <= 1:
                    recency_score = 10
                elif hours_ago <= 6:
                    recency_score = 8
                elif hours_ago <= 24:
                    recency_score = 6
                elif hours_ago <= 72:
                    recency_score = 4
                else:
                    recency_score = 2
            else:
                recency_score = 5
            
            # Total Confidence
            total_confidence = source_diversity_score + evidence_count_score + consistency_score + recency_score
            
            return {
                "object_type": "event",
                "object_id": event_id,
                "total_confidence": total_confidence,
                "components": {
                    "source_diversity": {
                        "score": source_diversity_score,
                        "max": 30,
                        "percentage": int((source_diversity_score / 30) * 100) if source_diversity_score > 0 else 0,
                        "details": {
                            "unique_sources": len(unique_sources),
                            "avg_trust_score": round(source_trust_avg, 2)
                        }
                    },
                    "evidence_count": {
                        "score": evidence_count_score,
                        "max": 25,
                        "percentage": int((evidence_count_score / 25) * 100) if evidence_count_score > 0 else 0,
                        "details": {
                            "total_documents": evidence_count
                        }
                    },
                    "consistency": {
                        "score": consistency_score,
                        "max": 15,
                        "percentage": int((consistency_score / 15) * 100) if consistency_score > 0 else 0,
                        "details": {
                            "ai_outputs_count": len(ai_outputs)
                        }
                    },
                    "recency": {
                        "score": recency_score,
                        "max": 10,
                        "percentage": int((recency_score / 10) * 100) if recency_score > 0 else 0,
                        "details": {
                            "hours_since_update": round((now - event.last_updated).total_seconds() / 3600, 1) if event.last_updated else None
                        }
                    }
                }
            }
            
        finally:
            session.close()
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get confidence decomposition | Event={event_id} | Error={e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"فشل في جلب تفكيك الثقة: {str(e)}"
        )


@router.get("/alert/{alert_id}")
async def get_alert_confidence_decomposition(
    alert_id: str,
    current_user: dict = Depends(get_current_user)
):
    """
    تفكيك ثقة التنبيه إلى مكونات
    """
    try:
        engine = get_database_engine(settings.DATABASE_URL)
        Session = get_session_factory(engine)
        session = Session()
        
        try:
            alert = session.query(Alert).filter(Alert.id == alert_id).first()
            if not alert:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="التنبيه غير موجود"
                )
            
            # للتنبيهات، نستخدم Event المرتبط
            if alert.event_id:
                return await get_event_confidence_decomposition(alert.event_id, current_user)
            else:
                # تنبيه بدون event (مثل Spike Alert)
                return {
                    "object_type": "alert",
                    "object_id": alert_id,
                    "total_confidence": 50,  # افتراضي
                    "components": {
                        "alert_type": {
                            "score": 30,
                            "max": 40,
                            "percentage": 75,
                            "details": {"type": alert.alert_type}
                        },
                        "severity": {
                            "score": 20,
                            "max": 30,
                            "percentage": 67,
                            "details": {"severity": alert.severity}
                        }
                    }
                }
            
        finally:
            session.close()
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get alert confidence decomposition | Alert={alert_id} | Error={e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"فشل في جلب تفكيك الثقة: {str(e)}"
        )
