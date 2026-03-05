"""
Dashboard Routes (Manager view)

Provides a fast executive summary for the dashboard.
Arabic-first UX: concise KPIs + top 5 flags + top 5 events.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func

from api.auth.deps import get_current_user
from configs.settings import settings
from core.logging_config import get_logger
from core.storage.database import (
    Alert,
    ContentFlag,
    Document,
    Event,
    Source,
    get_database_engine,
    get_session_factory,
)

logger = get_logger(__name__)

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])


def _utc_now() -> datetime:
    # Keep it simple; DB timestamps are naive in SQLite in this project.
    return datetime.utcnow()


@router.get("/manager")
async def manager_summary(
    hours: int = Query(24, ge=1, le=168),
    current_user: dict = Depends(get_current_user),
):
    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()
    try:
        now = _utc_now()
        since = now - timedelta(hours=int(hours))

        # KPIs
        documents_count = (
            session.query(func.count(Document.id))
            .filter(Document.published_at >= since)
            .scalar()
            or 0
        )
        active_events_count = (
            session.query(func.count(Event.id))
            .filter(Event.status.in_(["emerging", "active", "escalating"]))
            .scalar()
            or 0
        )

        high_alerts_count = (
            session.query(func.count(Alert.id))
            .filter(Alert.created_at >= since)
            .filter(Alert.acknowledged == False)  # noqa: E712
            .filter(Alert.severity.in_(["HIGH", "CRITICAL"]))
            .scalar()
            or 0
        )

        open_flags_count = (
            session.query(func.count(ContentFlag.id))
            .filter(ContentFlag.created_at >= since)
            .filter(ContentFlag.status == "open")
            .scalar()
            or 0
        )

        sources_enabled_count = (
            session.query(func.count(Source.id))
            .filter(Source.is_enabled == True)  # noqa: E712
            .scalar()
            or 0
        )

        # Top flags (open, highest severity)
        flags_rows = (
            session.query(ContentFlag)
            .filter(ContentFlag.status == "open")
            .order_by(ContentFlag.severity.desc(), ContentFlag.created_at.desc())
            .limit(5)
            .all()
        )
        top_flags: List[Dict[str, Any]] = []
        for f in flags_rows:
            top_flags.append(
                {
                    "id": f.id,
                    "object_type": f.object_type,
                    "object_id": f.object_id,
                    "flag_type": f.flag_type,
                    "severity": int(f.severity or 0),
                    "status": f.status,
                    "rationale": f.rationale_text,
                    "created_at": f.created_at.isoformat() if f.created_at else None,
                }
            )

        # Top events (most recently updated, then trend_score)
        events_rows = (
            session.query(Event)
            .order_by(Event.last_updated.desc(), Event.trend_score.desc())
            .limit(5)
            .all()
        )
        top_events: List[Dict[str, Any]] = []
        for e in events_rows:
            top_events.append(
                {
                    "id": e.id,
                    "title": e.title,
                    "status": e.status,
                    "trend_score": float(e.trend_score or 0.0),
                    "confidence_score": float(e.confidence_score or 0.0),
                    "last_updated": e.last_updated.isoformat() if e.last_updated else None,
                    "locations": list(e.geographic_locations or []),
                }
            )

        # Simple trend (vs previous period of same length)
        prev_since = since - timedelta(hours=int(hours))
        prev_docs = (
            session.query(func.count(Document.id))
            .filter(Document.published_at >= prev_since)
            .filter(Document.published_at < since)
            .scalar()
            or 0
        )
        delta = int(documents_count) - int(prev_docs)

        return {
            "generated_at": now.isoformat(),
            "hours": int(hours),
            "kpis": {
                "documents": int(documents_count),
                "active_events": int(active_events_count),
                "high_alerts": int(high_alerts_count),
                "open_flags": int(open_flags_count),
                "enabled_sources": int(sources_enabled_count),
                "docs_delta": int(delta),
            },
            "top_flags": top_flags,
            "top_events": top_events,
        }
    finally:
        session.close()

