"""
P2: Narrative rules + hits routes.
"""

from __future__ import annotations

import asyncio
import threading
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from api.auth.deps import get_current_user
from configs.settings import settings
from core.logging_config import get_logger
from core.narratives.rule_engine import run_narratives
from core.storage.database import NarrativeHit, NarrativeRule, get_database_engine, get_session_factory

logger = get_logger(__name__)

router = APIRouter(prefix="/api/narratives", tags=["Narratives"])


_run_state: Dict[str, Any] = {
    "running": False,
    "job_id": None,
    "hours": None,
    "limit_docs": None,
    "started_at": None,
    "finished_at": None,
    "result": None,
    "error": None,
}
_run_lock = threading.Lock()


def _run_narratives_job(job_id: str, hours: int, limit_docs: int) -> None:
    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()
    try:
        res = run_narratives(session, hours=hours, limit_docs=limit_docs)
        session.commit()
        with _run_lock:
            _run_state["running"] = False
            _run_state["job_id"] = job_id
            _run_state["finished_at"] = datetime.utcnow().isoformat()
            _run_state["result"] = res
            _run_state["error"] = None
    except Exception as exc:
        session.rollback()
        logger.error("Run narratives failed: %s", exc, exc_info=True)
        with _run_lock:
            _run_state["running"] = False
            _run_state["job_id"] = job_id
            _run_state["finished_at"] = datetime.utcnow().isoformat()
            _run_state["result"] = None
            _run_state["error"] = str(exc)
    finally:
        session.close()


class NarrativeRuleUpsertRequest(BaseModel):
    id: Optional[str] = None
    name: str = Field(..., min_length=1, max_length=200)
    description: Optional[str] = None
    rule_json: Dict[str, Any] = Field(default_factory=dict)
    time_window_hours: int = Field(24, ge=1, le=720)
    is_enabled: bool = True


class NarrativeRuleResponse(BaseModel):
    id: str
    name: str
    description: Optional[str] = None
    rule_json: Dict[str, Any]
    time_window_hours: int
    is_enabled: bool
    created_at: str


class NarrativeHitResponse(BaseModel):
    id: str
    rule_id: str
    document_id: str
    hit_time: str
    score: float
    evidence_json: Dict[str, Any]
    created_at: str


