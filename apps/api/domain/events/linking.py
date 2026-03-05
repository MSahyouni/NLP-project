"""
P4: Event ↔ Document Linking
Helpers لإنشاء حدث من مستند + ربط/فك ربط + جلب مستندات الحدث + اقتراح أحداث لمستند.
"""

import logging
from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any

from sqlalchemy.orm import Session

from core.storage.database import (
    Event,
    Document,
    EventDocument,
    EventEntity,
    Entity,
    Category,
    Source,
)

logger = logging.getLogger(__name__)


def suggest_event_title_for_document(document: Document) -> Optional[Dict[str, str]]:
    """
    اقتراح عنوان ووصف قصير لحدث من محتوى المستند (عبر AI).
    يُستخدم عند إنشاء حدث جديد أو لملء نموذج الواجهة.
    Returns:
        {"title": "...", "description": "..."} أو None عند الفشل أو تعطيل الميزة.
    """
    try:
        from configs.settings import settings
        try:
            from core.ai.feature_flags import get_ai_feature_enabled
            if not get_ai_feature_enabled("event_suggest_title"):
                return None
        except Exception:
            from configs.settings import settings
            if not getattr(settings, "AI_EVENT_SUGGEST_TITLE", False):
                return None
        from pydantic import BaseModel, Field
        from core.ai import get_ai_cfg
        from core.ai.client import AIClient, AIError

        class EventTitleSuggestion(BaseModel):
            title: str = Field(description="عنوان الحدث بجملة واحدة بالعربية")
            description: str = Field(description="وصف قصير (سطر أو سطرين) بالعربية")

        snippet = ((document.title or "") + "\n" + (document.content or "")[:2000]).strip()
        if not snippet:
            return None
        cfg = get_ai_cfg(settings)
        client = AIClient(cfg)
        system = (
            "أنت مساعد لاستخراج عناوين أحداث من نصوص إخبارية. أعد JSON فقط.\n"
            "البنية: {\"title\": \"عنوان الحدث بجملة واحدة\", \"description\": \"وصف قصير بالعربية\"}."
        )
        user = f"من النص التالي اقترح عنوان حدث ووصفاً قصيراً:\n\n{snippet[:2500]}"
        out = client.generate_json(system=system, user=user, out_model=EventTitleSuggestion)
        if out and getattr(out, "title", None):
            return {
                "title": (getattr(out, "title") or "").strip() or "حدث جديد",
                "description": (getattr(out, "description") or "").strip()[:500] or (document.title or "")[:300],
            }
    except (AIError, Exception) as e:
        logger.debug("Event title suggestion failed: %s", e)
    return None


def _resolve_category_id(session: Session, event_type: Optional[str]) -> Optional[str]:
    """يحاول مطابقة event_type مع Category.code أو Category.name."""
    if not event_type:
        return None
    category = session.query(Category).filter(Category.code == event_type).first()
    if not category:
        category = session.query(Category).filter(Category.name == event_type).first()
    return category.id if category else None


def _update_event_source_count(session: Session, event_id: str) -> None:
    """يحسب عدد المصادر المختلفة المرتبطة بالحدث ويحدّث events.source_count."""
    sources = (
        session.query(Document.source)
        .join(EventDocument, EventDocument.document_id == Document.id)
        .filter(EventDocument.event_id == event_id)
        .distinct()
        .all()
    )
    count = len([s for (s,) in sources if s])
    session.query(Event).filter(Event.id == event_id).update({"source_count": count})


def _update_event_geographic_locations(session: Session, event_id: str) -> None:
    """يحدّث Event.geographic_locations من المستندات والكيانات المرتبطة بالحدث."""
    event = session.query(Event).filter(Event.id == event_id).first()
    if not event:
        return
    records = (
        session.query(Document)
        .join(EventDocument, EventDocument.document_id == Document.id)
        .filter(EventDocument.event_id == event_id)
        .all()
    )
    documents_dict = [{"metadata": (doc.meta_data or {})} for doc in records]
    entities_dict = []
    try:
        entity_links = (
            session.query(Entity)
            .join(EventEntity, EventEntity.entity_id == Entity.id)
            .filter(EventEntity.event_id == event_id)
            .all()
        )
        entities_dict = [{"label": getattr(e, "label", e.entity_type), "text": getattr(e, "text", e.name)} for e in entity_links]
    except Exception:
        pass
    try:
        from core.events.event_engine import get_event_engine
        engine = get_event_engine()
        locations = engine.extract_geographic_locations(documents_dict, entities=entities_dict or None)
        event.geographic_locations = [
            {
                "name": loc.name,
                "confidence": loc.confidence,
                "region": getattr(loc, "region", None),
                "country": getattr(loc, "country", None),
                "latitude": getattr(loc, "latitude", None),
                "longitude": getattr(loc, "longitude", None),
            }
            for loc in locations
        ]
    except Exception as e:
        logger.debug("Update event geographic_locations failed: %s", e)


