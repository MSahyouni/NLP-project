"""
AI Routes
مسارات API للذكاء الاصطناعي
"""

from fastapi import APIRouter, HTTPException, Request, Depends, Response
import time 
import logging
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
from api.auth.deps import get_current_user
from api.main import app
from configs.settings import settings
from core.ai.services import (
    AISummarizer,  # باقي للاختبارات
    get_ai_service  # Service موحدة جديدة
)
from core.ai.ollama_client import get_ollama_client
from configs.settings import settings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/ai", tags=["AI"])

limiter = app.state.limiter


# =========================
# Request/Response Models
# =========================

class SummarizeRequest(BaseModel):
    """طلب تلخيص"""
    text: str
    max_length: int = 150
    language: str = "ar"
    summary_type: str = "medium"  # short, medium, long


class AnalyzeRequest(BaseModel):
    """طلب تحليل"""
    text: str
    title: Optional[str] = None
    language: str = "ar"


class ExtractEntitiesRequest(BaseModel):
    """طلب استخراج كيانات"""
    text: str
    entity_types: Optional[List[str]] = None
    language: str = "ar"


class SentimentRequest(BaseModel):
    """طلب تحليل مشاعر"""
    text: str
    language: str = "ar"


class GenerateReportRequest(BaseModel):
    """طلب توليد تقرير"""
    documents: List[Dict[str, Any]]
    report_type: str = "summary"  # summary, analysis, trends
    language: str = "ar"


# =========================
# Health Check
# =========================

@router.get("/health")
async def check_ai_health(current_user: dict = Depends(get_current_user)):
    """
    فحص حالة خدمات AI (موحد) مع تفاصيل الاستخدام، حالة التضمينات، و Ollama Cloud.
    """
    try:
        ai_service = get_ai_service()
        health = ai_service.check_health()
        usage = ai_service.get_usage_stats()

        # استهلاك AI حسب الميزة (للمراقبة والتكلفة)
        usage_by_task = {}
        try:
            from core.ai.guard import get_ai_guard
            usage_by_task = get_ai_guard().get_usage_by_task(hours=24)
        except Exception:
            pass

        # إصدارات الـ prompts (للمراجعة عند التدهور)
        prompt_versions = {}
        try:
            from core.ai.prompt_versions import get_all_versions
            prompt_versions = get_all_versions()
        except Exception:
            pass

        # حالة التضمينات (إن وُجدت)
        embeddings_status = {"available": False, "model": None}
        try:
            from core.ai.embeddings import get_embedding_service
            svc = get_embedding_service()
            embeddings_status["available"] = svc.is_available()
            embeddings_status["model"] = getattr(svc, "_embedding_model", None)
        except Exception:
            pass

        # نوع الاتصال: Cloud أم محلي
        base_url = (getattr(settings, "AI_BASE_URL", "") or "").strip().lower()
        provider = getattr(settings, "AI_PROVIDER", "ollama")
        connection_type = "cloud" if ("ollama.com" in base_url or "api.openai.com" in base_url) else "local"
        provider_display = f"{provider} ({connection_type})"

        return {
            **health,
            "usage": usage,
            "usage_by_task": usage_by_task,
            "prompt_versions": prompt_versions,
            "limits": {
                "hourly": settings.AI_MAX_REQUESTS_PER_HOUR,
                "daily": settings.AI_MAX_REQUESTS_PER_DAY,
                "auto_disable": settings.AI_AUTO_DISABLE
            },
            "embeddings": embeddings_status,
            "provider": provider_display,
            "base_url_type": connection_type,
        }
    except Exception as e:
        from core.logging_config import get_logger
        logger = get_logger(__name__)
        logger.error(f"AI health check failed: {e}", exc_info=True)
        return {
            "status": "error",
            "error": str(e)
        }


@router.get("/status")
async def get_ai_status(current_user: dict = Depends(get_current_user)):
    """
    حالة AI مبسطة للـ UI (AI Status Bar)
    """
    try:
        from core.ai.guard import get_ai_guard
        from datetime import datetime, timedelta
        
        guard = get_ai_guard()
        now = datetime.now()
        today_start = now.replace(hour=guard.reset_hour, minute=0, second=0, microsecond=0)
        if now.hour < guard.reset_hour:
            today_start -= timedelta(days=1)
        
        # فحص Budget
        allowed, error = guard.check_budget(user_id=current_user.get("sub"), task="status_check")
        
        # حساب Remaining Budget
        from core.storage.database import get_database_engine, get_session_factory, AIUsage
        from sqlalchemy import func
        from configs.settings import settings
        
        engine = get_database_engine(settings.DATABASE_URL)
        Session = get_session_factory(engine)
        session = Session()
        
        try:
            daily_count = session.query(func.count(AIUsage.id)).filter(
                AIUsage.requested_at >= today_start,
                AIUsage.success == True
            ).scalar() or 0
            
            remaining = max(0, guard.global_max_daily - daily_count)
        finally:
            session.close()
        
        # تحديد Status
        if not allowed:
            status = "disabled"
        elif daily_count >= guard.global_max_daily * 0.9:  # 90% من الحد
            status = "degraded"
        else:
            status = "ok"
        
        return {
            "status": status,
            "remaining_budget": remaining,
            "daily_used": daily_count,
            "daily_limit": guard.global_max_daily
        }
    except Exception as e:
        logger.error(f"AI status check failed: {e}", exc_info=True)
        return {
            "status": "unknown",
            "remaining_budget": None
        }

