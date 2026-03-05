"""
Event Summary - منطق بناء ملخص AI للأحداث
Event Summary logic for AI-powered event summaries
"""

import logging
import json
from typing import Dict, List, Optional, Any
from datetime import datetime

from core.ai import get_ai_cfg, summarize_event as ai_summarize_event_func
from core.ai.schemas import EventSummary, AISummaryEvent, EvidenceItem  # Backward compatibility
from core.ai.client import AIClient, AIError, AIErrorType
from core.ai.prompts import build_event_summary_prompt, format_documents_for_prompt, format_entities_for_prompt
from core.storage.database import (
    get_session_factory,
    get_database_engine,
    Event,
    Document,
    Entity,
    EventDocument,
    EventEntity,
    AIOutput
)
from core.ai.guard import get_ai_guard
from configs.settings import settings

logger = logging.getLogger(__name__)

# إصدار الـ prompt لتدقيق وإعادة التجربة (يُخزّن مع كل AIOutput)
EVENT_SUMMARY_PROMPT_VERSION = "1.0.0"


def build_event_context(event_id: str) -> Dict[str, Any]:
    """
    بناء سياق الحدث من الوثائق والكيانات
    
    Returns:
        Dict containing: top_docs, key_entities, stats
    """
    engine = get_database_engine(settings.DATABASE_URL)
    session_factory = get_session_factory(engine)
    with session_factory() as session:
        # جلب الحدث
        event = session.query(Event).filter(Event.id == event_id).first()
        if not event:
            raise ValueError(f"Event not found: {event_id}")
        
        # جلب الوثائق المرتبطة (Dedup-aware: فقط غير المكررة)
        event_docs = (
            session.query(Document)
            .join(EventDocument)
            .filter(
                EventDocument.event_id == event_id,
                Document.is_duplicate == False  # فقط الوثائق غير المكررة
            )
            .order_by(EventDocument.relevance_score.desc())
            .limit(20)  # أول 20 وثيقة
            .all()
        )
        
        # جلب الكيانات الرئيسية
        event_entities = (
            session.query(Entity)
            .join(EventEntity)
            .filter(EventEntity.event_id == event_id)
            .order_by(Entity.confidence.desc())
            .limit(30)  # أول 30 كيان
            .all()
        )
        
        # إحصائيات
        source_count = len(set(doc.source for doc in event_docs))
        
        # الفترة الزمنية
        if event_docs:
            dates = [doc.published_at for doc in event_docs if doc.published_at]
            if dates:
                time_range = f"{min(dates).strftime('%Y-%m-%d')} إلى {max(dates).strftime('%Y-%m-%d')}"
            else:
                time_range = "غير محدد"
        else:
            time_range = "غير محدد"
        
        # المناطق الجغرافية
        locations = []
        for entity in event_entities:
            if entity.label in ['LOCATION', 'GPE', 'LOC']:
                locations.append(entity.text)
        locations = list(set(locations))[:10]  # أول 10 مواقع فريدة
        
        return {
            "event": event,
            "top_docs": event_docs,
            "key_entities": event_entities,
            "stats": {
                "source_count": source_count,
                "time_range": time_range,
                "locations": locations,
                "doc_count": len(event_docs),
                "entity_count": len(event_entities)
            }
        }


