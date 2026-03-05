"""
Events Routes
مسارات API للأحداث والتنبيهات
"""

from fastapi import APIRouter, HTTPException, Depends, Query
from typing import List, Optional, Dict, Any
from datetime import datetime, timedelta
import time
from sqlalchemy import func
from sqlalchemy.orm import Session
from core.storage.database import (
    get_database_engine,
    get_session_factory,
    Document,
    Event,
    EventDocument,
    Source,
)
from core.events import EventClustering
from core.events.event_engine import get_event_engine, EventStatus
from core.events.early_warning import get_early_warning_system, AlertLevel
import logging

logger = logging.getLogger(__name__)
from core.logging_config import get_logger
app_logger = get_logger(__name__)
from core.ai.strategic_analyst import get_strategic_analyst
from configs.settings import settings
from core.ai.services import get_ai_service
from pydantic import BaseModel
from api.auth.deps import get_current_user
from core.auth.audit import get_audit_logger
from core.storage.models import Event as EventModel, Document as DocModel
from core.entities.entity_extraction_service import extract_mentions
from core.events.linking import (
    create_event_from_document,
    link_document_to_event,
    unlink_document_from_event,
    get_event_documents,
    recompute_evidence_for_event,
    suggest_event_title_for_document,
)


class EventAnalysisRequest(BaseModel):
    include_documents: bool = False  # هل يشمل تحليل المستندات؟
    language: str = "ar"
    force_refresh: bool = False  # إجبار إعادة التحليل


class EventResponse(BaseModel):
    """Schema موحد للأحداث"""
    id: Optional[str] = None
    title: str
    description: str
    category: str
    entities: List[str]
    documents: List[str]
    first_seen: datetime
    last_updated: datetime
    trend_score: float
    event_score: Optional[float] = None
    ai_analysis: Optional[Dict[str, Any]] = None
    explanation: Optional[Dict[str, Any]] = None
    metadata: Dict[str, Any] = {}
    
    # حقول Event Engine
    status: Optional[str] = None
    confidence_score: Optional[float] = None
    source_count: Optional[int] = None
    geographic_locations: Optional[List[Dict]] = None
    
    # حقول Strategic Analysis
    strategic_analysis: Optional[Dict] = None
    scenario_projection: Optional[Dict] = None


class EventsListResponse(BaseModel):
    """Schema لقائمة الأحداث مع pagination"""
    events: List[EventResponse]
    total: int
    page: int
    per_page: int
    has_next: bool
    has_prev: bool


class EventFromDocumentRequest(BaseModel):
    document_id: str
    title: Optional[str] = None
    event_type: Optional[str] = None
    link_type: str = "primary"
    auto_extract: bool = True


class LinkDocumentRequest(BaseModel):
    document_id: str
    link_type: str = "supporting"
    relevance: Optional[float] = None


# =====================================================
# P0-3: Event Intelligence Schema (facts vs assessment)
# =====================================================

class EventSourceDetail(BaseModel):
    """مصدر واحد مرتبط بالحدث: معرف المستند + اسم المصدر ودرجة الموثوقية من جدول المصادر."""

    document_id: str
    source_name: Optional[str] = None
    source_trust_score: Optional[float] = None  # 0.0–1.0


class EventIntelResponse(BaseModel):
    """Event Intelligence (P0-3): facts + assessment fields (additive)."""

    event_id: str
    what_happened: Optional[str] = None
    where: Optional[str] = None
    when: Optional[str] = None  # ISO timestamp
    actors: List[str] = []  # canonical entity ids
    assessment_text: Optional[str] = None
    confidence: Optional[int] = None  # 0-100
    sources: List[str] = []  # document ids (derived from evidence links)
    source_details: List[EventSourceDetail] = []  # اسم المصدر ودرجة الموثوقية لكل مستند دليل
    competing_hypotheses: List[Dict[str, Any]] = []
    staleness_hours: Optional[float] = None
    decayed_confidence: Optional[int] = None  # 0-100 (derived)


class EventIntelUpdateRequest(BaseModel):
    """Update Event Intelligence fields (P0-3)."""

    what_happened: Optional[str] = None
    where: Optional[str] = None
    when: Optional[datetime] = None
    actors: Optional[List[str]] = None
    assessment_text: Optional[str] = None
    confidence: Optional[int] = None  # 0-100
    competing_hypotheses: Optional[List[Dict[str, Any]]] = None


# =====================================================
# P1: Separate AI output vs Analyst judgment
# =====================================================

class EventJudgmentResponse(BaseModel):
    event_id: str
    ai_assessment_text: Optional[str] = None
    ai_confidence: Optional[int] = None  # 0-100
    analyst_judgment_text: Optional[str] = None
    analyst_confidence_override: Optional[int] = None  # 0-100
    analyst_overridden_at: Optional[str] = None
    analyst_overridden_by: Optional[str] = None


class EventJudgmentUpdateRequest(BaseModel):
    analyst_judgment_text: Optional[str] = None
    analyst_confidence_override: Optional[int] = None  # 0-100
    reason: Optional[str] = None


router = APIRouter(prefix="/events", tags=["Events"])
router_v1 = APIRouter(prefix="/api/v1/events", tags=["Events v1"])


@router_v1.get("/suggest-title")
async def suggest_event_title(
    document_id: str = Query(..., description="معرف المستند"),
    current_user: dict = Depends(get_current_user),
):
    """اقتراح عنوان ووصف لحدث من محتوى المستند (عبر AI). للاستخدام في نموذج إنشاء حدث."""
    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()
    try:
        document = session.query(Document).filter(Document.id == document_id).first()
        if not document:
            raise HTTPException(status_code=404, detail="المستند غير موجود")
        suggestion = suggest_event_title_for_document(document)
        if not suggestion:
            return {"title": document.title or "حدث جديد", "description": (document.content or "")[:500]}
        return suggestion
    finally:
        session.close()