def _link_entities_from_document(session: Session, event_id: str, document_id: str) -> int:
    """يربط كيانات المستند بالحدث (إن وجدت entities مسبقاً)."""
    entities = session.query(Entity).filter(Entity.document_id == document_id).all()
    created = 0
    for entity in entities:
        existing = session.query(EventEntity).filter(
            EventEntity.event_id == event_id,
            EventEntity.entity_id == entity.id
        ).first()
        if existing:
            continue
        session.add(EventEntity(event_id=event_id, entity_id=entity.id, role="RELATED"))
        created += 1
    return created


def create_event_from_document(
    session: Session,
    document: Document,
    title: Optional[str],
    event_type: Optional[str],
    link_type: str,
    created_by: Optional[str],
    auto_extract: bool,
) -> Event:
    """
    ينشئ Event جديد من Document ويربطه كـ evidence.
    - title: إن لم يُرسل يستخدم document.title
    - link_type: افتراضياً primary
    - auto_extract: ربط entities إن كانت موجودة
    """
    category_id = _resolve_category_id(session, event_type)

    # اقتراح عنوان/وصف من AI إن لم يُمرّر title (يُرجع None إن المعطّل)
    suggested = suggest_event_title_for_document(document) if not title else None

    # P0-3: populate facts fields deterministically (best-effort)
    # - what_happened: doc title (or snippet of content)
    # - when_ts: doc published_at
    # - sources_document_ids: cache list (kept additive; evidence is still via event_documents)
    if suggested:
        final_title = suggested.get("title") or document.title or "حدث جديد"
        final_description = suggested.get("description") or (document.content or "")[:500]
    else:
        final_title = title or document.title or "حدث جديد"
        final_description = (document.content or document.title or "")[:500]
    what_happened = (final_title if final_title != "حدث جديد" else (document.title or "")).strip()
    if not what_happened:
        what_happened = (document.content or "")[:200].strip()

    event = Event(
        title=final_title,
        description=final_description,
        category_id=category_id,
        trend_score=0.0,
        first_seen=document.published_at or datetime.utcnow(),
        last_updated=datetime.utcnow(),
        what_happened=what_happened or None,
        when_ts=document.published_at,
        sources_document_ids=[document.id] if document and document.id else [],
    )
    session.add(event)
    session.flush()

    lt = (link_type or "primary").strip().lower()
    link = EventDocument(
        event_id=event.id,
        document_id=document.id,
        relevance_score=1.0,
        link_type=lt,
        is_primary_evidence=(lt == "primary"),
        evidence_type="MANUAL",
        created_by=created_by,
    )
    session.add(link)

    if lt == "primary":
        event.primary_document_id = document.id
    _update_event_source_count(session, event.id)
    _update_event_geographic_locations(session, event.id)

    if auto_extract:
        _link_entities_from_document(session, event.id, document.id)

    return event


def link_document_to_event(
    session: Session,
    event: Event,
    document: Document,
    link_type: str,
    relevance: Optional[float],
    created_by: Optional[str],
) -> EventDocument:
    """
    يربط مستند بحدث.
    - إن كان الربط موجوداً: تحديث link_type / relevance
    - إن link_type=primary: يجعل document هو primary_document_id
    """
    existing = session.query(EventDocument).filter(
        EventDocument.event_id == event.id,
        EventDocument.document_id == document.id
    ).first()

    lt = (link_type or "supporting").strip().lower()

    if existing:
        existing.link_type = lt
        if relevance is not None:
            existing.relevance_score = float(relevance)
        existing.is_primary_evidence = (existing.link_type == "primary")
        existing.created_by = created_by or existing.created_by
        if existing.link_type == "primary":
            event.primary_document_id = document.id
            # Ensure only this link is marked as primary
            try:
                session.query(EventDocument).filter(
                    EventDocument.event_id == event.id,
                    EventDocument.document_id != document.id
                ).update({"is_primary_evidence": False})
            except Exception:
                # fallback: iterate and set
                others = session.query(EventDocument).filter(
                    EventDocument.event_id == event.id,
                    EventDocument.document_id != document.id
                ).all()
                for o in others:
                    o.is_primary_evidence = False
        _update_event_source_count(session, event.id)
        return existing

    link = EventDocument(
        event_id=event.id,
        document_id=document.id,
        relevance_score=float(relevance) if relevance is not None else 1.0,
        link_type=lt,
        is_primary_evidence=(lt == "primary"),
        evidence_type="MANUAL",
        created_by=created_by,
    )
    session.add(link)

    if lt == "primary":
        event.primary_document_id = document.id
        # unset any other primary flags for this event
        try:
            session.query(EventDocument).filter(
                EventDocument.event_id == event.id,
                EventDocument.document_id != document.id
            ).update({"is_primary_evidence": False})
        except Exception:
            others = session.query(EventDocument).filter(
                EventDocument.event_id == event.id,
                EventDocument.document_id != document.id
            ).all()
            for o in others:
                o.is_primary_evidence = False
    _update_event_source_count(session, event.id)
    _update_event_geographic_locations(session, event.id)
    return link