def ai_summarize_event(event_id: str, force_regenerate: bool = False) -> EventSummary:
    """
    توليد ملخص AI لحدث
    
    Args:
        event_id: معرف الحدث
        force_regenerate: إجبار إعادة التوليد حتى لو كان موجوداً
    
    Returns:
        EventSummary: ملخص منظم
    """
    engine = get_database_engine(settings.DATABASE_URL)
    session_factory = get_session_factory(engine)
    
    with session_factory() as session:
        # التحقق من وجود ملخص سابق
        event = session.query(Event).filter(Event.id == event_id).first()
        if not event:
            raise ValueError(f"Event not found: {event_id}")
        
        # إذا كان هناك ملخص موجود ولا نريد إعادة التوليد
        if not force_regenerate and event.ai_summary:
            try:
                # محاولة تحليل الملخص الموجود
                summary_data = json.loads(event.ai_summary) if isinstance(event.ai_summary, str) else event.ai_summary
                return EventSummary(**summary_data)
            except Exception as e:
                logger.warning(f"Failed to parse existing summary, regenerating: {e}")
        
        # بناء السياق
        context = build_event_context(event_id)
        
        # محاولة استدعاء AI
        try:
            cfg = get_ai_cfg(settings)
            client = AIClient(cfg)
            prompt_data = build_event_summary_prompt(context)
            
            # حساب input hash
            ai_guard = get_ai_guard()
            input_data = json.dumps(prompt_data, ensure_ascii=False, sort_keys=True)
            input_hash = ai_guard.calculate_input_hash(input_data)
            
            summary = client.generate_json(
                system=prompt_data["system"],
                user=prompt_data["user"],
                out_model=AISummaryEvent,
                allow_fallback=True
            )
            
            # حفظ في قاعدة البيانات (Event)
            event.ai_summary = json.dumps(summary.model_dump(), ensure_ascii=False)
            event.ai_analyzed_at = datetime.now()
            
            # استخراج الاستخدام من استجابة المزود (Ollama: eval_count، OpenAI: usage.total_tokens)
            usage = getattr(client, "_last_usage", None) or {}
            tokens_used = usage.get("tokens_used") if isinstance(usage, dict) else None
            cost_usd = usage.get("cost_usd") if isinstance(usage, dict) else None
            
            # حفظ في AIOutput (confidence: 0-100 int)
            import time
            start_time = time.time()
            
            ai_output = AIOutput(
                object_type="event",
                object_id=event_id,
                task="event_summary",
                model=cfg.model,
                provider=cfg.provider,
                prompt_name="event_summary",
                prompt_version=EVENT_SUMMARY_PROMPT_VERSION,
                input_hash=input_hash,
                input_preview=prompt_data["user"][:4000] if len(prompt_data["user"]) > 4000 else prompt_data["user"],
                output_json=summary.model_dump(),
                confidence=summary.confidence,  # 0-100 int (موحد)
                quality_score=summary.confidence / 100.0,  # 0.0-1.0 للاستخدام الداخلي
                duration_ms=int((time.time() - start_time) * 1000),
                tokens_used=tokens_used,
                cost_usd=cost_usd,
                created_by="system",
                created_by_role="system",
                requested_by=None,
                status="active"
            )
            session.add(ai_output)
            session.commit()
            
            logger.info(f"✅ Event summary generated | Event={event_id} | Confidence={summary.confidence}")
            return EventSummary(**summary.model_dump())
            
        except AIError as ai_err:
            # Fallback Mode: استخدام summary قواعدي
            logger.warning(f"⚠️  AI failed ({ai_err.error_type}), using fallback summary | Event={event_id}")
            return _generate_fallback_summary(event_id, context, session)
        
        except Exception as e:
            logger.error(f"❌ Failed to generate event summary | Event={event_id} | Error={e}", exc_info=True)
            # Fallback Mode
            return _generate_fallback_summary(event_id, context, session)