@router.get("/usage")
async def get_ai_usage(current_user: dict = Depends(get_current_user)):
    """الحصول على إحصائيات استخدام AI"""
    try:
        ai_service = get_ai_service()
        usage_stats = ai_service.get_usage_stats()
        
        return {
            "current_usage": usage_stats,
            "limits": {
                "hourly_limit": settings.AI_MAX_REQUESTS_PER_HOUR,
                "daily_limit": settings.AI_MAX_REQUESTS_PER_DAY,
                "auto_disable": settings.AI_AUTO_DISABLE
            },
            "status": "success"
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"خطأ في جلب إحصائيات الاستخدام: {str(e)}")


@router.get("/models")
async def list_models(current_user: dict = Depends(get_current_user)):
    """
    قائمة النماذج المتاحة
    """
    try:
        client = get_ollama_client()
        models = client.list_models()
        return {
            "models": models,
            "current_model": client.model
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"خطأ في جلب النماذج: {str(e)}")




# =========================
# Summarization
# =========================

@router.post("/summarize")
@limiter.limit("15/minute")  # محسّن من 10
async def summarize_text(
    request: Request,
    response: Response,
    body: SummarizeRequest,
    current_user: dict = Depends(get_current_user)  # JWT Protection
):
    """
    تلخيص نص باستخدام AI (أسلوب استخباراتي مختصر) - موحد
    """
    try:
        # التحقق من summary_type
        if body.summary_type not in ["short", "medium", "long"]:
            raise HTTPException(
                status_code=400,
                detail="summary_type يجب أن يكون: short, medium, أو long"
            )
        
        # التحقق من أن النص غير فارغ
        if not body.text or not body.text.strip():
            raise HTTPException(
                status_code=400,
                detail="النص فارغ"
            )
        
        logger.info(f"AI summarize request | User: {current_user.get('sub', 'unknown')} | Text length: {len(body.text)} | Type: {body.summary_type}")
        
        # استخدام Service موحدة مع الحفظ
        try:
            ai_service = get_ai_service()
        except Exception as e:
            logger.error(f"Failed to get AI service: {str(e)}", exc_info=True)
            raise HTTPException(
                status_code=503,
                detail="خدمة الذكاء الاصطناعي غير متاحة حالياً. يرجى المحاولة لاحقاً."
            )
        
        try:
            result = ai_service.summarize(
                text=body.text,
                source_type="direct",  # نوع المصدر
                source_id=f"api-{current_user.get('sub', 'unknown')}-{int(time.time())}",  # معرف فريد
                max_length=body.max_length,
                language=body.language,
                summary_type=body.summary_type
            )
            
            logger.info(f"AI summarize success | Summary length: {result.get('summary_length', 0)} | Confidence: {result.get('confidence', 0)}")
            return result
        except RuntimeError as e:
            error_msg = str(e)
            logger.error(f"AI RuntimeError in summarize: {error_msg}", exc_info=True)
            # إذا كان fallback، نعيد النتيجة مع fallback=True
            if "fallback" in error_msg.lower() or "empty" in error_msg.lower():
                # محاولة استخدام fallback من AISummarizer
                try:
                    from core.ai.services import AISummarizer
                    summarizer = AISummarizer()
                    fallback_result = summarizer.summarize(
                        text=body.text,
                        max_length=body.max_length,
                        language=body.language,
                        summary_type=body.summary_type
                    )
                    if fallback_result.get("fallback"):
                        return fallback_result
                except:
                    pass
            raise HTTPException(status_code=503, detail=error_msg)
        
    except HTTPException:
        raise
    except RuntimeError as e:
        error_msg = str(e)
        logger.error(f"AI RuntimeError: {error_msg}", exc_info=True)
        raise HTTPException(status_code=503, detail=error_msg)
    except Exception as e:
        error_msg = f"خطأ في التلخيص: {str(e)}"
        logger.error(f"AI Exception: {error_msg}", exc_info=True)
        raise HTTPException(status_code=500, detail=error_msg)


