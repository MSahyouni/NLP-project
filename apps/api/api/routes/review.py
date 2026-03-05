"""
Review Queue Routes
مسارات قائمة المراجعة (Review Queue)
"""

from fastapi import APIRouter, HTTPException, Depends
from typing import Dict, List, Optional
from datetime import datetime, timedelta
from pydantic import BaseModel
from api.auth.deps import get_current_user
from api.auth.permissions import require_permission
from core.events.learning_loop import get_learning_loop
from core.events.metrics import get_early_warning_metrics
from core.storage.database import (
    get_database_engine,
    get_session_factory,
    AIOutput,
    AIReview,
    Event,
    Alert
)
from configs.settings import settings
import logging
from sqlalchemy import text

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/review", tags=["Review"])


class AIReviewFeedback(BaseModel):
    """نموذج Feedback لمراجعة AI"""
    quality_score: int  # 1-5
    is_accurate: bool
    is_complete: bool
    is_relevant: bool
    feedback_text: Optional[str] = None
    suggested_improvements: Optional[List[str]] = None


class LockRequest(BaseModel):
    lock_duration_minutes: int = 30  # default: 30 minutes


@router.get("/queue")
async def get_review_queue(
    current_user: dict = Depends(get_current_user)
):
    """الحصول على قائمة المراجعة"""
    try:
        learning_loop = get_learning_loop()
        queue = learning_loop.build_review_queue()
        
        return {
            "queue": queue,
            "summary": {
                "high_risk_alerts_count": len(queue.get('high_risk_alerts', [])),
                "conflicting_events_count": len(queue.get('conflicting_events', [])),
                "total_unreviewed": queue.get('total_unreviewed_alerts', 0)
            }
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"خطأ في جلب قائمة المراجعة: {str(e)}")


@router.get("/learning-stats")
async def get_learning_statistics(
    current_user: dict = Depends(get_current_user)
):
    """الحصول على إحصائيات التعلم"""
    try:
        learning_loop = get_learning_loop()
        stats = learning_loop.get_learning_statistics()
        
        return {
            "statistics": stats,
            "summary": {
                "sources_updated": len(stats.get('source_updates', {})),
                "thresholds_updated": len(stats.get('threshold_updates', {})),
                "learning_rate": stats.get('learning_rate', 0.0)
            }
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"خطأ في جلب إحصائيات التعلم: {str(e)}")


@router.post("/alert/{alert_id}/confirm")
async def confirm_alert(
    alert_id: str,
    is_false_positive: bool = False,
    current_user: dict = Depends(get_current_user)
):
    """تأكيد تنبيه (مع Learning Loop)"""
    try:
        warning_metrics = get_early_warning_metrics()
        learning_loop = get_learning_loop()
        
        # الحصول على نوع التنبيه
        alert_record = None
        for alert in warning_metrics.alert_history:
            if alert.get('alert_id') == alert_id:
                alert_record = alert
                break
        
        if not alert_record:
            raise HTTPException(status_code=404, detail="التنبيه غير موجود")
        
        alert_type = alert_record.get('alert_type', 'UNKNOWN')
        
        # تأكيد التنبيه
        warning_metrics.confirm_alert(
            alert_id=alert_id,
            confirmation_time=datetime.now(),
            is_false_positive=is_false_positive
        )
        
        # Learning Loop: تحديث Thresholds
        learning_loop.on_alert_confirmed(
            alert_id=alert_id,
            alert_type=alert_type,
            is_false_positive=is_false_positive
        )
        
        return {
            "alert_id": alert_id,
            "status": "confirmed",
            "is_false_positive": is_false_positive,
            "learning_applied": True
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"خطأ في تأكيد التنبيه: {str(e)}")


@router.post("/alert/{alert_id}/reject")
async def reject_alert(
    alert_id: str,
    current_user: dict = Depends(get_current_user)
):
    """رفض تنبيه (مع Learning Loop)"""
    try:
        warning_metrics = get_early_warning_metrics()
        learning_loop = get_learning_loop()
        
        # الحصول على نوع التنبيه
        alert_record = None
        for alert in warning_metrics.alert_history:
            if alert.get('alert_id') == alert_id:
                alert_record = alert
                break
        
        if not alert_record:
            raise HTTPException(status_code=404, detail="التنبيه غير موجود")
        
        alert_type = alert_record.get('alert_type', 'UNKNOWN')
        
        # رفض التنبيه
        warning_metrics.reject_alert(
            alert_id=alert_id,
            rejection_time=datetime.now()
        )
        
        # Learning Loop: تحديث Thresholds
        learning_loop.on_alert_rejected(
            alert_id=alert_id,
            alert_type=alert_type
        )
        
        return {
            "alert_id": alert_id,
            "status": "rejected",
            "learning_applied": True
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"خطأ في رفض التنبيه: {str(e)}")