def unlink_document_from_event(session: Session, event: Event, document_id: str) -> bool:
    """يفك الربط، ويزيل primary_document_id إن كان هو نفس document_id."""
    link = session.query(EventDocument).filter(
        EventDocument.event_id == event.id,
        EventDocument.document_id == document_id
    ).first()
    if not link:
        return False
    session.delete(link)
    if event.primary_document_id == document_id:
        event.primary_document_id = None
    _update_event_source_count(session, event.id)
    _update_event_geographic_locations(session, event.id)
    return True


def get_event_documents(
    session: Session,
    event_id: str,
    limit: int = 50
) -> List[Dict[str, Any]]:
    """يرجع قائمة مستندات مرتبطة بالحدث مع بيانات الربط."""
    records = (
        session.query(Document, EventDocument)
        .join(EventDocument, EventDocument.document_id == Document.id)
        .filter(EventDocument.event_id == event_id)
        .order_by(EventDocument.relevance_score.desc())
        .limit(limit)
        .all()
    )
    results = []
    source_ids = set()
    for doc, link in records:
        results.append({
            "id": doc.id,
            "title": doc.title,
            "source": doc.source,
            "published_at": doc.published_at.isoformat() if doc.published_at else None,
            "source_url": doc.source_url,
            "link_type": link.link_type,
            "relevance_score": link.relevance_score,
            "created_by": link.created_by,
            "source_id": getattr(doc, "source_id", None),
        })
        if getattr(doc, "source_id", None):
            source_ids.add(doc.source_id)

    # Enrich with source name and trust_score from sources table
    source_map = {}
    if source_ids:
        for row in session.query(Source.id, Source.name, Source.trust_score).filter(
            Source.id.in_(source_ids)
        ).all():
            source_map[row.id] = {"source_name": row.name, "source_trust_score": float(row.trust_score or 0.0)}

    for r in results:
        sid = r.get("source_id")
        if sid and sid in source_map:
            r["source_name"] = source_map[sid]["source_name"]
            r["source_trust_score"] = source_map[sid]["source_trust_score"]
        else:
            r["source_name"] = None
            r["source_trust_score"] = None

    return results


def suggest_events_for_document(
    session: Session,
    document: Document,
    limit: int = 5
) -> List[Dict[str, Any]]:
    """
    اقتراح أحداث لمستند:
    - نافذة زمنية ±1 يوم
    - تشابه بسيط عبر تداخل tokens (MVP)
    - إذا AI_EVENT_LINKING_USE_AI: تُستدعى خطوة AI لترتيب النتائج وإضافة relevance و rationale
    """
    if not document:
        return []
    results = _suggest_events_for_document_heuristic(session, document, limit=limit)
    try:
        from configs.settings import settings
        if getattr(settings, "AI_EVENT_LINKING_USE_AI", False) and results:
            results = _rank_events_for_document_ai(document, results, limit=limit)
    except Exception as e:
        logger.debug("AI event linking skip: %s", e)
    return results


def _suggest_events_for_document_heuristic(
    session: Session,
    document: Document,
    limit: int = 5
) -> List[Dict[str, Any]]:
    """Heuristic-only: time window + token overlap."""
    published_at = document.published_at or datetime.utcnow()
    window_start = published_at - timedelta(days=1)
    window_end = published_at + timedelta(days=1)
    candidates = (
        session.query(Event)
        .join(EventDocument, EventDocument.event_id == Event.id)
        .join(Document, Document.id == EventDocument.document_id)
        .filter(Document.published_at >= window_start)
        .filter(Document.published_at <= window_end)
        .distinct()
        .all()
    )
    doc_text = f"{document.title or ''} {document.content or ''}".lower()
    doc_tokens = {token for token in _tokenize(doc_text) if len(token) > 2}
    scored = []
    for event in candidates:
        event_text = f"{event.title or ''} {event.description or ''}".lower()
        event_tokens = {token for token in _tokenize(event_text) if len(token) > 2}
        overlap = len(doc_tokens.intersection(event_tokens))
        scored.append((overlap, event))
    scored.sort(key=lambda item: item[0], reverse=True)
    return [
        {
            "id": event.id,
            "title": event.title,
            "description": event.description,
            "overlap_score": overlap,
        }
        for overlap, event in scored[:limit]
    ]