# =========================
# Analysis
# =========================

@router.post("/analyze")
@limiter.limit("8/minute")
async def analyze_text(request: Request, response: Response, body: AnalyzeRequest,
    current_user: dict = Depends(get_current_user) ):
    """
    تحليل نص شامل باستخدام AI - موحد
    """
    try:
        # استخدام Service موحدة
        ai_service = get_ai_service()
        
        result = ai_service.analyze(
            text=body.text,
            title=body.title,
            language=body.language
        )
        
        return result
        
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"خطأ في التحليل: {str(e)}")


# =========================
# Entity Extraction
# =========================

@router.post("/extract-entities")
@limiter.limit("5/minute")
async def extract_entities(request: Request, response: Response, body: ExtractEntitiesRequest,
    current_user: dict = Depends(get_current_user) ):
    """
    استخراج كيانات من النص باستخدام AI - موحد
    """
    try:
        # استخدام Service موحدة
        ai_service = get_ai_service()
        
        entities = ai_service.extract_entities(
            text=body.text,
            entity_types=body.entity_types,
            language=body.language
        )
        
        return {
            "entities": entities,
            "count": len(entities)
        }
        
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"خطأ في استخراج الكيانات: {str(e)}")


# =========================
# Sentiment Analysis
# =========================

@router.post("/sentiment")
@limiter.limit("5/minute")
async def analyze_sentiment(request: Request, response: Response, body: SentimentRequest,
    current_user: dict = Depends(get_current_user) ):
    """
    تحليل مشاعر النص باستخدام AI - موحد
    """
    try:
        # استخدام Service موحدة
        ai_service = get_ai_service()
        
        result = ai_service.analyze_sentiment(
            text=body.text,
            language=body.language
        )
        
        return result
        
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"خطأ في تحليل المشاعر: {str(e)}")


# =========================
# Report Generation
# =========================

@router.post("/generate-report")
@limiter.limit("3/minute")
async def generate_report(request: Request, response: Response, body: GenerateReportRequest,
    current_user: dict = Depends(get_current_user) ):
    """
    توليد تقرير ذكي من مجموعة مستندات - موحد
    """
    try:
        # استخدام Service موحدة
        ai_service = get_ai_service()
        
        result = ai_service.generate_report(
            documents=body.documents,
            report_type=body.report_type,
            language=body.language
        )
        
        return result
        
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"خطأ في توليد التقرير: {str(e)}")


# =========================
# Combined Analysis
# =========================

@router.post("/full-analysis")
@limiter.limit("2/minute")
async def full_analysis(request: Request, response: Response, body: AnalyzeRequest,
    current_user: dict = Depends(get_current_user) ):
    """
    تحليل شامل للنص (تلخيص + تحليل + كيانات + مشاعر) - موحد
    """
    try:
        # استخدام Service موحدة
        ai_service = get_ai_service()
        
        result = ai_service.full_analysis(
            text=body.text,
            title=body.title,
            language=body.language
        )
        
        return result
        
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"خطأ في التحليل الشامل: {str(e)}")


# =========================
# Runtime feature flags (تعطيل ميزة AI من الواجهة دون إعادة تشغيل)
# =========================

@router.get("/features")
async def list_ai_features(current_user: dict = Depends(get_current_user)):
    """قائمة ميزات AI وحالتها (من إعدادات أو من override)."""
    try:
        from core.ai.feature_flags import list_ai_feature_flags
        return {"features": list_ai_feature_flags()}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


class FeatureUpdate(BaseModel):
    feature: str
    enabled: bool


@router.post("/features")
async def set_ai_feature(
    body: FeatureUpdate,
    current_user: dict = Depends(get_current_user),
):
    """تفعيل أو تعطيل ميزة AI دون إعادة تشغيل."""
    try:
        from core.ai.feature_flags import set_ai_feature_enabled, list_ai_feature_flags
        if body.feature not in list_ai_feature_flags():
            raise HTTPException(status_code=400, detail=f"ميزة غير معروفة: {body.feature}")
        set_ai_feature_enabled(body.feature, body.enabled)
        return {"feature": body.feature, "enabled": body.enabled}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/features/{feature_key}")
async def clear_ai_feature_override(
    feature_key: str,
    current_user: dict = Depends(get_current_user),
):
    """إلغاء التعطيل الديناميكي ليعود للاعتماد على الإعدادات."""
    try:
        from core.ai.feature_flags import clear_ai_feature_override as clear_override
        clear_override(feature_key)
        return {"feature": feature_key, "cleared": True}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# =========================