@router_v1.post("/from-document")
async def create_event_from_document_v1(
    body: EventFromDocumentRequest,
    current_user: dict = Depends(get_current_user)
):
    """إنشاء حدث جديد من مستند وربطه مباشرة."""
    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()

    try:
        document = session.query(Document).filter(Document.id == body.document_id).first()
        if not document:
            raise HTTPException(status_code=404, detail="المستند غير موجود")

        user_id = None
        try:
            from core.storage.user_model import User
            user = session.query(User).filter(User.username == current_user.get("sub")).first()
            user_id = user.id if user else current_user.get("sub")
        except Exception:
            user_id = current_user.get("sub")

        event = create_event_from_document(
            session=session,
            document=document,
            title=body.title,
            event_type=body.event_type,
            link_type=body.link_type,
            created_by=user_id,
            auto_extract=body.auto_extract,
        )
        session.commit()

        if body.auto_extract:
            try:
                from core.events.event_summary import ai_summarize_event
                ai_summarize_event(event.id, force_regenerate=True)
            except Exception as exc:
                logger.warning("Failed to auto-summarize event %s: %s", event.id, exc)

        try:
            from core.auth.audit import get_audit_logger
            audit_logger = get_audit_logger()
            audit_logger.log(
                user_id=user_id or "unknown",
                username=current_user.get("sub", "unknown"),
                action="event.create.from_document",
                resource_type="event",
                resource_id=event.id,
                details={"document_id": document.id}
            )
        except Exception as exc:
            logger.warning("Failed to log audit event: %s", exc)

        return {
            "event_id": event.id,
            "event": {
                "id": event.id,
                "title": event.title,
                "description": event.description,
                "primary_document_id": event.primary_document_id,
                "created_at": event.first_seen.isoformat() if event.first_seen else None,
            }
        }
    except HTTPException:
        session.rollback()
        raise
    except Exception as exc:
        session.rollback()
        logger.error("Failed to create event from document: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail="فشل إنشاء الحدث من المستند")
    finally:
        session.close()


@router_v1.post("/{event_id}/documents")
async def link_document_to_event_v1(
    event_id: str,
    body: LinkDocumentRequest,
    current_user: dict = Depends(get_current_user)
):
    """ربط مستند بحدث موجود."""
    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()

    try:
        event = session.query(Event).filter(Event.id == event_id).first()
        if not event:
            raise HTTPException(status_code=404, detail="الحدث غير موجود")

        document = session.query(Document).filter(Document.id == body.document_id).first()
        if not document:
            raise HTTPException(status_code=404, detail="المستند غير موجود")

        user_id = None
        try:
            from core.storage.user_model import User
            user = session.query(User).filter(User.username == current_user.get("sub")).first()
            user_id = user.id if user else current_user.get("sub")
        except Exception:
            user_id = current_user.get("sub")

        link = link_document_to_event(
            session=session,
            event=event,
            document=document,
            link_type=body.link_type,
            relevance=body.relevance,
            created_by=user_id,
        )
        session.commit()

        try:
            from core.auth.audit import get_audit_logger
            audit_logger = get_audit_logger()
            audit_logger.log(
                user_id=user_id or "unknown",
                username=current_user.get("sub", "unknown"),
                action="event.link.document",
                resource_type="event",
                resource_id=event.id,
                details={"document_id": document.id, "link_type": link.link_type}
            )
        except Exception as exc:
            logger.warning("Failed to log audit event: %s", exc)

        return {
            "event_id": event.id,
            "document_id": document.id,
            "link_type": link.link_type,
            "relevance_score": link.relevance_score
        }
    except HTTPException:
        session.rollback()
        raise
    except Exception as exc:
        session.rollback()
        logger.error("Failed to link document: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail="فشل ربط المستند بالحدث")
    finally:
        session.close()


@router_v1.delete("/{event_id}/documents/{document_id}")
async def unlink_document_from_event_v1(
    event_id: str,
    document_id: str,
    current_user: dict = Depends(get_current_user)
):
    """فك الربط بين مستند وحدث."""
    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()

    try:
        event = session.query(Event).filter(Event.id == event_id).first()
        if not event:
            raise HTTPException(status_code=404, detail="الحدث غير موجود")

        removed = unlink_document_from_event(session, event, document_id)
        if not removed:
            raise HTTPException(status_code=404, detail="الربط غير موجود")
        session.commit()

        try:
            from core.auth.audit import get_audit_logger
            audit_logger = get_audit_logger()
            audit_logger.log(
                user_id=current_user.get("sub", "unknown"),
                username=current_user.get("sub", "unknown"),
                action="event.unlink.document",
                resource_type="event",
                resource_id=event.id,
                details={"document_id": document_id}
            )
        except Exception as exc:
            logger.warning("Failed to log audit event: %s", exc)

        return {"status": "unlinked", "event_id": event_id, "document_id": document_id}
    except HTTPException:
        session.rollback()
        raise
    except Exception as exc:
        session.rollback()
        logger.error("Failed to unlink document: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail="فشل فك الربط")
    finally:
        session.close()


@router_v1.get("/{event_id}/documents")
async def get_event_documents_v1(
    event_id: str,
    limit: int = Query(50, ge=1, le=200),
    current_user: dict = Depends(get_current_user)
):
    """جلب المستندات المرتبطة بحدث."""
    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()

    try:
        event = session.query(Event).filter(Event.id == event_id).first()
        if not event:
            raise HTTPException(status_code=404, detail="الحدث غير موجود")
        documents = get_event_documents(session, event_id, limit=limit)
        return {"event_id": event_id, "documents": documents}
    finally:
        session.close()


@router_v1.get("/{event_id}/intel", response_model=EventIntelResponse)
async def get_event_intel_v1(
    event_id: str,
    current_user: dict = Depends(get_current_user),
):
    """
    Get Event Intelligence fields (P0-3).

    - Facts: what_happened / where / when / actors
    - Assessment: assessment_text / confidence / competing_hypotheses
    - Sources: derived from evidence links (event_documents)
    """
    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()
    try:
        event = session.query(Event).filter(Event.id == event_id).first()
        if not event:
            raise HTTPException(status_code=404, detail="الحدث غير موجود")

        # derive sources from evidence links (canonical, avoids stale caches)
        doc_ids = (
            session.query(EventDocument.document_id)
            .filter(EventDocument.event_id == event_id)
            .all()
        )
        doc_id_list = [d[0] for d in doc_ids if d and d[0]]
        sources = doc_id_list

        # source_details: اسم المصدر ودرجة الموثوقية من جدول sources لكل مستند دليل
        source_details = []
        if doc_id_list:
            doc_source_ids = {
                row.id: getattr(row, "source_id", None)
                for row in session.query(Document.id, Document.source_id).filter(
                    Document.id.in_(doc_id_list)
                ).all()
            }
            source_ids = {sid for sid in doc_source_ids.values() if sid}
            source_info = {}
            if source_ids:
                for row in session.query(Source.id, Source.name, Source.trust_score).filter(
                    Source.id.in_(source_ids)
                ).all():
                    source_info[row.id] = (row.name, float(row.trust_score or 0.0))
            for did in doc_id_list:
                sid = doc_source_ids.get(did)
                name, trust = source_info.get(sid, (None, None)) if sid else (None, None)
                source_details.append(
                    EventSourceDetail(document_id=did, source_name=name, source_trust_score=trust)
                )

        # P1: confidence decay (best-effort)
        try:
            from core.confidence.decay import confidence_decay
            base = getattr(event, "intel_confidence", None)
            if base is None:
                # fallback from confidence_score 0..1
                base = int(round(float(getattr(event, "confidence_score", 0.0) or 0.0) * 100))
            decayed, staleness = confidence_decay(
                float(base),
                last_updated=getattr(event, "last_updated", None) or getattr(event, "when_ts", None),
            )
            decayed_i = int(round(decayed))
        except Exception:
            decayed_i = None
            staleness = None

        return EventIntelResponse(
            event_id=event.id,
            what_happened=getattr(event, "what_happened", None),
            where=getattr(event, "where_text", None),
            when=(event.when_ts.isoformat() if getattr(event, "when_ts", None) else None),
            actors=list(getattr(event, "actor_canonical_entity_ids", None) or []),
            assessment_text=getattr(event, "assessment_text", None),
            confidence=getattr(event, "intel_confidence", None),
            sources=sources,
            source_details=source_details,
            competing_hypotheses=list(getattr(event, "competing_hypotheses", None) or []),
            staleness_hours=staleness,
            decayed_confidence=decayed_i,
        )
    finally:
        session.close()


@router_v1.post("/{event_id}/intel", response_model=EventIntelResponse)
async def update_event_intel_v1(
    event_id: str,
    body: EventIntelUpdateRequest,
    current_user: dict = Depends(get_current_user),
):
    """
    Update Event Intelligence fields (P0-3).

    This is an **additive** endpoint and does not break existing event APIs.
    """
    if body.confidence is not None:
        try:
            c = int(body.confidence)
        except Exception:
            raise HTTPException(status_code=400, detail="confidence يجب أن يكون رقم (0-100)")
        if c < 0 or c > 100:
            raise HTTPException(status_code=400, detail="confidence خارج النطاق (0-100)")

    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()
    try:
        event = session.query(Event).filter(Event.id == event_id).first()
        if not event:
            raise HTTPException(status_code=404, detail="الحدث غير موجود")

        if body.what_happened is not None:
            event.what_happened = body.what_happened
        if body.where is not None:
            event.where_text = body.where
        if body.when is not None:
            event.when_ts = body.when
        if body.actors is not None:
            event.actor_canonical_entity_ids = body.actors
        if body.assessment_text is not None:
            event.assessment_text = body.assessment_text
        if body.confidence is not None:
            event.intel_confidence = int(body.confidence)
        if body.competing_hypotheses is not None:
            event.competing_hypotheses = body.competing_hypotheses

        # Best-effort: keep a cache of sources ids (non-authoritative)
        try:
            doc_ids = (
                session.query(EventDocument.document_id)
                .filter(EventDocument.event_id == event_id)
                .all()
            )
            event.sources_document_ids = [d[0] for d in doc_ids if d and d[0]]
        except Exception:
            pass

        session.commit()

        # Return fresh view (reuse GET logic)
        doc_ids2 = (
            session.query(EventDocument.document_id)
            .filter(EventDocument.event_id == event_id)
            .all()
        )
        doc_id_list2 = [d[0] for d in doc_ids2 if d and d[0]]
        sources = doc_id_list2

        source_details = []
        if doc_id_list2:
            doc_source_ids = {
                row.id: getattr(row, "source_id", None)
                for row in session.query(Document.id, Document.source_id).filter(
                    Document.id.in_(doc_id_list2)
                ).all()
            }
            source_ids = {sid for sid in doc_source_ids.values() if sid}
            source_info = {}
            if source_ids:
                for row in session.query(Source.id, Source.name, Source.trust_score).filter(
                    Source.id.in_(source_ids)
                ).all():
                    source_info[row.id] = (row.name, float(row.trust_score or 0.0))
            for did in doc_id_list2:
                sid = doc_source_ids.get(did)
                name, trust = source_info.get(sid, (None, None)) if sid else (None, None)
                source_details.append(
                    EventSourceDetail(document_id=did, source_name=name, source_trust_score=trust)
                )

        # P1: confidence decay (best-effort)
        try:
            from core.confidence.decay import confidence_decay
            base = getattr(event, "intel_confidence", None)
            if base is None:
                base = int(round(float(getattr(event, "confidence_score", 0.0) or 0.0) * 100))
            decayed, staleness = confidence_decay(
                float(base),
                last_updated=getattr(event, "last_updated", None) or getattr(event, "when_ts", None),
            )
            decayed_i = int(round(decayed))
        except Exception:
            decayed_i = None
            staleness = None

        return EventIntelResponse(
            event_id=event.id,
            what_happened=getattr(event, "what_happened", None),
            where=getattr(event, "where_text", None),
            when=(event.when_ts.isoformat() if getattr(event, "when_ts", None) else None),
            actors=list(getattr(event, "actor_canonical_entity_ids", None) or []),
            assessment_text=getattr(event, "assessment_text", None),
            confidence=getattr(event, "intel_confidence", None),
            sources=sources,
            source_details=source_details,
            competing_hypotheses=list(getattr(event, "competing_hypotheses", None) or []),
            staleness_hours=staleness,
            decayed_confidence=decayed_i,
        )
    except HTTPException:
        session.rollback()
        raise
    except Exception as exc:
        session.rollback()
        app_logger.error("Failed to update event intel: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail="فشل تحديث بيانات الحدث") from exc
    finally:
        session.close()


@router_v1.get("/{event_id}/judgment", response_model=EventJudgmentResponse)
async def get_event_judgment_v1(
    event_id: str,
    current_user: dict = Depends(get_current_user),
):
    """Get separated AI output vs analyst judgment fields (P1)."""
    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()
    try:
        event = session.query(Event).filter(Event.id == event_id).first()
        if not event:
            raise HTTPException(status_code=404, detail="الحدث غير موجود")

        return EventJudgmentResponse(
            event_id=event.id,
            ai_assessment_text=getattr(event, "ai_assessment_text", None),
            ai_confidence=getattr(event, "ai_confidence", None),
            analyst_judgment_text=getattr(event, "analyst_judgment_text", None),
            analyst_confidence_override=getattr(event, "analyst_confidence_override", None),
            analyst_overridden_at=(
                event.analyst_overridden_at.isoformat() if getattr(event, "analyst_overridden_at", None) else None
            ),
            analyst_overridden_by=getattr(event, "analyst_overridden_by", None),
        )
    finally:
        session.close()


@router_v1.post("/{event_id}/judgment", response_model=EventJudgmentResponse)
async def update_event_judgment_v1(
    event_id: str,
    body: EventJudgmentUpdateRequest,
    current_user: dict = Depends(get_current_user),
):
    """
    Update analyst judgment fields (P1).

    - Writes audit log when analyst overrides AI confidence/judgment.
    """
    if body.analyst_confidence_override is not None:
        try:
            c = int(body.analyst_confidence_override)
        except Exception:
            raise HTTPException(status_code=400, detail="analyst_confidence_override يجب أن يكون رقم (0-100)")
        if c < 0 or c > 100:
            raise HTTPException(status_code=400, detail="analyst_confidence_override خارج النطاق (0-100)")

    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()
    try:
        event = session.query(Event).filter(Event.id == event_id).first()
        if not event:
            raise HTTPException(status_code=404, detail="الحدث غير موجود")

        before = {
            "analyst_judgment_text": getattr(event, "analyst_judgment_text", None),
            "analyst_confidence_override": getattr(event, "analyst_confidence_override", None),
        }

        changed = False
        if body.analyst_judgment_text is not None:
            event.analyst_judgment_text = body.analyst_judgment_text
            changed = True
        if body.analyst_confidence_override is not None:
            event.analyst_confidence_override = int(body.analyst_confidence_override)
            changed = True

        if changed:
            event.analyst_overridden_at = datetime.utcnow()
            event.analyst_overridden_by = current_user.get("sub", "unknown")
        session.commit()

        if changed:
            try:
                get_audit_logger().log(
                    user_id=current_user.get("sub"),
                    username=current_user.get("sub"),
                    action="event.judgment.override",
                    resource_type="event",
                    resource_id=event_id,
                    details={"before": before, "after": {
                        "analyst_judgment_text": event.analyst_judgment_text,
                        "analyst_confidence_override": event.analyst_confidence_override,
                    }, "reason": body.reason},
                )
            except Exception as exc:
                logger.warning("Failed to audit judgment override: %s", exc)

        return EventJudgmentResponse(
            event_id=event.id,
            ai_assessment_text=getattr(event, "ai_assessment_text", None),
            ai_confidence=getattr(event, "ai_confidence", None),
            analyst_judgment_text=getattr(event, "analyst_judgment_text", None),
            analyst_confidence_override=getattr(event, "analyst_confidence_override", None),
            analyst_overridden_at=(
                event.analyst_overridden_at.isoformat() if getattr(event, "analyst_overridden_at", None) else None
            ),
            analyst_overridden_by=getattr(event, "analyst_overridden_by", None),
        )
    except HTTPException:
        session.rollback()
        raise
    except Exception as exc:
        session.rollback()
        app_logger.error("Failed to update event judgment: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail="فشل تحديث judgment") from exc
    finally:
        session.close()


class CorrelatedEvent(BaseModel):
    event_id: str
    score: float
    shared_locations: List[str] = []
    time_delta_hours: Optional[float] = None


@router_v1.get("/{event_id}/correlate", response_model=List[CorrelatedEvent])
async def correlate_event_v1(
    event_id: str,
    hours: int = Query(72, ge=1, le=720),
    limit: int = Query(10, ge=1, le=50),
    current_user: dict = Depends(get_current_user),
):
    """
    P1: Geo-temporal correlation (deterministic).

    Returns events within ±hours window that share geographic location names.
    Score = location_overlap_count - time_penalty.
    """
    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()
    try:
        event = session.query(Event).filter(Event.id == event_id).first()
        if not event:
            raise HTTPException(status_code=404, detail="الحدث غير موجود")

        # Pick reference timestamp
        ref = getattr(event, "when_ts", None) or getattr(event, "last_updated", None) or getattr(event, "first_seen", None)
        if ref is None:
            ref = datetime.utcnow()

        # Extract locations (best-effort)
        locs = set()
        try:
            gl = event.geographic_locations or []
            for item in gl:
                if isinstance(item, dict):
                    nm = (item.get("name") or item.get("region") or "").strip()
                    if nm:
                        locs.add(nm)
                elif isinstance(item, str) and item.strip():
                    locs.add(item.strip())
        except Exception:
            locs = set()

        if not locs:
            return []

        start = ref - timedelta(hours=int(hours))
        end = ref + timedelta(hours=int(hours))

        # Candidate events by time window
        candidates = (
            session.query(Event)
            .filter(Event.id != event_id)
            .filter(Event.last_updated >= start)
            .filter(Event.last_updated <= end)
            .order_by(Event.last_updated.desc())
            .limit(200)
            .all()
        )

        scored: List[CorrelatedEvent] = []
        for e in candidates:
            other_locs = set()
            try:
                gl2 = e.geographic_locations or []
                for item in gl2:
                    if isinstance(item, dict):
                        nm = (item.get("name") or item.get("region") or "").strip()
                        if nm:
                            other_locs.add(nm)
                    elif isinstance(item, str) and item.strip():
                        other_locs.add(item.strip())
            except Exception:
                other_locs = set()

            shared = sorted(list(locs & other_locs))
            if not shared:
                continue

            try:
                td_hours = abs((e.last_updated - ref).total_seconds() / 3600.0) if e.last_updated else None
            except Exception:
                td_hours = None

            # simple deterministic score
            base = float(len(shared))
            penalty = 0.0
            if td_hours is not None:
                penalty = min(td_hours / float(hours), 1.0)  # 0..1
            score = base - penalty

            scored.append(
                CorrelatedEvent(
                    event_id=e.id,
                    score=score,
                    shared_locations=shared,
                    time_delta_hours=td_hours,
                )
            )

        scored.sort(key=lambda x: x.score, reverse=True)
        return scored[:limit]
    finally:
        session.close()


@router_v1.post("/{event_id}/scenarios")
async def generate_event_scenarios_v1(
    event_id: str,
    current_user: dict = Depends(get_current_user),
):
    """
    P2: Scenario generation (deterministic stub).

    Stores generated scenarios inside `events.scenario_projection` (already exists).
    """
    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()
    try:
        event = session.query(Event).filter(Event.id == event_id).first()
        if not event:
            raise HTTPException(status_code=404, detail="الحدث غير موجود")

        locs = []
        try:
            for item in (event.geographic_locations or []):
                if isinstance(item, dict):
                    nm = (item.get("name") or item.get("region") or "").strip()
                    if nm:
                        locs.append(nm)
                elif isinstance(item, str) and item.strip():
                    locs.append(item.strip())
        except Exception:
            locs = []
        loc = locs[0] if locs else (getattr(event, "where_text", None) or "غير محدد")

        base_conf = getattr(event, "intel_confidence", None)
        if base_conf is None:
            base_conf = int(round(float(getattr(event, "confidence_score", 0.0) or 0.0) * 100))

        scenarios = [
            {
                "name": "تصعيد سريع",
                "likelihood": min(max(base_conf, 0), 100),
                "assumptions": ["زيادة المصادر خلال 24-48 ساعة", "توسع جغرافي محتمل"],
                "indicators": ["ارتفاع SPIKE", "GEO-SPREAD", "زيادة KEY-ACTOR"],
                "recommended_actions": ["رفع المراقبة", "تحقق من المصادر عالية الثقة"],
                "where": loc,
            },
            {
                "name": "استقرار/انحسار",
                "likelihood": max(0, 100 - min(max(base_conf, 0), 100)),
                "assumptions": ["عدم ورود أدلة جديدة", "انخفاض الاهتمام الإعلامي"],
                "indicators": ["انخفاض مصادر جديدة", "انخفاض confidence"],
                "recommended_actions": ["مراقبة دورية", "تحديث خلال 72 ساعة"],
                "where": loc,
            },
        ]

        payload = {
            "generated_at": datetime.utcnow().isoformat(),
            "generated_by": current_user.get("sub", "unknown"),
            "method": "deterministic_v1",
            "scenarios": scenarios,
        }
        event.scenario_projection = payload
        session.commit()
        return {"event_id": event.id, "scenario_projection": payload}
    except HTTPException:
        session.rollback()
        raise
    except Exception as exc:
        session.rollback()
        app_logger.error("Scenario generation failed: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail="فشل توليد السيناريوهات") from exc
    finally:
        session.close()


@router_v1.post("/{event_id}/recompute-evidence")
async def recompute_evidence_v1(
    event_id: str,
    current_user: dict = Depends(get_current_user)
):
    """Recompute evidence relevance scores for an event's links."""
    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()

    try:
        event = session.query(Event).filter(Event.id == event_id).first()
        if not event:
            raise HTTPException(status_code=404, detail="الحدث غير موجود")

        updated = recompute_evidence_for_event(session, event_id)
        session.commit()

        try:
            from core.auth.audit import get_audit_logger
            audit_logger = get_audit_logger()
            audit_logger.log(
                user_id=current_user.get('sub', 'unknown'),
                username=current_user.get('sub', 'unknown'),
                action='event.recompute.evidence',
                resource_type='event',
                resource_id=event_id,
                details={'updated': updated}
            )
        except Exception:
            logger.warning('Failed to write audit for recompute-evidence')

        return {"event_id": event_id, "updated": updated}
    except HTTPException:
        session.rollback()
        raise
    except Exception as exc:
        session.rollback()
        logger.error("Failed to recompute evidence: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail="فشل إعادة حساب الأدلة")
    finally:
        session.close()


# تخزين مؤقت لنتيجة /events/cluster (الصفحة الأولى) لتسريع لوحة التحكم وتبويب الأحداث
_cluster_cache: dict = {}
_cluster_cache_ttl_seconds = 600  # 10 دقائق

def _cluster_cache_key(page: int, per_page: int, category_filter: Optional[str], min_score: Optional[float], sort_by: str) -> str:
    return f"cluster:{page}:{per_page}:{category_filter or ''}:{min_score}:{sort_by}"

def _cluster_cache_get(key: str) -> Optional[EventsListResponse]:
    entry = _cluster_cache.get(key)
    if not entry:
        return None
    if time.time() > entry.get("expires_at", 0):
        try:
            del _cluster_cache[key]
        except KeyError:
            pass
        return None
    data = entry.get("data")
    if data is None:
        return None
    try:
        return EventsListResponse.model_validate(data)
    except Exception:
        return None

def _cluster_cache_set(key: str, response: EventsListResponse) -> None:
    _cluster_cache[key] = {
        "data": response.model_dump(mode="json"),
        "expires_at": time.time() + _cluster_cache_ttl_seconds,
    }


@router.get("/cluster", response_model=EventsListResponse)
async def cluster_documents(
    page: int = Query(1, ge=1, description="رقم الصفحة"),
    per_page: int = Query(20, ge=1, le=200, description="عدد العناصر في الصفحة (1-200)"),
    category_filter: Optional[str] = None,
    min_score: Optional[float] = None,
    sort_by: str = Query("last_updated", description="ترتيب: last_updated أو relevance")
):
    """تجميع المستندات في أحداث مع دعم pagination و filtering"""
    # استرجاع من الـ cache للطلب الشائع (صفحة أولى، بدون فلاتر)
    if page == 1 and per_page in (20, 50) and not category_filter and min_score is None and sort_by == "last_updated":
        cache_key = _cluster_cache_key(page, per_page, category_filter, min_score, sort_by)
        cached = _cluster_cache_get(cache_key)
        if cached is not None:
            return cached

    try:
        engine = get_database_engine(settings.DATABASE_URL)
        Session = get_session_factory(engine)
        session = Session()
        
        try:
            # جلب المستندات مع filtering
            query = session.query(Document)
            
            if category_filter:
                # افتراض وجود category في meta_data (العمود في الجدول هو meta_data)
                query = query.filter(Document.meta_data.contains({"category": category_filter}))
            
            # ترتيب حسب المطلوب (Document لا يملك trend_score؛ نستخدم quality_score أو published_at)
            if sort_by == "last_updated":
                query = query.order_by(Document.published_at.desc())
            elif sort_by == "relevance":
                query = query.order_by(
                    func.coalesce(Document.quality_score, 0.0).desc(),
                    Document.published_at.desc(),
                )
            
            # حساب الإجمالي
            total = query.count()
            
            # pagination
            documents = query.offset((page - 1) * per_page).limit(per_page).all()
            
            if not documents:
                return EventsListResponse(
                    events=[], 
                    total=0, 
                    page=page, 
                    per_page=per_page,
                    has_next=False,
                    has_prev=page > 1
                )
            
            # تحويل إلى نماذج Document
            doc_models = [
                DocModel(
                    id=doc.id,
                    title=doc.title,
                    content=doc.content,
                    source=doc.source,
                    source_url=doc.source_url,
                    published_at=doc.published_at,
                    language=doc.language,
                    # مهم: EventClustering يعتمد على document.metadata لاستخراج location/entities/trust_score
                    metadata=_build_doc_metadata_for_clustering(doc),
                )
                for doc in documents
            ]
            
            # تجميع الأحداث
            clustering = EventClustering(similarity_threshold=0.6)
            events = clustering.cluster_documents(doc_models)
            
            # تصفية حسب min_score إذا كان محدد
            if min_score is not None:
                events = [e for e in events if e.metadata.get("event_score", 0) >= min_score]
            
            # تحويل إلى EventResponse
            event_responses = []
            for event in events:
                metadata = event.metadata or {}
                # ضمان وجود id للـ UI (EventClustering ينتج Events بدون id)
                # نستخدم id ثابت مشتق من IDs الأدلة حتى يفتح المودال عند الضغط.
                event_id = getattr(event, "id", None) or None
                if not event_id:
                    try:
                        import hashlib

                        doc_ids = list(getattr(event, "documents", None) or [])
                        if doc_ids:
                            seed = "|".join(sorted([str(x) for x in doc_ids if x]))
                        else:
                            seed = f"{getattr(event, 'title', '')}|{getattr(event, 'first_seen', '')}|{getattr(event, 'last_updated', '')}"
                        digest = hashlib.sha1(seed.encode("utf-8")).hexdigest()[:12]
                        event_id = f"cluster_{digest}"
                    except Exception:
                        # fallback: best-effort string id
                        event_id = f"cluster_{page}_{len(event_responses)}"

                event_responses.append(EventResponse(
                    id=event_id,
                    title=event.title,
                    description=event.description,
                    category=event.category,
                    entities=event.entities,
                    documents=event.documents,
                    first_seen=event.first_seen,
                    last_updated=event.last_updated,
                    trend_score=event.trend_score,
                    event_score=metadata.get("event_score"),
                    metadata=metadata,
                    # حقول Event Engine
                    status=metadata.get("status"),
                    confidence_score=metadata.get("confidence_score"),
                    source_count=metadata.get("sources_count"),
                    geographic_locations=metadata.get("geographic_locations"),
                    # حقول Strategic Analysis
                    strategic_analysis=metadata.get("strategic_analysis"),
                    scenario_projection=metadata.get("scenario_projection"),
                ))
            
            response = EventsListResponse(
                events=event_responses,
                total=total,
                page=page,
                per_page=per_page,
                has_next=(page * per_page) < total,
                has_prev=page > 1
            )
            if page == 1 and per_page in (20, 50) and not category_filter and min_score is None and sort_by == "last_updated":
                _cluster_cache_set(_cluster_cache_key(page, per_page, category_filter, min_score, sort_by), response)
            return response
            
        finally:
            session.close()
            
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"خطأ في تجميع الأحداث: {str(e)}")


def _build_doc_metadata_for_clustering(doc: Document) -> Dict[str, Any]:
    """
    Build metadata for clustering from DB doc.

    Why:
    - `EventClustering` and `EventEngine` rely on `Document.metadata.entities` and trust fields.
    - Our DB uses `meta_data` column; many docs don't have NER entities stored.
    - We add lightweight LOCATION extraction on the fly to avoid "📍 غير محدد" everywhere.
    """
    md = doc.meta_data or {}
    if not isinstance(md, dict):
        md = {}
    else:
        # avoid mutating SQLAlchemy JSON in-place accidentally
        md = dict(md)

    # If entities are missing, extract a few LOCATION mentions deterministically
    ents = md.get("entities")
    if not isinstance(ents, list) or not ents:
        try:
            text = (doc.title or "") + "\n" + (doc.content or "")
            mentions = extract_mentions(text, max_mentions=60)
            locs: List[Dict[str, Any]] = []
            seen = set()
            for m in mentions:
                if getattr(m, "entity_type", None) != "location":
                    continue
                name = (m.canonical_name or "").strip()
                if not name or name in seen:
                    continue
                seen.add(name)
                locs.append({"text": name, "label": "LOCATION"})
                if len(locs) >= 12:
                    break

            # Fallback: keyword scan for common geo names (Arabic-first).
            if not locs:
                from core.entities.normalization import normalize_name

                norm = normalize_name(text)
                # Keep this list short but high-coverage for OSINT headlines.
                common_locations = [
                    # Countries / regions
                    "سوريا", "العراق", "لبنان", "فلسطين", "إسرائيل", "الاردن", "مصر", "السعودية", "الإمارات", "قطر",
                    "الكويت", "البحرين", "عمان", "اليمن", "ليبيا", "تونس", "الجزائر", "المغرب", "السودان",
                    "إيران", "تركيا", "روسيا", "أوكرانيا", "الصين", "الولايات المتحدة", "أميركا", "بريطانيا", "فرنسا", "ألمانيا",
                    # Cities / hotspots
                    "دمشق", "حلب", "حمص", "اللاذقية", "درعا",
                    "بيروت", "بغداد", "طهران", "الرياض", "القاهرة", "صنعاء", "غزة", "القدس", "رام الله",
                    "أنقرة", "إسطنبول", "موسكو", "كييف", "واشنطن", "لندن", "باريس", "برلين", "بكين",
                ]
                for raw in common_locations:
                    n = normalize_name(raw)
                    if n and n in norm:
                        locs.append({"text": raw, "label": "LOCATION"})
                        if len(locs) >= 6:
                            break

            if locs:
                md["entities"] = locs
        except Exception:
            # Keep clustering resilient; metadata is optional.
            pass

    return md


@router.get("/anomalies")
async def get_anomalies():
    """كشف الشذوذ"""
    try:
        engine = get_database_engine(settings.DATABASE_URL)
        Session = get_session_factory(engine)
        session = Session()
        
        try:
            # جلب آخر 100 مستند
            documents = session.query(Document).order_by(
                Document.collected_at.desc()
            ).limit(100).all()
            
            if not documents:
                return {"anomalies": [], "message": "لا توجد مستندات"}
            
            # تحويل إلى نماذج
            doc_models = [
                DocModel(
                    id=doc.id,
                    title=doc.title,
                    content=doc.content,
                    source=doc.source,
                    source_url=doc.source_url,
                    published_at=doc.published_at,
                    language=doc.language
                )
                for doc in documents
            ]
            
            # كشف الشذوذ (استخدام Early Warning System)
            warning_system = get_early_warning_system()
            documents_dict = [
                {
                    'id': doc.id,
                    'published_at': doc.published_at,
                    'source': doc.source,
                    'is_duplicate': False
                }
                for doc in doc_models
            ]
            alerts = warning_system.detect_patterns(
                events=[],
                documents=documents_dict,
                dedup_aware=True
            )
            
            anomalies = []
            for i, alert in enumerate(alerts):
                item = {
                    "type": alert.alert_type,
                    "message": alert.message,
                    "severity": alert.level.value.upper() if hasattr(alert.level, 'value') else str(alert.level),
                    "explanation": alert.explanation
                }
                try:
                    from core.ai.feature_flags import get_ai_feature_enabled
                    if get_ai_feature_enabled("alert_urgency") and i < 5:
                        from core.ai.classifiers import classify_alert_urgency_ai
                        urgency = classify_alert_urgency_ai(
                            message=alert.message,
                            explanation=alert.explanation or "",
                            severity=item.get("severity", ""),
                        )
                        if urgency:
                            item["ai_urgency"] = urgency
                except Exception:
                    pass
                anomalies.append(item)

            return {
                "anomalies": anomalies,
                "total": len(anomalies)
            }
        finally:
            session.close()
            
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"خطأ: {str(e)}")


class SummarizeEventRequest(BaseModel):
    event_id: str
    summary_type: str = "medium"  # short, medium, long
    language: str = "ar"


@router.post("/summarize")
async def summarize_event(request: SummarizeEventRequest):
    """
    تلخيص حدث باستخدام AI
    """
    try:
        engine = get_database_engine(settings.DATABASE_URL)
        Session = get_session_factory(engine)
        session = Session()
        
        # جلب الحدث من قاعدة البيانات
        event = session.query(Event).filter(Event.id == request.event_id).first()
        if not event:
            raise HTTPException(status_code=404, detail="الحدث غير موجود")
        
        # دمج جميع مستندات الحدث
        event_text = f"الحدث: {event.title}\n\n"
        event_text += f"الوصف: {event.description}\n\n"
        event_text += "المستندات المرتبطة:\n"
        
        for doc in event.documents:
            event_text += f"- {doc.title}: {doc.content[:200]}...\n"
        
        # تلخيص النص باستخدام AI مع الحفظ
        ai_service = get_ai_service()
        result = ai_service.summarize(
            text=event_text,
            source_type="event", 
            source_id=request.event_id,
            max_length=200,
            language=request.language,
            summary_type=request.summary_type
        )
        
        return {
            "event_id": request.event_id,
            "event_title": event.title,
            "summary": result
        }
        
    except HTTPException:
        raise
    except RuntimeError as e:
        if "تم تجاوز الحد" in str(e):
            raise HTTPException(status_code=429, detail=str(e))
        raise HTTPException(status_code=503, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"خطأ في تلخيص الحدث: {str(e)}")
    finally:
        session.close()


@router.post("/{event_id}/analysis")
async def analyze_event(
    event_id: str, 
    request: EventAnalysisRequest,
    current_user: dict = Depends(get_current_user)
):
    """تحليل حدث باستخدام AI مع التفسير الشامل"""
    try:
        engine = get_database_engine(settings.DATABASE_URL)
        Session = get_session_factory(engine)
        session = Session()
        
        try:
            # جلب المستندات المرتبطة بالحدث
            documents = []
            if request.include_documents:
                # جلب المستندات من قاعدة البيانات
                docs_query = session.query(Document).filter(
                    Document.id.in_([event_id])  # سيتم تعديل هذا حسب كيفية ربط الأحداث بالمستندات
                ).all()
                
                # تحويل إلى نماذج Document (الجدول يستخدم meta_data)
                documents = [
                    DocModel(
                        id=doc.id,
                        title=doc.title,
                        content=doc.content,
                        source=doc.source,
                        source_url=doc.source_url,
                        published_at=doc.published_at,
                        language=doc.language,
                        metadata=doc.meta_data or {}
                    ) for doc in docs_query
                ]
            
            # إنشاء Event object من البيانات المتاحة
            # (هذا جزء سيحتاج لتعديل حسب كيفية تخزين الأحداث)
            
            event = EventModel(
                id=event_id,
                title="عنوان تجريبي",  # سيتم تحسين هذا لاحقاً
                description="وصف تجريبي",
                category="general",
                entities=[],
                documents=[doc.id for doc in documents],
                first_seen=datetime.now(),
                last_updated=datetime.now(),
                trend_score=50.0,
                metadata={}
            )
            
            # استدعاء خدمة AI
            ai_service = get_ai_service()
            analysis_result = ai_service.analyze_event(
                event=event,
                all_documents=documents,
                source_type="event",
                source_id=event_id,
                language=request.language
            )
            
            return {
                "event_id": event_id,
                "analysis": analysis_result,
                "explanation": {
                    "why_important": analysis_result["explanation"]["why_important"],
                    "influencing_factors": {
                        "ai_factors": analysis_result["explanation"]["ai_factors"],
                        "numeric_factors": analysis_result["explanation"]["numeric_factors"],
                        "score_breakdown": analysis_result["explanation"]["event_score_breakdown"]
                    }
                },
                "status": "success"
            }
            
        finally:
            session.close()
            
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"خطأ في تحليل الحدث: {str(e)}")


# =====================================================
# Human-in-the-loop Endpoints
# =====================================================

class ConfirmEventRequest(BaseModel):
    reason: Optional[str] = None


@router.post("/{event_id}/confirm")
async def confirm_event(
    event_id: str,
    request: ConfirmEventRequest,
    current_user: dict = Depends(get_current_user)
):
    """تأكيد حدث (Human-in-the-loop)"""
    try:
        engine = get_database_engine(settings.DATABASE_URL)
        Session = get_session_factory(engine)
        session = Session()
        
        try:
            # جلب الحدث
            event = session.query(Event).filter(Event.id == event_id).first()
            if not event:
                raise HTTPException(status_code=404, detail="الحدث غير موجود")
            
            # تحديث metadata
            if not event.meta_data:
                event.meta_data = {}
            
            event.meta_data['is_confirmed'] = True
            event.meta_data['confirmed_by'] = current_user.get('sub')
            event.meta_data['confirmed_at'] = datetime.now().isoformat()
            event.meta_data['confirmation_reason'] = request.reason
            
            session.commit()
            
            # تسجيل Audit Log
            event_engine = get_event_engine()
            event_engine.confirm_event(
                event_id=event_id,
                user_id=current_user.get('sub'),
                username=current_user.get('sub'),
                reason=request.reason
            )
            
            # Learning Loop: تحديث Trust Scores
            try:
                from core.events.learning_loop import get_learning_loop
                learning_loop = get_learning_loop()
                
                # استخراج source_ids من المستندات
                source_ids = []
                for doc_id in event.documents or []:
                    doc = session.query(Document).filter(Document.id == doc_id).first()
                    if doc and doc.source_id:
                        source_ids.append(doc.source_id)
                
                if source_ids:
                    learning_loop.on_event_confirmed(
                        event_id=event_id,
                        user_id=current_user.get('sub'),
                        sources=source_ids
                    )
            except Exception as e:
                logger.warning(f"⚠️  خطأ في Learning Loop: {e}")
            
            return {
                "event_id": event_id,
                "status": "confirmed",
                "confirmed_by": current_user.get('sub'),
                "confirmed_at": event.meta_data['confirmed_at']
            }
            
        finally:
            session.close()
            
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"خطأ في تأكيد الحدث: {str(e)}")


class RejectEventRequest(BaseModel):
    reason: str  # إلزامي للرفض


@router.post("/{event_id}/reject")
async def reject_event(
    event_id: str,
    request: RejectEventRequest,
    current_user: dict = Depends(get_current_user)
):
    """رفض حدث (Human-in-the-loop)"""
    try:
        engine = get_database_engine(settings.DATABASE_URL)
        Session = get_session_factory(engine)
        session = Session()
        
        try:
            # جلب الحدث
            event = session.query(Event).filter(Event.id == event_id).first()
            if not event:
                raise HTTPException(status_code=404, detail="الحدث غير موجود")
            
            # تحديث metadata
            if not event.meta_data:
                event.meta_data = {}
            
            event.meta_data['is_rejected'] = True
            event.meta_data['rejected_by'] = current_user.get('sub')
            event.meta_data['rejected_at'] = datetime.now().isoformat()
            event.meta_data['rejection_reason'] = request.reason
            
            # تغيير الحالة إلى ARCHIVED
            event.status = 'archived'
            
            session.commit()
            
            # تسجيل Audit Log
            event_engine = get_event_engine()
            event_engine.reject_event(
                event_id=event_id,
                user_id=current_user.get('sub'),
                username=current_user.get('sub'),
                reason=request.reason
            )
            
            return {
                "event_id": event_id,
                "status": "rejected",
                "rejected_by": current_user.get('sub'),
                "rejected_at": event.meta_data['rejected_at'],
                "reason": request.reason
            }
            
        finally:
            session.close()
            
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"خطأ في رفض الحدث: {str(e)}")


class MergeEventsRequest(BaseModel):
    event_ids: List[str]
    reason: Optional[str] = None


@router.post("/merge")
async def merge_events(
    request: MergeEventsRequest,
    current_user: dict = Depends(get_current_user)
):
    """دمج عدة أحداث في حدث واحد (Human-in-the-loop)"""
    try:
        if len(request.event_ids) < 2:
            raise HTTPException(
                status_code=400, 
                detail="يجب أن يكون هناك على الأقل حدثين للدمج"
            )
        
        engine = get_database_engine(settings.DATABASE_URL)
        Session = get_session_factory(engine)
        session = Session()
        
        try:
            # جلب جميع الأحداث
            events = session.query(Event).filter(
                Event.id.in_(request.event_ids)
            ).all()
            
            if len(events) != len(request.event_ids):
                raise HTTPException(
                    status_code=404, 
                    detail="بعض الأحداث غير موجودة"
                )
            
            # استخدام أول حدث كحدث رئيسي
            main_event = events[0]
            
            # جمع جميع المستندات من الأحداث الأخرى
            all_document_ids = set(main_event.documents or [])
            for event in events[1:]:
                if event.documents:
                    all_document_ids.update(event.documents)
            
            # تحديث الحدث الرئيسي
            main_event.documents = list(all_document_ids)
            main_event.source_count = len(all_document_ids)
            
            # تحديث metadata
            if not main_event.meta_data:
                main_event.meta_data = {}
            
            main_event.meta_data['merged_from'] = request.event_ids[1:]
            main_event.meta_data['merged_by'] = current_user.get('sub')
            main_event.meta_data['merged_at'] = datetime.now().isoformat()
            main_event.meta_data['merge_reason'] = request.reason
            
            # حذف الأحداث الأخرى (أو أرشفتها)
            for event in events[1:]:
                event.status = 'archived'
                if not event.meta_data:
                    event.meta_data = {}
                event.meta_data['merged_into'] = main_event.id
            
            session.commit()
            
            # تسجيل Audit Log
            event_engine = get_event_engine()
            merged_event_id = event_engine.merge_events(
                event_ids=request.event_ids,
                user_id=current_user.get('sub'),
                username=current_user.get('sub'),
                reason=request.reason
            )
            
            return {
                "merged_event_id": main_event.id,
                "merged_from": request.event_ids[1:],
                "merged_by": current_user.get('sub'),
                "merged_at": main_event.meta_data['merged_at'],
                "total_documents": len(all_document_ids)
            }
            
        finally:
            session.close()
            
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"خطأ في دمج الأحداث: {str(e)}")


class SplitEventRequest(BaseModel):
    document_groups: List[List[str]]  # كل مجموعة = حدث جديد
    reason: Optional[str] = None


@router.post("/{event_id}/split")
async def split_event(
    event_id: str,
    request: SplitEventRequest,
    current_user: dict = Depends(get_current_user)
):
    """تقسيم حدث إلى عدة أحداث (Human-in-the-loop)"""
    try:
        if len(request.document_groups) < 2:
            raise HTTPException(
                status_code=400,
                detail="يجب أن يكون هناك على الأقل مجموعتين من المستندات للتقسيم"
            )
        
        engine = get_database_engine(settings.DATABASE_URL)
        Session = get_session_factory(engine)
        session = Session()
        
        try:
            # جلب الحدث الأصلي
            original_event = session.query(Event).filter(Event.id == event_id).first()
            if not original_event:
                raise HTTPException(status_code=404, detail="الحدث غير موجود")
            
            # التحقق من أن جميع المستندات موجودة في الحدث الأصلي
            original_docs = set(original_event.documents or [])
            all_split_docs = set()
            for group in request.document_groups:
                all_split_docs.update(group)
            
            if not all_split_docs.issubset(original_docs):
                raise HTTPException(
                    status_code=400,
                    detail="بعض المستندات غير موجودة في الحدث الأصلي"
                )
            
            # إنشاء أحداث جديدة
            new_event_ids = []
            for i, doc_group in enumerate(request.document_groups):
                new_event = Event(
                    title=f"{original_event.title} (جزء {i+1})",
                    description=original_event.description,
                    category_id=original_event.category_id,
                    documents=doc_group,
                    source_count=len(doc_group),
                    first_seen=original_event.first_seen,
                    last_updated=datetime.now(),
                    status='active',
                    confidence_score=original_event.confidence_score,
                    meta_data={
                        'split_from': event_id,
                        'split_by': current_user.get('sub'),
                        'split_at': datetime.now().isoformat(),
                        'split_reason': request.reason,
                        'split_group_index': i
                    }
                )
                session.add(new_event)
                session.flush()  # للحصول على ID
                new_event_ids.append(new_event.id)
            
            # أرشفة الحدث الأصلي
            original_event.status = 'archived'
            if not original_event.meta_data:
                original_event.meta_data = {}
            original_event.meta_data['split_into'] = new_event_ids
            original_event.meta_data['split_by'] = current_user.get('sub')
            original_event.meta_data['split_at'] = datetime.now().isoformat()
            
            session.commit()
            
            # تسجيل Audit Log
            event_engine = get_event_engine()
            event_engine.split_event(
                event_id=event_id,
                document_groups=request.document_groups,
                user_id=current_user.get('sub'),
                username=current_user.get('sub'),
                reason=request.reason
            )
            
            return {
                "original_event_id": event_id,
                "new_event_ids": new_event_ids,
                "split_by": current_user.get('sub'),
                "split_at": datetime.now().isoformat(),
                "total_new_events": len(new_event_ids)
            }
            
        finally:
            session.close()
            
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"خطأ في تقسيم الحدث: {str(e)}")