def _rank_events_for_document_ai(
    document: Document,
    candidates: List[Dict[str, Any]],
    limit: int = 5
) -> List[Dict[str, Any]]:
    """Use AI to rank candidates and add relevance + rationale. Returns same structure with extra keys."""
    if not candidates:
        return []
    try:
        from pydantic import BaseModel, Field
        from core.ai import get_ai_cfg
        from core.ai.client import AIClient, AIError
        from configs.settings import settings

        class EventRankItem(BaseModel):
            event_id: str
            relevance: float = Field(0.5, ge=0.0, le=1.0)
            rationale: str = ""

        class EventRankOutput(BaseModel):
            rankings: List[EventRankItem] = Field(default_factory=list)

        doc_snippet = ((document.title or "") + "\n" + (document.content or "")[:2000]).strip()
        events_text = "\n".join(
            f"- id: {c.get('id')} | {c.get('title') or ''}"
            for c in candidates[:15]
        )
        cfg = get_ai_cfg(settings)
        client = AIClient(cfg)
        system = (
            "أنت مساعد لربط المستندات بالأحداث. أعد JSON فقط.\n"
            "البنية: {\"rankings\": [{\"event_id\": \"<id>\", \"relevance\": 0.0-1.0, \"rationale\": \"سبب قصير بالعربية\"}, ...]}\n"
            "رتب الأحداث من الأكثر صلة بالمستند إلى الأقل. relevance=درجة الصلة، rationale=سبب واحد قصير."
        )
        user = f"المستند:\n{doc_snippet[:2500]}\n\nالأحداث المرشحة:\n{events_text}\n\nأعد ترتيب الأحداث مع relevance و rationale."
        out = client.generate_json(system=system, user=user, out_model=EventRankOutput)
        id_to_candidate = {str(c.get("id")): c for c in candidates}
        result = []
        for item in (out.rankings or [])[:limit]:
            c = id_to_candidate.get(str(item.event_id))
            if not c:
                continue
            c = dict(c)
            c["relevance"] = item.relevance
            c["rationale"] = (item.rationale or "").strip()
            result.append(c)
        if result:
            return result
    except (AIError, Exception) as e:
        logger.debug("AI rank events failed: %s", e)
    return candidates[:limit]


def _tokenize(text: str) -> List[str]:
    if not text:
        return []
    tokens = []
    current = []
    for char in text:
        if char.isalnum():
            current.append(char)
        else:
            if current:
                tokens.append("".join(current))
                current = []
    if current:
        tokens.append("".join(current))
    return tokens


def recompute_evidence_for_event(session: Session, event_id: str) -> int:
    """
    Recompute relevance_score (and auxiliary scores) for all EventDocument links of an event.
    Rules (MVP):
      - base by link_type: primary=1.0, supporting=0.7, context=0.5, duplicate=0.3
      - temporal boost: +0.1 if same-day as event.first_seen, +0.05 if within 1 day
      - entity match boost: +0.1 if shares any entity with primary document
      - cap final score to 1.0

    Returns number of links updated.
    """
    event = session.query(Event).filter(Event.id == event_id).first()
    if not event:
        return 0

    primary_doc_id = event.primary_document_id
    primary_entity_ids = set()
    if primary_doc_id:
        try:
            primary_entities = (
                session.query(Entity.id)
                .filter(Entity.document_id == primary_doc_id)
                .all()
            )
            primary_entity_ids = {e[0] for e in primary_entities}
        except Exception:
            primary_entity_ids = set()

    links = session.query(EventDocument).filter(EventDocument.event_id == event_id).all()
    updated = 0
    for link in links:
        try:
            base_map = {
                'primary': 1.0,
                'supporting': 0.7,
                'context': 0.5,
                'duplicate': 0.3
            }
            base = base_map.get((link.link_type or '').lower(), 1.0)

            temporal = 0.0
            try:
                doc_pub = link.document.published_at
                evt_first = event.first_seen
                if doc_pub and evt_first:
                    delta_days = abs((doc_pub.date() - evt_first.date()).days)
                    if delta_days == 0:
                        temporal = 0.1
                    elif delta_days <= 1:
                        temporal = 0.05
            except Exception:
                temporal = 0.0

            entity_match = 0.0
            try:
                if primary_entity_ids:
                    doc_entity_ids = {e.id for e in (link.document.entities or [])}
                    if doc_entity_ids & primary_entity_ids:
                        entity_match = 0.1
            except Exception:
                entity_match = 0.0

            score = base + temporal + entity_match
            if score > 1.0:
                score = 1.0

            # update fields
            link.relevance_score = float(score)
            link.temporal_score = float(temporal)
            link.entity_match_score = float(entity_match)
            link.overall_score = float(score)
            updated += 1
        except Exception:
            logger.exception("Failed to recompute score for link %s", getattr(link, 'id', 'unknown'))
            continue

    # flush changes (caller may commit)
    try:
        session.flush()
    except Exception:
        session.rollback()

    return updated