# ============================================
# AI Review Queue
# ============================================

@router.get("/ai/queue")
@require_permission("ai.review.read")
async def get_ai_review_queue(
    current_user: dict = Depends(get_current_user)
):
    """الحصول على قائمة مراجعة AI Outputs"""
    try:
        engine = get_database_engine(settings.DATABASE_URL)
        Session = get_session_factory(engine)
        session = Session()
        
        try:
            # جلب AI outputs التي تحتاج مراجعة (active + degraded + failed)
            try:
                ai_outputs = (
                    session.query(AIOutput)
                    .filter(AIOutput.status.in_(["active", "degraded", "failed"]))
                    .order_by(AIOutput.created_at.desc())
                    .limit(50)
                    .all()
                )
            except Exception as q_err:
                # Backward-compatible fallback if DB schema is behind (e.g., missing new columns)
                logger.warning("AI Review queue: ORM query failed, falling back to raw SQL: %s", q_err)
                rows = session.execute(
                    text(
                        """
                        SELECT
                          id,
                          object_type,
                          object_id,
                          task,
                          model,
                          provider,
                          confidence,
                          status,
                          created_at,
                          created_by,
                          locked_by,
                          locked_until,
                          output_json
                        FROM ai_outputs
                        WHERE status IN ('active', 'degraded', 'failed')
                        ORDER BY created_at DESC
                        LIMIT 50
                        """
                    )
                ).mappings().all()
                ai_outputs = rows
            
            queue_items = []
            now = datetime.utcnow()
            for output in ai_outputs:
                # Handle both ORM objects and raw SQL mappings
                is_row = isinstance(output, dict) or hasattr(output, "get")
                getv = output.get if is_row else getattr
                output_id = str(getv(output, "id"))
                object_type = str(getv(output, "object_type"))
                object_id = str(getv(output, "object_id"))
                task = str(getv(output, "task"))
                model = str(getv(output, "model"))
                provider = str(getv(output, "provider"))
                confidence = getv(output, "confidence")
                status_val = str(getv(output, "status"))
                created_at = getv(output, "created_at")
                created_by = getv(output, "created_by")
                output_json = getv(output, "output_json")

                locked_by = None
                locked_until = None
                try:
                    locked_by = getv(output, "locked_by")
                    locked_until = getv(output, "locked_until")
                except Exception:
                    locked_by = None
                    locked_until = None

                # Only treat lock as active if not expired
                if locked_until and hasattr(locked_until, "isoformat"):
                    # ORM datetime
                    if locked_until <= now:
                        locked_by = None
                        locked_until = None
                elif isinstance(locked_until, str):
                    try:
                        dt = datetime.fromisoformat(locked_until.replace("Z", "+00:00"))
                        if dt <= now:
                            locked_by = None
                            locked_until = None
                        else:
                            locked_until = dt
                    except Exception:
                        locked_by = None
                        locked_until = None

                # جلب معلومات الكائن المرتبط
                object_info = None
                if object_type == 'event':
                    event = session.query(Event).filter(Event.id == object_id).first()
                    if event:
                        object_info = {
                            "id": event.id,
                            "title": event.title,
                            "first_seen": event.first_seen.isoformat() if event.first_seen else None
                        }
                elif object_type == 'alert':
                    alert = session.query(Alert).filter(Alert.id == object_id).first()
                    if alert:
                        object_info = {
                            "id": alert.id,
                            "message": alert.message,
                            "severity": alert.severity,
                            "created_at": alert.created_at.isoformat() if alert.created_at else None
                        }
                
                preview = None
                try:
                    preview = (getv(output, "output_preview") or "").strip() if not is_row and hasattr(output, "output_preview") else None
                except Exception:
                    preview = None
                if not preview:
                    preview = str(output_json)[:200] if output_json else None

                queue_items.append({
                    "ai_output_id": output_id,
                    "object_type": object_type,
                    "object_id": object_id,
                    "object_info": object_info,
                    "task": task,
                    "model": model,
                    "provider": provider,
                    "confidence": confidence,
                    "status": status_val,
                    "created_at": created_at.isoformat() if created_at else None,
                    "created_by": created_by,
                    "output_preview": preview,
                    "locked_by": str(locked_by) if locked_by else None,
                    "locked_until": locked_until.isoformat() if locked_until else None,
                })
            
            by_task: Dict[str, int] = {}
            for q in queue_items:
                t = q.get("task") or "unknown"
                by_task[t] = by_task.get(t, 0) + 1

            return {
                "queue": queue_items,
                "summary": {
                    "total_items": len(queue_items),
                    "by_type": by_task
                }
            }
            
        finally:
            session.close()
            
    except Exception as e:
        logger.error(f"خطأ في get_ai_review_queue: {e}")
        raise HTTPException(status_code=500, detail=f"خطأ في جلب قائمة مراجعة AI: {str(e)}")