@router.post("/rules", response_model=NarrativeRuleResponse)
async def upsert_rule(
    body: NarrativeRuleUpsertRequest,
    current_user: dict = Depends(get_current_user),
):
    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()
    try:
        r = None
        if body.id:
            r = session.query(NarrativeRule).filter(NarrativeRule.id == body.id).first()
            if not r:
                raise HTTPException(status_code=404, detail="rule غير موجود")

        if not r:
            r = NarrativeRule(
                name=body.name.strip(),
                description=body.description,
                rule_json=body.rule_json or {},
                time_window_hours=int(body.time_window_hours),
                is_enabled=bool(body.is_enabled),
            )
            session.add(r)
            session.flush()
        else:
            r.name = body.name.strip()
            r.description = body.description
            r.rule_json = body.rule_json or {}
            r.time_window_hours = int(body.time_window_hours)
            r.is_enabled = bool(body.is_enabled)

        session.commit()
        session.refresh(r)
        return NarrativeRuleResponse(
            id=r.id,
            name=r.name,
            description=r.description,
            rule_json=r.rule_json if isinstance(r.rule_json, dict) else {},
            time_window_hours=int(r.time_window_hours),
            is_enabled=bool(r.is_enabled),
            created_at=r.created_at.isoformat() if r.created_at else "",
        )
    except HTTPException:
        session.rollback()
        raise
    except Exception as exc:
        session.rollback()
        logger.error("Upsert narrative rule failed: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail="فشل حفظ narrative rule") from exc
    finally:
        session.close()


@router.get("/rules", response_model=List[NarrativeRuleResponse])
async def list_rules(
    enabled_only: bool = Query(False),
    current_user: dict = Depends(get_current_user),
):
    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()
    try:
        q = session.query(NarrativeRule)
        if enabled_only:
            q = q.filter(NarrativeRule.is_enabled == True)  # noqa: E712
        items = q.order_by(NarrativeRule.created_at.desc()).limit(200).all()
        return [
            NarrativeRuleResponse(
                id=r.id,
                name=r.name,
                description=r.description,
                rule_json=r.rule_json if isinstance(r.rule_json, dict) else {},
                time_window_hours=int(r.time_window_hours),
                is_enabled=bool(r.is_enabled),
                created_at=r.created_at.isoformat() if r.created_at else "",
            )
            for r in items
        ]
    finally:
        session.close()


@router.post("/run")
async def run_narratives_endpoint(
    hours: int = Query(24, ge=1, le=720),
    limit_docs: int = Query(1200, ge=50, le=5000),
    wait: bool = Query(False, description="انتظار انتهاء التنفيذ وإرجاع النتيجة مباشرة"),
    current_user: dict = Depends(get_current_user),
):
    if wait:
        engine = get_database_engine(settings.DATABASE_URL)
        Session = get_session_factory(engine)
        session = Session()
        try:
            res = run_narratives(session, hours=hours, limit_docs=limit_docs)
            session.commit()
            return res
        except Exception as exc:
            session.rollback()
            logger.error("Run narratives failed: %s", exc, exc_info=True)
            raise HTTPException(status_code=500, detail="فشل تشغيل narrative scan") from exc
        finally:
            session.close()

    with _run_lock:
        if _run_state["running"]:
            return JSONResponse(
                status_code=202,
                content={
                    "status": "running",
                    "job_id": _run_state["job_id"],
                    "message": "المسح يعمل حاليًا في الخلفية",
                },
            )

        job_id = str(uuid.uuid4())
        _run_state["running"] = True
        _run_state["job_id"] = job_id
        _run_state["hours"] = int(hours)
        _run_state["limit_docs"] = int(limit_docs)
        _run_state["started_at"] = datetime.utcnow().isoformat()
        _run_state["finished_at"] = None
        _run_state["result"] = None
        _run_state["error"] = None

    loop = asyncio.get_event_loop()
    loop.run_in_executor(None, lambda: _run_narratives_job(job_id, int(hours), int(limit_docs)))

    return JSONResponse(
        status_code=202,
        content={
            "status": "started",
            "job_id": job_id,
            "message": "تم بدء narrative scan في الخلفية",
            "status_url": f"/api/narratives/run/status?job_id={job_id}",
        },
    )


@router.get("/run/status")
async def run_narratives_status(
    job_id: Optional[str] = Query(None),
    current_user: dict = Depends(get_current_user),
):
    with _run_lock:
        current_job_id = _run_state.get("job_id")
        if job_id and current_job_id and job_id != current_job_id:
            return {
                "status": "unknown",
                "job_id": job_id,
                "message": "لا توجد بيانات لهذه المهمة (قد تكون قديمة)",
            }

        if _run_state["running"]:
            return {
                "status": "running",
                "job_id": current_job_id,
                "hours": _run_state.get("hours"),
                "limit_docs": _run_state.get("limit_docs"),
                "started_at": _run_state.get("started_at"),
            }

        if _run_state.get("error"):
            return {
                "status": "failed",
                "job_id": current_job_id,
                "started_at": _run_state.get("started_at"),
                "finished_at": _run_state.get("finished_at"),
                "error": _run_state.get("error"),
            }

        if _run_state.get("result") is not None:
            return {
                "status": "completed",
                "job_id": current_job_id,
                "started_at": _run_state.get("started_at"),
                "finished_at": _run_state.get("finished_at"),
                "result": _run_state.get("result"),
            }

    return {"status": "idle"}


@router.get("/hits", response_model=List[NarrativeHitResponse])
async def list_hits(
    limit: int = Query(200, ge=1, le=1000),
    current_user: dict = Depends(get_current_user),
):
    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()
    try:
        items = session.query(NarrativeHit).order_by(NarrativeHit.hit_time.desc()).limit(limit).all()
        return [
            NarrativeHitResponse(
                id=h.id,
                rule_id=h.rule_id,
                document_id=h.document_id,
                hit_time=h.hit_time.isoformat() if h.hit_time else "",
                score=float(h.score or 0.0),
                evidence_json=h.evidence_json if isinstance(h.evidence_json, dict) else {},
                created_at=h.created_at.isoformat() if h.created_at else "",
            )
            for h in items
        ]
    finally:
        session.close()


@router.delete("/rules/{rule_id}")
async def delete_rule(
    rule_id: str,
    current_user: dict = Depends(get_current_user),
):
    """Delete a narrative rule and its hits."""
    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()
    try:
        r = session.query(NarrativeRule).filter(NarrativeRule.id == rule_id).first()
        if not r:
            raise HTTPException(status_code=404, detail="rule غير موجود")
        session.query(NarrativeHit).filter(NarrativeHit.rule_id == rule_id).delete()
        session.delete(r)
        session.commit()
        return {"deleted": True, "id": rule_id}
    except HTTPException:
        session.rollback()
        raise
    except Exception as exc:
        session.rollback()
        logger.error("Delete narrative rule failed: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail="فشل حذف narrative rule") from exc
    finally:
        session.close()

