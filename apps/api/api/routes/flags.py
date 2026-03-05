"""
P2: Content Flags routes (deception/propaganda/narrative).
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from api.auth.deps import get_current_user
from configs.settings import settings
from core.auth.audit import get_audit_logger
from core.logging_config import get_logger
from core.storage.database import ContentFlag, get_database_engine, get_session_factory

logger = get_logger(__name__)

router = APIRouter(prefix="/api/flags", tags=["Flags"])


class FlagCreateRequest(BaseModel):
    object_type: str = Field(..., description="document|event|source")
    object_id: str
    flag_type: str = Field(..., description="propaganda|deception|misinfo|narrative|other")
    severity: int = Field(3, ge=1, le=5)
    rationale_text: Optional[str] = None
    evidence_json: Dict[str, Any] = Field(default_factory=dict)


class FlagUpdateRequest(BaseModel):
    status: Optional[str] = Field(None, description="open|confirmed|dismissed")
    severity: Optional[int] = Field(None, ge=1, le=5)
    rationale_text: Optional[str] = None
    evidence_json: Optional[Dict[str, Any]] = None


class FlagResponse(BaseModel):
    id: str
    object_type: str
    object_id: str
    flag_type: str
    severity: int
    status: str
    rationale_text: Optional[str] = None
    evidence_json: Dict[str, Any]
    created_by: Optional[str] = None
    created_at: str


def _validate_flag(req: FlagCreateRequest) -> None:
    if req.object_type not in {"document", "event", "source"}:
        raise HTTPException(status_code=400, detail="object_type غير صحيح (document|event|source)")
    if req.flag_type not in {"propaganda", "deception", "misinfo", "narrative", "other"}:
        raise HTTPException(status_code=400, detail="flag_type غير صحيح (propaganda|deception|misinfo|narrative|other)")


@router.post("", response_model=FlagResponse)
async def create_flag(
    body: FlagCreateRequest,
    current_user: dict = Depends(get_current_user),
):
    _validate_flag(body)
    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()
    try:
        f = ContentFlag(
            object_type=body.object_type,
            object_id=body.object_id,
            flag_type=body.flag_type,
            severity=int(body.severity),
            status="open",
            rationale_text=body.rationale_text,
            evidence_json=body.evidence_json or {},
            created_by=current_user.get("sub", "unknown"),
        )
        session.add(f)
        session.commit()
        session.refresh(f)

        try:
            get_audit_logger().log(
                user_id=current_user.get("sub"),
                username=current_user.get("sub"),
                action="flag.create",
                resource_type="flag",
                resource_id=f.id,
                details={"object_type": f.object_type, "object_id": f.object_id, "flag_type": f.flag_type},
            )
        except Exception as exc:
            logger.warning("Failed to audit flag.create: %s", exc)

        return FlagResponse(
            id=f.id,
            object_type=f.object_type,
            object_id=f.object_id,
            flag_type=f.flag_type,
            severity=int(f.severity),
            status=f.status,
            rationale_text=f.rationale_text,
            evidence_json=f.evidence_json if isinstance(f.evidence_json, dict) else {},
            created_by=f.created_by,
            created_at=f.created_at.isoformat() if f.created_at else "",
        )
    except HTTPException:
        session.rollback()
        raise
    except Exception as exc:
        session.rollback()
        logger.error("Create flag failed: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail="فشل إنشاء flag") from exc
    finally:
        session.close()


@router.get("", response_model=List[FlagResponse])
async def list_flags(
    object_type: Optional[str] = Query(None),
    object_id: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    limit: int = Query(200, ge=1, le=1000),
    current_user: dict = Depends(get_current_user),
):
    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()
    try:
        q = session.query(ContentFlag)
        if object_type:
            q = q.filter(ContentFlag.object_type == object_type)
        if object_id:
            q = q.filter(ContentFlag.object_id == object_id)
        if status:
            q = q.filter(ContentFlag.status == status)
        items = q.order_by(ContentFlag.created_at.desc()).limit(limit).all()
        return [
            FlagResponse(
                id=f.id,
                object_type=f.object_type,
                object_id=f.object_id,
                flag_type=f.flag_type,
                severity=int(f.severity),
                status=f.status,
                rationale_text=f.rationale_text,
                evidence_json=f.evidence_json if isinstance(f.evidence_json, dict) else {},
                created_by=f.created_by,
                created_at=f.created_at.isoformat() if f.created_at else "",
            )
            for f in items
        ]
    finally:
        session.close()


@router.patch("/{flag_id}", response_model=FlagResponse)
async def update_flag(
    flag_id: str,
    body: FlagUpdateRequest,
    current_user: dict = Depends(get_current_user),
):
    if body.status is not None and body.status not in {"open", "confirmed", "dismissed"}:
        raise HTTPException(status_code=400, detail="status غير صحيح (open|confirmed|dismissed)")

    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()
    try:
        f = session.query(ContentFlag).filter(ContentFlag.id == flag_id).first()
        if not f:
            raise HTTPException(status_code=404, detail="flag غير موجود")

        before = {"status": f.status, "severity": f.severity}
        if body.status is not None:
            f.status = body.status
        if body.severity is not None:
            f.severity = int(body.severity)
        if body.rationale_text is not None:
            f.rationale_text = body.rationale_text
        if body.evidence_json is not None:
            f.evidence_json = body.evidence_json

        session.commit()
        session.refresh(f)

        try:
            get_audit_logger().log(
                user_id=current_user.get("sub"),
                username=current_user.get("sub"),
                action="flag.update",
                resource_type="flag",
                resource_id=f.id,
                details={"before": before, "after": {"status": f.status, "severity": f.severity}},
            )
        except Exception as exc:
            logger.warning("Failed to audit flag.update: %s", exc)

        return FlagResponse(
            id=f.id,
            object_type=f.object_type,
            object_id=f.object_id,
            flag_type=f.flag_type,
            severity=int(f.severity),
            status=f.status,
            rationale_text=f.rationale_text,
            evidence_json=f.evidence_json if isinstance(f.evidence_json, dict) else {},
            created_by=f.created_by,
            created_at=f.created_at.isoformat() if f.created_at else "",
        )
    except HTTPException:
        session.rollback()
        raise
    except Exception as exc:
        session.rollback()
        logger.error("Update flag failed: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail="فشل تحديث flag") from exc
    finally:
        session.close()


@router.delete("/{flag_id}")
async def delete_flag(
    flag_id: str,
    current_user: dict = Depends(get_current_user),
):
    """Delete a flag."""
    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()
    try:
        f = session.query(ContentFlag).filter(ContentFlag.id == flag_id).first()
        if not f:
            raise HTTPException(status_code=404, detail="flag غير موجود")
        session.delete(f)
        session.commit()
        return {"deleted": True, "id": flag_id}
    except HTTPException:
        session.rollback()
        raise
    except Exception as exc:
        session.rollback()
        logger.error("Delete flag failed: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail="فشل حذف flag") from exc
    finally:
        session.close()