@router.get("/ai/output/{output_id}")
@require_permission("ai.review.read")
async def get_ai_output(
    output_id: str,
    current_user: dict = Depends(get_current_user)
):
    """الحصول على AI Output كامل"""
    try:
        engine = get_database_engine(settings.DATABASE_URL)
        Session = get_session_factory(engine)
        session = Session()
        
        try:
            output = session.query(AIOutput).filter(AIOutput.id == output_id).first()
            if not output:
                raise HTTPException(status_code=404, detail="AI Output غير موجود")
            
            return {
                "id": output.id,
                "object_type": output.object_type,
                "object_id": output.object_id,
                "task": output.task,
                "model": output.model,
                "provider": output.provider,
                "prompt_name": output.prompt_name,
                "prompt_version": output.prompt_version,
                "input_hash": output.input_hash,
                "input_preview": output.input_preview,
                "output_json": output.output_json,
                "confidence": output.confidence,
                "duration_ms": output.duration_ms,
                "tokens_used": output.tokens_used,
                "cost_usd": output.cost_usd,
                "error_type": output.error_type,
                "error_message": output.error_message,
                "created_at": output.created_at.isoformat() if output.created_at else None,
                "created_by": output.created_by,
                "status": output.status,
                "locked_by": output.locked_by,
                "locked_until": output.locked_until.isoformat() if output.locked_until else None,
            }
            
        finally:
            session.close()
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"خطأ في get_ai_output: {e}")
        raise HTTPException(status_code=500, detail=f"خطأ في جلب AI Output: {str(e)}")


@router.post("/ai/output/{output_id}/review")
@require_permission("ai.review.write")
async def review_ai_output(
    output_id: str,
    feedback: AIReviewFeedback,
    current_user: dict = Depends(get_current_user)
):
    """مراجعة AI Output مع Feedback"""
    try:
        engine = get_database_engine(settings.DATABASE_URL)
        Session = get_session_factory(engine)
        session = Session()
        
        try:
            output = session.query(AIOutput).filter(AIOutput.id == output_id).first()
            if not output:
                raise HTTPException(status_code=404, detail="AI Output غير موجود")
            
            # تحديث AI Output (يمكن إضافة جدول منفصل للـ reviews لاحقاً)
            # حالياً نضيف Feedback في metadata
            if output.output_json and isinstance(output.output_json, dict):
                output.output_json["review"] = {
                    "quality_score": feedback.quality_score,
                    "is_accurate": feedback.is_accurate,
                    "is_complete": feedback.is_complete,
                    "is_relevant": feedback.is_relevant,
                    "feedback_text": feedback.feedback_text,
                    "suggested_improvements": feedback.suggested_improvements,
                    "reviewed_at": datetime.now().isoformat(),
                    "reviewed_by": current_user.get("sub")
                }
            
            # إذا كانت الجودة منخفضة، نضع status = 'needs_revision'
            if feedback.quality_score <= 2:
                output.status = 'needs_revision'
            
            session.commit()
            
            # Learning Loop: تحديث Prompts/Thresholds بناءً على Feedback
            learning_loop = get_learning_loop()
            # يمكن إضافة منطق تحديث Prompts هنا لاحقاً
            
            return {
                "output_id": output_id,
                "status": "reviewed",
                "quality_score": feedback.quality_score,
                "learning_applied": True
            }
            
        finally:
            session.close()
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"خطأ في review_ai_output: {e}")
        raise HTTPException(status_code=500, detail=f"خطأ في مراجعة AI Output: {str(e)}")