# تصنيف المستند (نغمة، نوع محتوى)
# =========================

class ClassifyDocumentRequest(BaseModel):
    document_id: str
    classify: List[str] = ["sentiment", "content_type"]  # sentiment, content_type
    save: bool = False  # حفظ النتائج في meta_data


@router.post("/classify-document")
@limiter.limit("20/minute")
async def classify_document(
    request: Request,
    body: ClassifyDocumentRequest,
    current_user: dict = Depends(get_current_user),
):
    """تصنيف نغمة ونوع محتوى المستند (مع خيار الحفظ في meta_data)."""
    try:
        from core.storage.database import get_database_engine, get_session_factory, Document
        from core.ai.classifiers import classify_sentiment_ai, classify_content_type_ai

        engine = get_database_engine(settings.DATABASE_URL)
        Session = get_session_factory(engine)
        session = Session()
        try:
            doc = session.query(Document).filter(Document.id == body.document_id).first()
            if not doc:
                raise HTTPException(status_code=404, detail="المستند غير موجود")
            text = (doc.title or "") + "\n" + (doc.content or "")[:3000]
            result = {}
            meta = dict(doc.meta_data) if isinstance(doc.meta_data, dict) else {}

            if "sentiment" in body.classify:
                sentiment = classify_sentiment_ai(text)
                result["sentiment"] = sentiment
                if body.save and sentiment:
                    meta["ai_sentiment"] = sentiment

            if "content_type" in body.classify:
                content_type = classify_content_type_ai(text)
                result["content_type"] = content_type
                if body.save and content_type:
                    meta["ai_content_type"] = content_type

            if body.save and meta != (doc.meta_data or {}):
                doc.meta_data = meta
                session.commit()
            return result
        finally:
            session.close()
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# =========================
# أولوية التنبيه (عاجل/عادي/منخفض)
# =========================

class AlertUrgencyRequest(BaseModel):
    alert_id: Optional[str] = None
    message: Optional[str] = None
    explanation: Optional[str] = ""
    severity: Optional[str] = ""


@router.post("/alert-urgency")
@limiter.limit("30/minute")
async def classify_alert_urgency(
    request: Request,
    body: AlertUrgencyRequest,
    current_user: dict = Depends(get_current_user),
):
    """تصنيف أولوية التنبيه: عاجل / عادي / منخفض."""
    try:
        from core.ai.classifiers import classify_alert_urgency_ai
        from core.storage.database import get_database_engine, get_session_factory
        from core.storage.database import Alert as AlertModel

        if body.alert_id:
            engine = get_database_engine(settings.DATABASE_URL)
            Session = get_session_factory(engine)
            session = Session()
            try:
                alert = session.query(AlertModel).filter(AlertModel.id == body.alert_id).first()
                if not alert:
                    raise HTTPException(status_code=404, detail="التنبيه غير موجود")
                message = alert.message or ""
                explanation = (alert.explanation or "") if hasattr(alert, "explanation") else ""
                severity = (alert.severity or "") if hasattr(alert, "severity") else ""
            finally:
                session.close()
        else:
            message = body.message or ""
            explanation = body.explanation or ""
            severity = body.severity or ""

        urgency = classify_alert_urgency_ai(message=message, explanation=explanation, severity=severity)
        return {"urgency": urgency or "normal"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# =========================
# تلخيص متعدد المستندات
# =========================

class SummarizeDocumentsRequest(BaseModel):
    document_ids: Optional[List[str]] = None
    event_id: Optional[str] = None


@router.post("/summarize-documents")
@limiter.limit("10/minute")
async def summarize_documents(
    request: Request,
    body: SummarizeDocumentsRequest,
    current_user: dict = Depends(get_current_user),
):
    """ملخص موحّد لعدة مستندات أو لمستندات حدث واحد."""
    try:
        from core.storage.database import get_database_engine, get_session_factory, Document, EventDocument
        from core.ai.multi_summary import summarize_documents_unified

        engine = get_database_engine(settings.DATABASE_URL)
        Session = get_session_factory(engine)
        session = Session()
        try:
            if body.event_id:
                docs = (
                    session.query(Document)
                    .join(EventDocument)
                    .filter(EventDocument.event_id == body.event_id)
                    .limit(30)
                    .all()
                )
            elif body.document_ids:
                docs = session.query(Document).filter(Document.id.in_(body.document_ids[:30])).all()
            else:
                raise HTTPException(status_code=400, detail="أرسل document_ids أو event_id")
            if not docs:
                return {"summary": "", "confidence": 0}
            out = summarize_documents_unified(docs)
            if not out:
                return {"summary": "", "confidence": 0}
            return out
        finally:
            session.close()
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