def _generate_fallback_summary(
    event_id: str,
    context: Dict[str, Any],
    session
) -> EventSummary:
    """
    توليد ملخص قواعدي (Fallback) عند فشل AI
    
    Args:
        event_id: معرف الحدث
        context: سياق الحدث
        session: DB session
    
    Returns:
        EventSummary: ملخص قواعدي
    """
    event = context["event"]
    top_docs = context["top_docs"]
    key_entities = context["key_entities"]
    stats = context["stats"]
    
    # استخراج top sentences من الوثائق (Dedup-aware: فقط غير المكررة)
    top_sentences = []
    for doc in top_docs[:5]:  # أول 5 وثائق
        # التأكد من أن الوثيقة غير مكررة
        if doc.is_duplicate:
            continue
        if doc.content:
            sentences = doc.content.split('.')
            if sentences:
                top_sentences.append(sentences[0].strip()[:200])  # أول جملة (محدودة)
    
    # بناء ملخص قواعدي
    what_happened = f"{event.title or 'حدث'}. " + ". ".join(top_sentences[:3])
    
    # استخراج المواقع
    locations = []
    for entity in key_entities:
        if entity.label in ['LOCATION', 'GPE', 'LOC']:
            locations.append(entity.text)
    where = ", ".join(set(locations)[:3]) or stats.get("time_range", "غير محدد")
    
    # استخراج الكيانات الرئيسية
    who = [entity.text for entity in key_entities[:5] if entity.label in ['PERSON', 'ORGANIZATION']]
    
    # why_it_matters بناءً على الإحصائيات
    doc_count = len(top_docs)
    source_count = stats.get("source_count", 0)
    why_it_matters = f"تم رصد الحدث في {doc_count} وثيقة من {source_count} مصدر مختلف. "
    if doc_count >= 5:
        why_it_matters += "يشير تعدد المصادر إلى أهمية الحدث."
    elif doc_count >= 2:
        why_it_matters += "يستدعي المتابعة."
    else:
        why_it_matters += "يحتاج إلى مزيد من المعلومات."
    
    # Evidence
    evidence = [
        EvidenceItem(
            doc_id=doc.id,
            source=doc.source,
            published_at=doc.published_at.isoformat() if doc.published_at else None,
            url=doc.source_url
        )
        for doc in top_docs[:5]
    ]
    
    # Confidence بناءً على عدد المصادر والوثائق (0-100 int)
    confidence = min(100, int(
        (source_count * 10) + (doc_count * 5) + 30
    ))
    
    # Caveats (مع إضافة سبب Fallback)
    caveats = [
        "AI unavailable: using fallback summary",  # موسم بوضوح
        "Generated from top sentences and statistics"
    ]
    if doc_count < 3:
        caveats.append("عدد محدود من الوثائق")
    if source_count < 2:
        caveats.append("مصدر واحد فقط")
    if not locations:
        caveats.append("الموقع غير محدد")
    
    fallback_summary = AISummaryEvent(
        what_happened=what_happened[:500],  # محدود
        where=where,
        who=who,
        why_it_matters=why_it_matters,
        confidence=confidence,
        evidence=evidence,
        caveats=caveats
    )
    
    # حفظ في قاعدة البيانات
    try:
        event_obj = session.query(Event).filter(Event.id == event_id).first()
        if event_obj:
            event_obj.ai_summary = json.dumps(fallback_summary.model_dump(), ensure_ascii=False)
            event_obj.ai_analyzed_at = datetime.now()
            
            # حفظ في AIOutput مع status = 'degraded' و fallback flag
            import time
            start_time = time.time()
            
            ai_output = AIOutput(
                object_type="event",
                object_id=event_id,
                task="event_summary",
                model="fallback",
                provider="fallback",
                prompt_name="event_summary_fallback",
                prompt_version=EVENT_SUMMARY_PROMPT_VERSION,
                input_hash=None,
                input_preview=None,
                output_json=fallback_summary.model_dump(),
                confidence=fallback_summary.confidence,  # 0-100 int
                quality_score=fallback_summary.confidence / 100.0,  # 0.0-1.0
                error_type=None,
                error_message="AI unavailable: using fallback summary",
                duration_ms=int((time.time() - start_time) * 1000),
                tokens_used=0,
                cost_usd=0.0,
                created_by="system",
                created_by_role="system",
                requested_by=None,
                status="degraded"  # موسم بوضوح
            )
            session.add(ai_output)
            session.commit()
    except Exception as e:
        logger.warning(f"Failed to save fallback summary: {e}")
        session.rollback()
    
    logger.info(f"✅ Fallback summary generated | Event={event_id} | Confidence={confidence}")
    return EventSummary(**fallback_summary.model_dump())