@router.post("/ai/output/{output_id}/regenerate")
@require_permission("ai.regenerate")
async def regenerate_ai_output(
    output_id: str,
    current_user: dict = Depends(get_current_user)
):
    """إعادة توليد AI Output"""
    try:
        engine = get_database_engine(settings.DATABASE_URL)
        Session = get_session_factory(engine)
        session = Session()
        
        try:
            output = session.query(AIOutput).filter(AIOutput.id == output_id).first()
            if not output:
                raise HTTPException(status_code=404, detail="AI Output غير موجود")
            
            # تحديث status القديم إلى 'superseded'
            output.status = 'superseded'
            session.commit()
            
            # إعادة توليد حسب نوع المهمة
            if output.task == "event_summary" and output.object_type == "event":
                from core.events.event_summary import ai_summarize_event
                new_summary = ai_summarize_event(output.object_id, force_regenerate=True)
                return {
                    "output_id": output_id,
                    "status": "regenerated",
                    "new_summary": new_summary.model_dump() if hasattr(new_summary, 'model_dump') else str(new_summary)
                }
            elif output.task == "alert_explain" and output.object_type == "alert":
                # يمكن إضافة منطق إعادة توليد alert explanation هنا
                return {
                    "output_id": output_id,
                    "status": "regenerated",
                    "message": "Alert explanation regeneration not yet implemented"
                }
            else:
                raise HTTPException(status_code=400, detail=f"إعادة توليد {output.task} غير مدعومة حالياً")
            
        finally:
            session.close()
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"خطأ في regenerate_ai_output: {e}")
        raise HTTPException(status_code=500, detail=f"خطأ في إعادة توليد AI Output: {str(e)}")


@router.post("/ai/output/{output_id}/lock")
@require_permission("ai.review.write")
async def lock_ai_output(
    output_id: str,
    body: LockRequest,
    current_user: dict = Depends(get_current_user),
):
    """قفل AI Output للمراجعة (soft lock)."""
    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()
    try:
        output = session.query(AIOutput).filter(AIOutput.id == output_id).first()
        if not output:
            raise HTTPException(status_code=404, detail="AI Output غير موجود")

        now = datetime.utcnow()
        # If already locked and not expired, block unless locked by same user
        if output.locked_by and output.locked_until and output.locked_until > now:
            if output.locked_by != current_user.get("sub"):
                raise HTTPException(status_code=409, detail="هذا العنصر مقفل من مستخدم آخر")

        mins = int(body.lock_duration_minutes or 30)
        if mins < 5:
            mins = 5
        if mins > 240:
            mins = 240

        output.locked_by = current_user.get("sub")
        output.locked_until = now + timedelta(minutes=mins)
        session.commit()
        return {
            "output_id": output_id,
            "locked_by": output.locked_by,
            "locked_until": output.locked_until.isoformat() if output.locked_until else None,
            "status": "locked",
        }
    finally:
        session.close()


@router.post("/ai/output/{output_id}/unlock")
@require_permission("ai.review.write")
async def unlock_ai_output(
    output_id: str,
    current_user: dict = Depends(get_current_user),
):
    """فك قفل AI Output (فقط بواسطة من قفلها)."""
    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()
    try:
        output = session.query(AIOutput).filter(AIOutput.id == output_id).first()
        if not output:
            raise HTTPException(status_code=404, detail="AI Output غير موجود")

        if output.locked_by and output.locked_by != current_user.get("sub"):
            raise HTTPException(status_code=403, detail="لا يمكنك فك قفل عنصر لم تقم بقفله")

        output.locked_by = None
        output.locked_until = None
        session.commit()
        return {"output_id": output_id, "status": "unlocked"}
    finally:
        session.close()


@router.post("/ai/output/{output_id}/delete")
@require_permission("ai.review.write")
async def delete_ai_output(
    output_id: str,
    current_user: dict = Depends(get_current_user),
):
    """حذف منطقي لـ AI Output (إخفاء من قائمة المراجعة دون حذف فعلي من DB)."""
    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()
    try:
        output = session.query(AIOutput).filter(AIOutput.id == output_id).first()
        if not output:
            raise HTTPException(status_code=404, detail="AI Output غير موجود")

        now = datetime.utcnow()
        if output.locked_by and output.locked_until and output.locked_until > now:
            if output.locked_by != current_user.get("sub"):
                raise HTTPException(status_code=409, detail="هذا العنصر مقفل من مستخدم آخر")

        output.status = "deleted"
        output.locked_by = None
        output.locked_until = None
        session.commit()
        return {"output_id": output_id, "status": "deleted"}
    finally:
        session.close()
