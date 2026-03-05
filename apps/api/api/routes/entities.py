"""
Entities Routes (P0-1)

هدف هذه المسارات:
- استخراج كيانات من مستند (rule-based حالياً) وتخزين mentions
- قراءة/بحث الكيانات
- دمج كيانات (resolution) بشكل حتمي وقابل للتتبع

ملاحظة: لا نكسر أي endpoints حالية؛ هذه إضافة جديدة تحت /api/entities.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from api.auth.deps import get_current_user
from configs.settings import settings
from core.logging_config import get_logger
from core.entities.entity_extraction_service import extract_mentions
from core.entities.entity_resolution_service import merge_entities, suggest_duplicates
from core.storage.database import (
    Document,
    CanonicalEntity,
    CanonicalEntityMention,
    get_database_engine,
    get_session_factory,
)

logger = get_logger(__name__)

router = APIRouter(prefix="/api/entities", tags=["Entities"])


class EntityResponse(BaseModel):
    """Canonical entity profile."""

    id: str
    type: Optional[str] = Field(None, description="person|org|location")
    canonical_name: Optional[str] = None
    aliases: List[str] = []
    confidence: float
    created_at: Optional[str] = None


class EntityMentionResponse(BaseModel):
    """Entity mention داخل مستند."""

    id: str
    canonical_entity_id: str
    document_id: str
    span_text: str
    start_offset: int
    end_offset: int
    confidence: float
    created_at: Optional[str] = None


class EntityMentionWithEntityResponse(BaseModel):
    """Mention مع بيانات الكيان canonical (للواجهة)."""

    id: str
    canonical_entity_id: str
    document_id: str
    span_text: str
    start_offset: int
    end_offset: int
    confidence: float
    created_at: Optional[str] = None
    entity: EntityResponse


class ExtractEntitiesResponse(BaseModel):
    """نتيجة استخراج كيانات من مستند."""

    document_id: str
    created_entities: int
    created_mentions: int
    entities: List[EntityResponse]


class MergeEntitiesRequest(BaseModel):
    """طلب دمج كيانين."""

    primary_id: str = Field(..., description="ID الكيان الذي سيبقى بعد الدمج")
    secondary_id: str = Field(..., description="ID الكيان الذي سيتم دمجه وحذفه")
    reason: Optional[str] = Field(None, description="سبب الدمج (اختياري)")


class DuplicateSuggestion(BaseModel):
    entity_type: str
    a: Dict[str, Any]
    b: Dict[str, Any]
    similarity: float


class EntityStatsResponse(BaseModel):
    canonical_entities: int
    mentions: int
    last_entity_created_at: Optional[str] = None
    last_mention_created_at: Optional[str] = None


@router.post(
    "/extract",
    response_model=ExtractEntitiesResponse,
)
async def extract_entities_from_document(
    document_id: str = Query(..., description="معرف المستند المراد استخراج الكيانات منه"),
    max_mentions: int = Query(50, ge=1, le=200, description="حد أقصى للـ mentions المستخرجة"),
    current_user: dict = Depends(get_current_user),
):
    """
    Extract + store entity mentions for a document.

    - **Deterministic**: rule-based extractor (P0). AI hooks later.
    - Stores canonical entities in `canonical_entities` and mentions in `entity_mentions`.
    """
    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()

    created_entities = 0
    created_mentions = 0
    created_entity_objs: List[CanonicalEntity] = []

    try:
        doc = session.query(Document).filter(Document.id == document_id).first()
        if not doc:
            raise HTTPException(status_code=404, detail="المستند غير موجود")

        mentions = extract_mentions(doc.content or "", max_mentions=max_mentions)
        if not mentions:
            return ExtractEntitiesResponse(
                document_id=document_id,
                created_entities=0,
                created_mentions=0,
                entities=[],
            )

        for m in mentions:
            # Upsert canonical entity (simple exact match on type+canonical_name)
            entity = (
                session.query(CanonicalEntity)
                .filter(CanonicalEntity.entity_type == m.entity_type)
                .filter(CanonicalEntity.canonical_name == m.canonical_name)
                .first()
            )
            if not entity:
                entity = CanonicalEntity(
                    entity_type=m.entity_type,
                    canonical_name=m.canonical_name,
                    aliases=[m.canonical_name],
                    confidence=float(m.confidence),
                    meta_data={
                        "created_by": current_user.get("sub", "unknown"),
                        "source": "extract_v1",
                    },
                )
                session.add(entity)
                session.flush()
                created_entities += 1
                created_entity_objs.append(entity)

            # avoid duplicate mention entries
            exists = (
                session.query(CanonicalEntityMention)
                .filter(CanonicalEntityMention.canonical_entity_id == entity.id)
                .filter(CanonicalEntityMention.document_id == document_id)
                .filter(CanonicalEntityMention.start_offset == m.start_offset)
                .filter(CanonicalEntityMention.end_offset == m.end_offset)
                .first()
            )
            if exists:
                continue

            mention_row = CanonicalEntityMention(
                canonical_entity_id=entity.id,
                document_id=document_id,
                span_text=m.span_text,
                start_offset=m.start_offset,
                end_offset=m.end_offset,
                confidence=float(m.confidence),
            )
            session.add(mention_row)
            created_mentions += 1

        session.commit()

        # Build response from all entities touched (created + matched)
        # Keep it small: return entities we created in this run.
        entities_resp = [
            EntityResponse(
                id=e.id,
                type=getattr(e, "entity_type", None),
                canonical_name=e.canonical_name,
                aliases=list(e.aliases or []),
                confidence=float(e.confidence),
                created_at=e.created_at.isoformat() if e.created_at else None,
            )
            for e in created_entity_objs
        ]

        return ExtractEntitiesResponse(
            document_id=document_id,
            created_entities=created_entities,
            created_mentions=created_mentions,
            entities=entities_resp,
        )
    except HTTPException:
        session.rollback()
        raise
    except Exception as exc:
        session.rollback()
        logger.error("Entity extraction failed: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail="فشل استخراج الكيانات") from exc
    finally:
        session.close()


@router.get("/stats", response_model=EntityStatsResponse)
async def get_entity_stats(
    current_user: dict = Depends(get_current_user),
):
    """Lightweight stats for UI (leadership-friendly)."""
    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()
    try:
        entities_count = int(session.query(CanonicalEntity).count())
        mentions_count = int(session.query(CanonicalEntityMention).count())

        last_ent = (
            session.query(CanonicalEntity.created_at)
            .order_by(CanonicalEntity.created_at.desc())
            .limit(1)
            .first()
        )
        last_mention = (
            session.query(CanonicalEntityMention.created_at)
            .order_by(CanonicalEntityMention.created_at.desc())
            .limit(1)
            .first()
        )

        last_ent_ts = last_ent[0] if last_ent else None
        last_m_ts = last_mention[0] if last_mention else None

        return EntityStatsResponse(
            canonical_entities=entities_count,
            mentions=mentions_count,
            last_entity_created_at=last_ent_ts.isoformat() if last_ent_ts else None,
            last_mention_created_at=last_m_ts.isoformat() if last_m_ts else None,
        )
    finally:
        session.close()


@router.get("/search", response_model=List[EntityResponse])
async def search_entities(
    q: str = Query(..., min_length=1, max_length=200, description="نص البحث (اسم/alias)"),
    limit: int = Query(20, ge=1, le=100),
    current_user: dict = Depends(get_current_user),
):
    """
    Search entities by canonical name (and best-effort alias match).
    """
    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()
    try:
        term = f"%{q}%"
        # basic search in canonical_name
        results = (
            session.query(CanonicalEntity)
            .filter(CanonicalEntity.canonical_name.ilike(term))
            .order_by(CanonicalEntity.created_at.desc())
            .limit(limit * 3)
            .all()
        )
        # best-effort alias filtering in Python
        filtered: List[CanonicalEntity] = []
        ql = q.strip().lower()
        for e in results:
            aliases = [str(x).lower() for x in (e.aliases or [])]
            if ql in (e.canonical_name or "").lower():
                filtered.append(e)
            elif any(ql in a for a in aliases):
                filtered.append(e)
            if len(filtered) >= limit:
                break

        return [
            EntityResponse(
                id=e.id,
                type=getattr(e, "entity_type", None),
                canonical_name=e.canonical_name,
                aliases=list(e.aliases or []),
                confidence=float(e.confidence),
                created_at=e.created_at.isoformat() if e.created_at else None,
            )
            for e in filtered
        ]
    finally:
        session.close()


@router.get("/mentions", response_model=List[EntityMentionWithEntityResponse])
async def list_entity_mentions(
    document_id: Optional[str] = Query(None, description="فلترة حسب document_id"),
    canonical_entity_id: Optional[str] = Query(None, description="فلترة حسب canonical_entity_id"),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    current_user: dict = Depends(get_current_user),
):
    """
    List entity mentions (P0-1 helper).

    Intended for UI:
    - show extracted entities for a document
    - show evidence spans with offsets
    """
    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()
    try:
        q = (
            session.query(CanonicalEntityMention, CanonicalEntity)
            .join(CanonicalEntity, CanonicalEntity.id == CanonicalEntityMention.canonical_entity_id)
        )
        if document_id:
            q = q.filter(CanonicalEntityMention.document_id == document_id)
        if canonical_entity_id:
            q = q.filter(CanonicalEntityMention.canonical_entity_id == canonical_entity_id)

        rows = (
            q.order_by(CanonicalEntityMention.created_at.desc())
            .offset(offset)
            .limit(limit)
            .all()
        )

        out: List[EntityMentionWithEntityResponse] = []
        for mention, ent in rows:
            out.append(
                EntityMentionWithEntityResponse(
                    id=mention.id,
                    canonical_entity_id=mention.canonical_entity_id,
                    document_id=mention.document_id,
                    span_text=mention.span_text,
                    start_offset=int(mention.start_offset),
                    end_offset=int(mention.end_offset),
                    confidence=float(mention.confidence),
                    created_at=mention.created_at.isoformat() if mention.created_at else None,
                    entity=EntityResponse(
                        id=ent.id,
                        type=getattr(ent, "entity_type", None),
                        canonical_name=ent.canonical_name,
                        aliases=list(ent.aliases or []),
                        confidence=float(ent.confidence),
                        created_at=ent.created_at.isoformat() if ent.created_at else None,
                    ),
                )
            )
        return out
    except Exception as exc:
        logger.error("List mentions failed: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail="فشل جلب mentions") from exc
    finally:
        session.close()


@router.post("/merge", response_model=EntityResponse)
async def merge_entities_endpoint(
    body: MergeEntitiesRequest,
    current_user: dict = Depends(get_current_user),
):
    """
    Merge two entities (deterministic resolution).
    """
    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()
    try:
        primary, _secondary = merge_entities(
            session,
            primary_id=body.primary_id,
            secondary_id=body.secondary_id,
            reason=body.reason,
        )
        session.commit()
        return EntityResponse(
            id=primary.id,
            type=getattr(primary, "entity_type", None),
            canonical_name=primary.canonical_name,
            aliases=list(primary.aliases or []),
            confidence=float(primary.confidence),
            created_at=primary.created_at.isoformat() if primary.created_at else None,
        )
    except ValueError as e:
        session.rollback()
        raise HTTPException(status_code=400, detail=str(e)) from e
    except Exception as exc:
        session.rollback()
        logger.error("Entity merge failed: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail="فشل دمج الكيانات") from exc
    finally:
        session.close()


@router.get("/suggest-duplicates", response_model=List[DuplicateSuggestion])
async def suggest_entity_duplicates(
    limit: int = Query(20, ge=1, le=100),
    min_similarity: float = Query(0.85, ge=0.5, le=1.0),
    current_user: dict = Depends(get_current_user),
):
    """
    Suggest possible duplicate entities.

    (Helper endpoint for UI; deterministic and local.)
    """
    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()
    try:
        suggestions = suggest_duplicates(session, limit=limit, min_similarity=min_similarity)
        return [DuplicateSuggestion(**s) for s in suggestions]
    finally:
        session.close()


@router.get("/{entity_id}", response_model=EntityResponse)
async def get_entity(
    entity_id: str,
    current_user: dict = Depends(get_current_user),
):
    """Get entity by ID (canonical profile)."""
    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()
    try:
        ent = session.query(CanonicalEntity).filter(CanonicalEntity.id == entity_id).first()
        if not ent:
            raise HTTPException(status_code=404, detail="الكيان غير موجود")
        return EntityResponse(
            id=ent.id,
            type=getattr(ent, "entity_type", None),
            canonical_name=ent.canonical_name,
            aliases=list(ent.aliases or []),
            confidence=float(ent.confidence),
            created_at=ent.created_at.isoformat() if ent.created_at else None,
        )
    finally:
        session.close()

