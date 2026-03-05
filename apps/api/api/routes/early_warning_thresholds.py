"""
P2: Early Warning Thresholds Routes

Allows configuring thresholds used by EarlyWarningSystem.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

import time

from api.auth.deps import get_current_user
from configs.settings import settings
from core.auth.audit import get_audit_logger
from core.events.early_warning import get_early_warning_system
from core.events.thresholds import load_thresholds
from core.logging_config import get_logger
from core.storage.database import (
    Document,
    EarlyWarningThreshold,
    get_database_engine,
    get_session_factory,
)

logger = get_logger(__name__)

router = APIRouter(prefix="/api/early-warning", tags=["Early Warning"])


class ThresholdUpsertRequest(BaseModel):
    id: Optional[str] = None
    scope: str = Field("global", description="global|category|region")
    scope_value: Optional[str] = None
    metric: str = Field(..., min_length=1, max_length=200)
    value: float
    is_enabled: bool = True


class ThresholdResponse(BaseModel):
    id: str
    scope: str
    scope_value: Optional[str] = None
    metric: str
    value: float
    is_enabled: bool
    created_at: str


@router.get("/thresholds", response_model=List[ThresholdResponse])
async def list_thresholds(
    scope: str = Query("global"),
    scope_value: Optional[str] = Query(None),
    current_user: dict = Depends(get_current_user),
):
    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()
    try:
        q = session.query(EarlyWarningThreshold).filter(EarlyWarningThreshold.scope == scope)
        if scope_value is None:
            q = q.filter(EarlyWarningThreshold.scope_value == None)  # noqa: E711
        else:
            q = q.filter(EarlyWarningThreshold.scope_value == scope_value)
        items = q.order_by(EarlyWarningThreshold.created_at.desc()).limit(200).all()
        return [
            ThresholdResponse(
                id=t.id,
                scope=t.scope,
                scope_value=t.scope_value,
                metric=t.metric,
                value=float(t.value),
                is_enabled=bool(t.is_enabled),
                created_at=t.created_at.isoformat() if t.created_at else "",
            )
            for t in items
        ]
    finally:
        session.close()


@router.post("/thresholds", response_model=ThresholdResponse)
async def upsert_threshold(
    body: ThresholdUpsertRequest,
    current_user: dict = Depends(get_current_user),
):
    if body.scope not in {"global", "category", "region"}:
        raise HTTPException(status_code=400, detail="scope غير صحيح (global|category|region)")

    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()
    try:
        t = None
        if body.id:
            t = session.query(EarlyWarningThreshold).filter(EarlyWarningThreshold.id == body.id).first()
            if not t:
                raise HTTPException(status_code=404, detail="threshold غير موجود")

        if not t:
            t = EarlyWarningThreshold(
                scope=body.scope,
                scope_value=body.scope_value,
                metric=body.metric.strip(),
                value=float(body.value),
                is_enabled=bool(body.is_enabled),
            )
            session.add(t)
            session.flush()
        else:
            t.scope = body.scope
            t.scope_value = body.scope_value
            t.metric = body.metric.strip()
            t.value = float(body.value)
            t.is_enabled = bool(body.is_enabled)

        session.commit()
        session.refresh(t)
        try:
            get_audit_logger().log(
                user_id=current_user.get("sub"),
                username=current_user.get("sub", "unknown"),
                action="create" if not body.id else "update",
                resource_type="threshold",
                resource_id=t.id,
                details={"scope": t.scope, "metric": t.metric, "value": float(t.value)},
            )
        except Exception as exc:
            logger.warning("Failed to log audit for threshold: %s", exc)
        return ThresholdResponse(
            id=t.id,
            scope=t.scope,
            scope_value=t.scope_value,
            metric=t.metric,
            value=float(t.value),
            is_enabled=bool(t.is_enabled),
            created_at=t.created_at.isoformat() if t.created_at else "",
        )
    except HTTPException:
        session.rollback()
        raise
    except Exception as exc:
        session.rollback()
        logger.error("Upsert threshold failed: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail="فشل حفظ threshold") from exc
    finally:
        session.close()


@router.delete("/thresholds/{threshold_id}")
async def delete_threshold(
    threshold_id: str,
    current_user: dict = Depends(get_current_user),
):
    """Delete a threshold."""
    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()
    try:
        t = session.query(EarlyWarningThreshold).filter(EarlyWarningThreshold.id == threshold_id).first()
        if not t:
            raise HTTPException(status_code=404, detail="threshold غير موجود")
        session.delete(t)
        session.commit()
        try:
            get_audit_logger().log(
                user_id=current_user.get("sub"),
                username=current_user.get("sub", "unknown"),
                action="delete",
                resource_type="threshold",
                resource_id=threshold_id,
                details={"metric": getattr(t, "metric", None)},
            )
        except Exception as exc:
            logger.warning("Failed to log audit for threshold delete: %s", exc)
        return {"deleted": True, "id": threshold_id}
    except HTTPException:
        session.rollback()
        raise
    except Exception as exc:
        session.rollback()
        logger.error("Delete threshold failed: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail="فشل حذف threshold") from exc
    finally:
        session.close()


@router.post("/run")
async def run_early_warning(
    hours: int = Query(24, ge=1, le=168),
    dedup_aware: bool = Query(True),
    current_user: dict = Depends(get_current_user),
):
    """
    Run Early Warning on recent documents using configured thresholds.
    Returns a list of alerts.
    """
    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()
    try:
        started = time.perf_counter()
        since = datetime.utcnow() - timedelta(hours=int(hours))
        docs = (
            session.query(Document)
            .filter(Document.published_at >= since)
            .order_by(Document.published_at.desc())
            .limit(500)
            .all()
        )
        duplicates = 0
        documents = [
            {
                "id": d.id,
                "published_at": d.published_at,
                "source": d.source,
                "is_duplicate": bool(getattr(d, "is_duplicate", False)),
            }
            for d in docs
        ]
        try:
            duplicates = sum(1 for d in documents if d.get("is_duplicate"))
        except Exception:
            duplicates = 0

        thresholds = load_thresholds(session, scope="global", scope_value=None)
        ews = get_early_warning_system()
        alerts = ews.detect_patterns(events=[], documents=documents, dedup_aware=dedup_aware, thresholds=thresholds)
        elapsed_ms = int((time.perf_counter() - started) * 1000)

        return {
            "alerts": [
                {
                    "id": a.id,
                    "alert_type": a.alert_type,
                    "level": a.level.value if hasattr(a.level, "value") else str(a.level),
                    "severity": a.severity,
                    "message": a.message,
                    "explanation": a.explanation,
                    "created_at": a.created_at.isoformat() if a.created_at else None,
                    "metadata": a.metadata or {},
                }
                for a in alerts
            ],
            "thresholds": thresholds,
            "documents_considered": len(documents),
            "run_summary": {
                "hours": int(hours),
                "since": since.isoformat(),
                "until": datetime.utcnow().isoformat(),
                "documents_considered": len(documents),
                "duplicates_in_window": int(duplicates),
                "alerts_count": len(alerts),
                "dedup_aware": bool(dedup_aware),
                "thresholds_enabled_count": len(thresholds or {}),
                "execution_time_ms": elapsed_ms,
            },
        }
    finally:
        session.close()

