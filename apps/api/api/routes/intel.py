"""Integrated intelligence routes for sprint execution.

Endpoints cover:
- Sprint 1: signal aggregation + data freshness + alert dedup
- Sprint 2: feed digest + entity alias index (AR/EN)
- Sprint 3: country/entity brief + explainability payload
"""

from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from api.auth.deps import get_current_user
from configs.settings import settings
from core.storage.database import Event, get_database_engine, get_session_factory
from core.intel.advanced import (
    build_cii_choropleth,
    build_correlation_engine,
    build_country_instability_index,
    build_map_capabilities_catalog,
    build_temporal_baseline_anomalies,
    build_variant_catalog,
)
from core.intel.service import (
    build_entity_brief,
    build_country_brief,
    dedup_create_alert,
    get_cache_diagnostics,
    get_data_freshness_cached,
    get_explainability_cached,
    get_feed_digest_cached,
    get_signal_aggregation_cached,
    search_alias_index,
)


router = APIRouter(prefix="/api/intel", tags=["Intelligence"])


class AlertDedupRequest(BaseModel):
    event_id: str
    alert_type: str
    severity: str = Field("MEDIUM", description="LOW|MEDIUM|HIGH|CRITICAL")
    level: str = Field("TACTICAL", description="TACTICAL|OPERATIONAL|STRATEGIC")
    message: str
    dedup_window_minutes: int = Field(30, ge=1, le=1440)
    dedup_scope: Optional[str] = None


@router.get("/signals/aggregate")
async def aggregate_signals(
    hours: int = Query(24, ge=1, le=168),
    limit: int = Query(200, ge=20, le=500),
    force_refresh: bool = Query(False),
    current_user: dict = Depends(get_current_user),
):
    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()
    try:
        return get_signal_aggregation_cached(
            session,
            hours=hours,
            limit=limit,
            force_refresh=force_refresh,
        )
    finally:
        session.close()


@router.get("/data-freshness")
async def data_freshness(
    stale_after_hours: int = Query(6, ge=1, le=168),
    critical_after_hours: int = Query(24, ge=2, le=336),
    force_refresh: bool = Query(False),
    current_user: dict = Depends(get_current_user),
):
    if critical_after_hours <= stale_after_hours:
        raise HTTPException(status_code=400, detail="critical_after_hours يجب أن يكون أكبر من stale_after_hours")
    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()
    try:
        return get_data_freshness_cached(
            session,
            stale_after_hours=stale_after_hours,
            critical_after_hours=critical_after_hours,
            force_refresh=force_refresh,
        )
    finally:
        session.close()


@router.post("/alerts/dedup")
async def create_deduped_alert(
    body: AlertDedupRequest,
    current_user: dict = Depends(get_current_user),
):
    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()
    try:
        event = session.query(Event).filter(Event.id == body.event_id).first()
        if not event:
            raise HTTPException(status_code=404, detail="الحدث غير موجود")
        result = dedup_create_alert(
            session,
            event_id=body.event_id,
            alert_type=body.alert_type,
            severity=body.severity,
            level=body.level,
            message=body.message,
            dedup_window_minutes=body.dedup_window_minutes,
            dedup_scope=body.dedup_scope,
        )
        return result
    finally:
        session.close()


@router.get("/feeds/digest")
async def feed_digest(
    hours: int = Query(24, ge=1, le=168),
    per_source_limit: int = Query(5, ge=1, le=20),
    source_type: str = Query("RSS"),
    force_refresh: bool = Query(False),
    current_user: dict = Depends(get_current_user),
):
    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()
    try:
        return get_feed_digest_cached(
            session,
            hours=hours,
            per_source_limit=per_source_limit,
            source_type=source_type.upper(),
            force_refresh=force_refresh,
        )
    finally:
        session.close()


@router.get("/entities/alias-index/search")
async def alias_index_search(
    q: str = Query(..., min_length=1, max_length=200),
    lang: Optional[str] = Query(None, pattern="^(ar|en)$"),
    limit: int = Query(30, ge=1, le=100),
    current_user: dict = Depends(get_current_user),
):
    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()
    try:
        return search_alias_index(session, q=q, lang=lang, limit=limit)
    finally:
        session.close()


@router.get("/briefs/entity/{entity_id}")
async def entity_brief(
    entity_id: str,
    hours: int = Query(72, ge=1, le=720),
    include_explanations: bool = Query(True),
    current_user: dict = Depends(get_current_user),
):
    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()
    try:
        brief = build_entity_brief(
            session,
            entity_id=entity_id,
            hours=hours,
            include_explanations=include_explanations,
        )
        if not brief:
            raise HTTPException(status_code=404, detail="الكيان غير موجود")
        return brief
    finally:
        session.close()


@router.get("/briefs/country/{country}")
async def country_brief(
    country: str,
    hours: int = Query(72, ge=1, le=720),
    include_explanations: bool = Query(True),
    current_user: dict = Depends(get_current_user),
):
    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()
    try:
        brief = build_country_brief(
            session,
            country=country,
            hours=hours,
            include_explanations=include_explanations,
        )
        if not brief:
            raise HTTPException(status_code=404, detail="لا يوجد brief لهذا البلد")
        return brief
    finally:
        session.close()


@router.get("/explainability")
async def explainability(
    hours: int = Query(24, ge=1, le=168),
    force_refresh: bool = Query(False),
    current_user: dict = Depends(get_current_user),
):
    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()
    try:
        return get_explainability_cached(session, hours=hours, force_refresh=force_refresh)
    finally:
        session.close()


@router.get("/cache/diagnostics")
async def cache_diagnostics(
    current_user: dict = Depends(get_current_user),
):
    return get_cache_diagnostics()


@router.get("/cii/country-scores")
async def cii_country_scores(
    hours: int = Query(24, ge=1, le=720),
    current_user: dict = Depends(get_current_user),
):
    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()
    try:
        return build_country_instability_index(session, hours=hours, include_choropleth=True)
    finally:
        session.close()


@router.get("/cii/choropleth")
async def cii_choropleth(
    hours: int = Query(24, ge=1, le=720),
    current_user: dict = Depends(get_current_user),
):
    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()
    try:
        return build_cii_choropleth(session, hours=hours)
    finally:
        session.close()


@router.get("/correlation/analyze")
async def correlation_analyze(
    hours: int = Query(24, ge=1, le=168),
    min_signal_types: int = Query(3, ge=2, le=10),
    current_user: dict = Depends(get_current_user),
):
    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()
    try:
        return build_correlation_engine(session, hours=hours, min_signal_types=min_signal_types)
    finally:
        session.close()


@router.get("/anomaly/baseline")
async def anomaly_baseline(
    lookback_days: int = Query(90, ge=7, le=365),
    window_hours: int = Query(24, ge=1, le=168),
    min_samples: int = Query(10, ge=3, le=100),
    current_user: dict = Depends(get_current_user),
):
    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()
    try:
        return build_temporal_baseline_anomalies(
            session,
            lookback_days=lookback_days,
            window_hours=window_hours,
            min_samples=min_samples,
        )
    finally:
        session.close()


@router.get("/maps/catalog")
async def maps_catalog(
    current_user: dict = Depends(get_current_user),
):
    return build_map_capabilities_catalog()


@router.get("/variants/catalog")
async def variants_catalog(
    current_user: dict = Depends(get_current_user),
):
    return build_variant_catalog()