class UpdateEventStatusRequest(BaseModel):
    status: str  # emerging, active, escalating, resolved, archived
    reason: Optional[str] = None
    manual_override: bool = False


@router.post("/{event_id}/status")
async def update_event_status(
    event_id: str,
    request: UpdateEventStatusRequest,
    current_user: dict = Depends(get_current_user)
):
    """تحديث حالة الحدث (يدوي أو تلقائي)"""
    try:
        engine = get_database_engine(settings.DATABASE_URL)
        Session = get_session_factory(engine)
        session = Session()
        
        try:
            # جلب الحدث
            event = session.query(Event).filter(Event.id == event_id).first()
            if not event:
                raise HTTPException(status_code=404, detail="الحدث غير موجود")
            
            # التحقق من الحالة الجديدة
            try:
                new_status = EventStatus(request.status)
            except ValueError:
                raise HTTPException(
                    status_code=400,
                    detail=f"حالة غير صحيحة: {request.status}"
                )
            
            # التحقق من الانتقال
            current_status = EventStatus(event.status) if event.status else EventStatus.EMERGING
            event_engine = get_event_engine()
            
            if not event_engine.can_transition_to(current_status, new_status):
                raise HTTPException(
                    status_code=400,
                    detail=f"الانتقال غير مسموح: {current_status.value} → {new_status.value}"
                )
            
            # تحديث الحالة
            event.status = new_status.value
            
            if request.manual_override:
                if not event.meta_data:
                    event.meta_data = {}
                event.meta_data['manual_status_override'] = True
                event.meta_data['status_override_by'] = current_user.get('sub')
                event.meta_data['status_override_at'] = datetime.now().isoformat()
                event.meta_data['status_override_reason'] = request.reason
            
            session.commit()
            
            # تسجيل Audit Log
            from core.auth.audit import get_audit_logger
            audit_logger = get_audit_logger()
            audit_logger.log(
                user_id=current_user.get('sub'),
                username=current_user.get('sub'),
                action="update_status",
                resource_type="event",
                resource_id=event_id,
                details={
                    "old_status": current_status.value,
                    "new_status": new_status.value,
                    "manual_override": request.manual_override,
                    "reason": request.reason
                }
            )
            
            return {
                "event_id": event_id,
                "old_status": current_status.value,
                "new_status": new_status.value,
                "manual_override": request.manual_override,
                "updated_by": current_user.get('sub')
            }
            
        finally:
            session.close()
            
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"خطأ في تحديث حالة الحدث: {str(e)}")
