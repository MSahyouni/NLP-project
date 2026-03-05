"""
P1-1: Hypothesis Tracking Routes

Additive endpoints for structured hypotheses per event:
- GET  /api/v1/events/{event_id}/hypotheses
- POST /api/v1/events/{event_id}/hypotheses
- POST /api/v1/hypotheses/{hypothesis_id}/evidence
- PATCH /api/v1/hypotheses/{hypothesis_id}
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from api.auth.deps import get_current_user
from configs.settings import settings
from core.auth.audit import get_audit_logger
from core.logging_config import get_logger
from core.storage.database import (
    Event,
    Hypothesis,
    HypothesisEvidence,
    get_database_engine,
    get_session_factory,
)

logger = get_logger(__name__)

router = APIRouter(prefix="/api/v1", tags=["Hypotheses"])


class HypothesisCreateRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=500)
    description: Optional[str] = None
    confidence: Optional[int] = Field(None, ge=0, le=100)


class HypothesisUpdateRequest(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=500)
    description: Optional[str] = None
    status: Optional[str] = Field(None, description="open|accepted|rejected")
    confidence: Optional[int] = Field(None, ge=0, le=100)


class HypothesisEvidenceCreateRequest(BaseModel):
    document_id: Optional[str] = None
    stance: str = Field("support", description="support|contradict|neutral")
    note: Optional[str] = None


class HypothesisEvidenceResponse(BaseModel):
    id: str
    hypothesis_id: str
    document_id: Optional[str] = None
    stance: str
    note: Optional[str] = None
    created_by: Optional[str] = None
    created_at: str


class HypothesisResponse(BaseModel):
    id: str
    event_id: str
    title: str
    description: Optional[str] = None
    status: str
    confidence: Optional[int] = None
    created_by: Optional[str] = None
    created_at: str
    updated_at: str
    evidence: List[HypothesisEvidenceResponse] = []


def _validate_status(status: Optional[str]) -> Optional[str]:
    if status is None:
        return None
    s = str(status).strip().lower()
    if s not in {"open", "accepted", "rejected"}:
        raise HTTPException(status_code=400, detail="status غير صحيح (open|accepted|rejected)")
    return s


def _validate_stance(stance: str) -> str:
    s = str(stance or "").strip().lower()
    if s not in {"support", "contradict", "neutral"}:
        raise HTTPException(status_code=400, detail="stance غير صحيح (support|contradict|neutral)")
    return s


@router.get("/events/{event_id}/hypotheses", response_model=List[HypothesisResponse])
async def list_hypotheses(
    event_id: str,
    current_user: dict = Depends(get_current_user),
):
    """List hypotheses for an event."""
    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()
    try:
        evt = session.query(Event).filter(Event.id == event_id).first()
        if not evt:
            raise HTTPException(status_code=404, detail="الحدث غير موجود")

        hyps = (
            session.query(Hypothesis)
            .filter(Hypothesis.event_id == event_id)
            .order_by(Hypothesis.created_at.desc())
            .all()
        )
        out: List[HypothesisResponse] = []
        for h in hyps:
            ev_rows = (
                session.query(HypothesisEvidence)
                .filter(HypothesisEvidence.hypothesis_id == h.id)
                .order_by(HypothesisEvidence.created_at.desc())
                .limit(50)
                .all()
            )
            out.append(
                HypothesisResponse(
                    id=h.id,
                    event_id=h.event_id,
                    title=h.title,
                    description=h.description,
                    status=h.status,
                    confidence=h.confidence,
                    created_by=h.created_by,
                    created_at=h.created_at.isoformat() if h.created_at else "",
                    updated_at=h.updated_at.isoformat() if h.updated_at else "",
                    evidence=[
                        HypothesisEvidenceResponse(
                            id=e.id,
                            hypothesis_id=e.hypothesis_id,
                            document_id=e.document_id,
                            stance=e.stance,
                            note=e.note,
                            created_by=e.created_by,
                            created_at=e.created_at.isoformat() if e.created_at else "",
                        )
                        for e in ev_rows
                    ],
                )
            )
        return out
    finally:
        session.close()


@router.post("/events/{event_id}/hypotheses", response_model=HypothesisResponse)
async def create_hypothesis(
    event_id: str,
    body: HypothesisCreateRequest,
    current_user: dict = Depends(get_current_user),
):
    """Create a hypothesis for an event."""
    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()
    try:
        evt = session.query(Event).filter(Event.id == event_id).first()
        if not evt:
            raise HTTPException(status_code=404, detail="الحدث غير موجود")

        h = Hypothesis(
            event_id=event_id,
            title=body.title.strip(),
            description=body.description,
            status="open",
            confidence=body.confidence,
            created_by=current_user.get("sub", "unknown"),
        )
        session.add(h)
        session.commit()
        session.refresh(h)

        # Audit log
        try:
            get_audit_logger().log(
                user_id=current_user.get("sub"),
                username=current_user.get("sub"),
                action="hypothesis.create",
                resource_type="hypothesis",
                resource_id=h.id,
                details={"event_id": event_id},
            )
        except Exception as exc:
            logger.warning("Failed to audit hypothesis.create: %s", exc)

        return HypothesisResponse(
            id=h.id,
            event_id=h.event_id,
            title=h.title,
            description=h.description,
            status=h.status,
            confidence=h.confidence,
            created_by=h.created_by,
            created_at=h.created_at.isoformat() if h.created_at else "",
            updated_at=h.updated_at.isoformat() if h.updated_at else "",
            evidence=[],
        )
    except HTTPException:
        session.rollback()
        raise
    except Exception as exc:
        session.rollback()
        logger.error("Create hypothesis failed: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail="فشل إنشاء hypothesis") from exc
    finally:
        session.close()


@router.patch("/hypotheses/{hypothesis_id}", response_model=HypothesisResponse)
async def update_hypothesis(
    hypothesis_id: str,
    body: HypothesisUpdateRequest,
    current_user: dict = Depends(get_current_user),
):
    """Update hypothesis fields (status/confidence/title/description)."""
    new_status = _validate_status(body.status)
    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()
    try:
        h = session.query(Hypothesis).filter(Hypothesis.id == hypothesis_id).first()
        if not h:
            raise HTTPException(status_code=404, detail="hypothesis غير موجود")

        before = {"status": h.status, "confidence": h.confidence, "title": h.title}
        if body.title is not None:
            h.title = body.title.strip()
        if body.description is not None:
            h.description = body.description
        if new_status is not None:
            h.status = new_status
        if body.confidence is not None:
            h.confidence = int(body.confidence)
        h.updated_at = datetime.utcnow()

        session.commit()
        session.refresh(h)

        # Audit log
        try:
            get_audit_logger().log(
                user_id=current_user.get("sub"),
                username=current_user.get("sub"),
                action="hypothesis.update",
                resource_type="hypothesis",
                resource_id=h.id,
                details={"before": before, "after": {"status": h.status, "confidence": h.confidence, "title": h.title}},
            )
        except Exception as exc:
            logger.warning("Failed to audit hypothesis.update: %s", exc)

        ev_rows = (
            session.query(HypothesisEvidence)
            .filter(HypothesisEvidence.hypothesis_id == h.id)
            .order_by(HypothesisEvidence.created_at.desc())
            .limit(50)
            .all()
        )
        return HypothesisResponse(
            id=h.id,
            event_id=h.event_id,
            title=h.title,
            description=h.description,
            status=h.status,
            confidence=h.confidence,
            created_by=h.created_by,
            created_at=h.created_at.isoformat() if h.created_at else "",
            updated_at=h.updated_at.isoformat() if h.updated_at else "",
            evidence=[
                HypothesisEvidenceResponse(
                    id=e.id,
                    hypothesis_id=e.hypothesis_id,
                    document_id=e.document_id,
                    stance=e.stance,
                    note=e.note,
                    created_by=e.created_by,
                    created_at=e.created_at.isoformat() if e.created_at else "",
                )
                for e in ev_rows
            ],
        )
    except HTTPException:
        session.rollback()
        raise
    except Exception as exc:
        session.rollback()
        logger.error("Update hypothesis failed: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail="فشل تحديث hypothesis") from exc
    finally:
        session.close()


@router.post("/hypotheses/{hypothesis_id}/evidence", response_model=HypothesisEvidenceResponse)
async def add_hypothesis_evidence(
    hypothesis_id: str,
    body: HypothesisEvidenceCreateRequest,
    current_user: dict = Depends(get_current_user),
):
    """Attach evidence (document) to hypothesis with stance."""
    stance = _validate_stance(body.stance)
    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()
    try:
        h = session.query(Hypothesis).filter(Hypothesis.id == hypothesis_id).first()
        if not h:
            raise HTTPException(status_code=404, detail="hypothesis غير موجود")

        ev = HypothesisEvidence(
            hypothesis_id=hypothesis_id,
            document_id=body.document_id,
            stance=stance,
            note=body.note,
            created_by=current_user.get("sub", "unknown"),
        )
        session.add(ev)
        session.commit()
        session.refresh(ev)

        try:
            get_audit_logger().log(
                user_id=current_user.get("sub"),
                username=current_user.get("sub"),
                action="hypothesis.evidence.add",
                resource_type="hypothesis",
                resource_id=hypothesis_id,
                details={"evidence_id": ev.id, "document_id": ev.document_id, "stance": ev.stance},
            )
        except Exception as exc:
            logger.warning("Failed to audit hypothesis.evidence.add: %s", exc)

        return HypothesisEvidenceResponse(
            id=ev.id,
            hypothesis_id=ev.hypothesis_id,
            document_id=ev.document_id,
            stance=ev.stance,
            note=ev.note,
            created_by=ev.created_by,
            created_at=ev.created_at.isoformat() if ev.created_at else "",
        )
    except HTTPException:
        session.rollback()
        raise
    except Exception as exc:
        session.rollback()
        logger.error("Add hypothesis evidence failed: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail="فشل إضافة evidence") from exc
    finally:
        session.close()

