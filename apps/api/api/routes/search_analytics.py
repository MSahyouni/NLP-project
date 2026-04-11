"""
Search Analytics Routes

Collects lightweight frontend search analytics events and exposes
an operational summary endpoint.
"""

from __future__ import annotations

from collections import Counter, deque
from datetime import datetime, timedelta
from threading import Lock
from typing import Any, Deque, Dict, List, Optional

from fastapi import APIRouter
from pydantic import BaseModel, Field

router = APIRouter(prefix="/api/analytics/search", tags=["Search Analytics"])

MAX_EVENTS = 5000
_events: Deque["SearchAnalyticsEventIn"] = deque(maxlen=MAX_EVENTS)
_events_lock = Lock()


class SelectedResultIn(BaseModel):
    id: str
    type: str
    position: int = Field(ge=0)


class SearchAnalyticsEventIn(BaseModel):
    query: str = Field(min_length=1, max_length=300)
    resultCount: int = Field(ge=0)
    averageScore: float = Field(ge=0, le=100)
    timestamp: int = Field(ge=0)
    durationMs: int = Field(ge=0)
    resultTypes: Dict[str, int] = Field(default_factory=dict)
    selectedResult: Optional[SelectedResultIn] = None


@router.post("/events")
async def ingest_search_analytics_event(payload: SearchAnalyticsEventIn):
    """Ingest a single search analytics event from frontend."""
    with _events_lock:
        _events.append(payload)

    return {
        "ok": True,
        "stored": True,
        "buffer_size": len(_events),
        "max_buffer": MAX_EVENTS,
    }


@router.get("/summary")
async def get_search_analytics_summary(hours: int = 24):
    """Return lightweight analytics summary for the last N hours."""
    window_hours = max(1, min(int(hours), 168))
    cutoff = datetime.utcnow() - timedelta(hours=window_hours)
    cutoff_ms = int(cutoff.timestamp() * 1000)

    with _events_lock:
        filtered = [event for event in list(_events) if event.timestamp >= cutoff_ms]

    if not filtered:
        return {
            "hours": window_hours,
            "total_searches": 0,
            "unique_queries": 0,
            "average_results": 0,
            "average_score": 0,
            "average_duration_ms": 0,
            "click_through_rate": 0,
            "top_queries": [],
        }

    total = len(filtered)
    unique_queries = len({event.query.strip().lower() for event in filtered})
    avg_results = sum(event.resultCount for event in filtered) / total
    avg_score = sum(event.averageScore for event in filtered) / total
    avg_duration = sum(event.durationMs for event in filtered) / total
    selected = sum(1 for event in filtered if event.selectedResult is not None)
    ctr = (selected / total) * 100

    query_counter = Counter(event.query.strip() for event in filtered)
    top_queries = [
        {"query": query, "count": count}
        for query, count in query_counter.most_common(10)
    ]

    return {
        "hours": window_hours,
        "total_searches": total,
        "unique_queries": unique_queries,
        "average_results": round(avg_results, 2),
        "average_score": round(avg_score, 2),
        "average_duration_ms": round(avg_duration, 2),
        "click_through_rate": round(ctr, 2),
        "top_queries": top_queries,
    }
