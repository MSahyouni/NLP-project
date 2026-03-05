"""
Indicators & Warnings Routes (P0-4)

Endpoints:
- POST /api/indicators            create/update indicator
- GET  /api/indicators            list indicators
- POST /api/indicators/run        run engine over last N hours
- GET  /api/indicators/hits       list hits since timestamp
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from api.auth.deps import get_current_user
from configs.settings import settings
from core.indicators.rule_engine import run_indicators
from core.logging_config import get_logger
from core.storage.database import (
    Indicator,
    IndicatorHit,
    get_database_engine,
    get_session_factory,
)

logger = get_logger(__name__)

router = APIRouter(prefix="/api/indicators", tags=["Indicators"])


class IndicatorUpsertRequest(BaseModel):
    id: Optional[str] = Field(None, description="إذا أُرسل يتم التحديث، وإلا يتم الإنشاء")
    name: str = Field(..., min_length=1, max_length=200)
    description: Optional[str] = None
    severity: int = Field(3, ge=1, le=5)
    rule_json: Dict[str, Any] = Field(default_factory=dict)
    time_window_hours: int = Field(24, ge=1, le=720)
    is_enabled: bool = True


class IndicatorResponse(BaseModel):
    id: str
    name: str
    description: Optional[str] = None
    severity: int
    rule_json: Dict[str, Any]
    time_window_hours: int
    is_enabled: bool
    created_at: Optional[str] = None


class RunIndicatorsResponse(BaseModel):
    indicators: int
    documents: int
    hits_created: int
    since: str


class IndicatorHitResponse(BaseModel):
    id: str
    indicator_id: str
    event_id: Optional[str] = None
    document_id: Optional[str] = None
    hit_time: str
    evidence_json: Dict[str, Any]
    created_at: str


@router.post("", response_model=IndicatorResponse)
async def upsert_indicator(
    body: IndicatorUpsertRequest,
    current_user: dict = Depends(get_current_user),
):
    """Create or update an indicator definition."""
    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()
    try:
        ind: Optional[Indicator] = None
        if body.id:
            ind = session.query(Indicator).filter(Indicator.id == body.id).first()
            if not ind:
                raise HTTPException(status_code=404, detail="Indicator غير موجود")

        if not ind:
            ind = Indicator(
                name=body.name.strip(),
                description=body.description,
                severity=int(body.severity),
                rule_json=body.rule_json or {},
                time_window_hours=int(body.time_window_hours),
                is_enabled=bool(body.is_enabled),
            )
            session.add(ind)
            session.flush()
        else:
            ind.name = body.name.strip()
            ind.description = body.description
            ind.severity = int(body.severity)
            ind.rule_json = body.rule_json or {}
            ind.time_window_hours = int(body.time_window_hours)
            ind.is_enabled = bool(body.is_enabled)

        session.commit()
        session.refresh(ind)

        return IndicatorResponse(
            id=ind.id,
            name=ind.name,
            description=ind.description,
            severity=int(ind.severity),
            rule_json=ind.rule_json if isinstance(ind.rule_json, dict) else {},
            time_window_hours=int(ind.time_window_hours),
            is_enabled=bool(ind.is_enabled),
            created_at=ind.created_at.isoformat() if ind.created_at else None,
        )
    except HTTPException:
        session.rollback()
        raise
    except Exception as exc:
        session.rollback()
        logger.error("Upsert indicator failed: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail="فشل حفظ indicator") from exc
    finally:
        session.close()


@router.get("", response_model=List[IndicatorResponse])
async def list_indicators(
    enabled_only: bool = Query(False),
    current_user: dict = Depends(get_current_user),
):
    """List indicators."""
    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()
    try:
        q = session.query(Indicator)
        if enabled_only:
            q = q.filter(Indicator.is_enabled == True)  # noqa: E712
        items = q.order_by(Indicator.created_at.desc()).limit(200).all()
        return [
            IndicatorResponse(
                id=i.id,
                name=i.name,
                description=i.description,
                severity=int(i.severity),
                rule_json=i.rule_json if isinstance(i.rule_json, dict) else {},
                time_window_hours=int(i.time_window_hours),
                is_enabled=bool(i.is_enabled),
                created_at=i.created_at.isoformat() if i.created_at else None,
            )
            for i in items
        ]
    finally:
        session.close()


@router.post("/run", response_model=RunIndicatorsResponse)
async def run_indicators_endpoint(
    hours: int = Query(24, ge=1, le=720, description="تشغيل على آخر N ساعة"),
    current_user: dict = Depends(get_current_user),
):
    """Run the deterministic I&W engine over recent documents."""
    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()
    try:
        result = run_indicators(session, hours=hours)
        session.commit()
        return RunIndicatorsResponse(**result)
    except Exception as exc:
        session.rollback()
        logger.error("Run indicators failed: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail="فشل تشغيل المؤشرات") from exc
    finally:
        session.close()


@router.get("/hits", response_model=List[IndicatorHitResponse])
async def list_indicator_hits(
    since: Optional[str] = Query(None, description="ISO timestamp (default: last 24h)"),
    limit: int = Query(200, ge=1, le=1000),
    current_user: dict = Depends(get_current_user),
):
    """List indicator hits since a timestamp."""
    dt = None
    if since:
        try:
            dt = datetime.fromisoformat(since.replace("Z", "+00:00"))
            # store as naive UTC for consistency with existing schema
            dt = dt.replace(tzinfo=None)
        except Exception:
            raise HTTPException(status_code=400, detail="since يجب أن يكون ISO timestamp")
    else:
        dt = (datetime.utcnow() - timedelta(hours=24)).replace(tzinfo=None)

    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()
    try:
        q = session.query(IndicatorHit).order_by(IndicatorHit.hit_time.desc())
        if dt:
            q = q.filter(IndicatorHit.hit_time >= dt)
        items = q.limit(limit).all()
        return [
            IndicatorHitResponse(
                id=h.id,
                indicator_id=h.indicator_id,
                event_id=h.event_id,
                document_id=h.document_id,
                hit_time=h.hit_time.isoformat() if h.hit_time else "",
                evidence_json=h.evidence_json if isinstance(h.evidence_json, dict) else {},
                created_at=h.created_at.isoformat() if h.created_at else "",
            )
            for h in items
        ]
    finally:
        session.close()


@router.delete("/{indicator_id}")
async def delete_indicator(
    indicator_id: str,
    current_user: dict = Depends(get_current_user),
):
    """Delete an indicator and its hits."""
    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()
    try:
        ind = session.query(Indicator).filter(Indicator.id == indicator_id).first()
        if not ind:
            raise HTTPException(status_code=404, detail="Indicator غير موجود")

        # delete hits first (explicit cascade)
        session.query(IndicatorHit).filter(IndicatorHit.indicator_id == indicator_id).delete()
        session.delete(ind)
        session.commit()
        return {"deleted": True, "id": indicator_id}
    except HTTPException:
        session.rollback()
        raise
    except Exception as exc:
        session.rollback()
        logger.error("Delete indicator failed: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail="فشل حذف indicator") from exc
    finally:
        session.close()

