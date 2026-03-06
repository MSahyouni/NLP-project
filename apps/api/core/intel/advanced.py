"""Advanced intelligence services.

This module adds:
- Country Instability Index (CII) scoring with floors/boosts and choropleth output
- Multi-path correlation engine
- Temporal baseline anomaly detection using Welford statistics
- Map capability catalog (flat/globe layers, presets, sharable URL state schema)
- Tri-variant product catalog
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta
from math import sqrt
from typing import Any, Dict, Iterable, List, Optional, Tuple
import re
from urllib.parse import urlparse

from sqlalchemy.orm import Session

from configs.rss_countries import RSS_SOURCES_WITH_COUNTRIES
from core.storage.database import Alert, CanonicalEntityMention, Document, Event, EventDocument, Source


def _utc_now() -> datetime:
    return datetime.utcnow()


def _safe_str(value: Any) -> str:
    return str(value or "").strip()


def _event_country_set(event: Event) -> set[str]:
    countries: set[str] = set()
    for item in (event.geographic_locations or []):
        if isinstance(item, dict):
            country = _safe_str(item.get("country"))
            if country:
                countries.add(country)
    return countries


def _event_type_bucket(event: Event) -> str:
    text = " ".join([
        _safe_str(event.title).lower(),
        _safe_str(event.description).lower(),
        _safe_str(event.assessment_text).lower(),
        _safe_str(event.ai_assessment_text).lower(),
    ])
    if re.search(r"protest|riot|strike|demonstrat", text):
        return "unrest"
    if re.search(r"military|airstrike|missile|naval|troop|attack|drone|war", text):
        return "conflict"
    if re.search(r"cyber|outage|blackout|infrastructure|jamming|notam|airport", text):
        return "security"
    return "information"


def _bounded_score(value: float) -> float:
    return max(0.0, min(100.0, value))


def _normalize_text_key(value: Any) -> str:
    return _safe_str(value).lower()


def _normalize_url_key(value: Any) -> str:
    raw = _safe_str(value).lower()
    if not raw:
        return ""
    return raw.rstrip("/")


def _hostname(value: Any) -> str:
    raw = _safe_str(value)
    if not raw:
        return ""
    parsed = urlparse(raw)
    host = (parsed.netloc or parsed.path or "").lower().strip()
    if host.startswith("www."):
        host = host[4:]
    return host


def _build_source_country_indexes() -> Tuple[Dict[str, List[str]], Dict[str, List[str]], Dict[str, List[str]]]:
    by_name: Dict[str, List[str]] = {}
    by_url: Dict[str, List[str]] = {}
    by_host: Dict[str, List[str]] = {}

    for feed_url, cfg in RSS_SOURCES_WITH_COUNTRIES.items():
        countries = [str(c).strip().upper() for c in (cfg.get("countries") or []) if str(c).strip()]
        if not countries:
            continue

        name_key = _normalize_text_key(cfg.get("name"))
        if name_key:
            by_name[name_key] = countries

        feed_key = _normalize_url_key(feed_url)
        if feed_key:
            by_url[feed_key] = countries

        host_key = _hostname(feed_url)
        if host_key:
            by_host[host_key] = countries

    return by_name, by_url, by_host


_RSS_COUNTRIES_BY_NAME, _RSS_COUNTRIES_BY_URL, _RSS_COUNTRIES_BY_HOST = _build_source_country_indexes()


def _source_countries(source: Optional[Source], doc: Document) -> List[str]:
    url_candidates: List[str] = []
    text_candidates: List[str] = []

    if source is not None:
        url_candidates.extend([source.url, source.canonical_url])
        text_candidates.extend([source.name])

    url_candidates.extend([doc.source_url])
    text_candidates.extend([doc.source])

    for raw in url_candidates:
        url_key = _normalize_url_key(raw)
        if url_key and url_key in _RSS_COUNTRIES_BY_URL:
            return _RSS_COUNTRIES_BY_URL[url_key]

    for raw in url_candidates:
        host_key = _hostname(raw)
        if host_key and host_key in _RSS_COUNTRIES_BY_HOST:
            return _RSS_COUNTRIES_BY_HOST[host_key]

    for raw in text_candidates:
        name_key = _normalize_text_key(raw)
        if name_key and name_key in _RSS_COUNTRIES_BY_NAME:
            return _RSS_COUNTRIES_BY_NAME[name_key]

    return []


def build_country_instability_index(
    session: Session,
    *,
    hours: int = 24,
    include_choropleth: bool = True,
) -> Dict[str, Any]:
    since = _utc_now() - timedelta(hours=max(1, hours))

    recent_events = (
        session.query(Event)
        .filter(Event.last_updated >= since)
        .order_by(Event.last_updated.desc())
        .limit(2000)
        .all()
    )
    recent_alerts = (
        session.query(Alert)
        .filter(Alert.created_at >= since)
        .order_by(Alert.created_at.desc())
        .limit(2000)
        .all()
    )

    components: Dict[str, Dict[str, float]] = defaultdict(lambda: {
        "baseline": 15.0,
        "unrest": 0.0,
        "conflict": 0.0,
        "security": 0.0,
        "information": 0.0,
        "floors": 0.0,
        "boosts": 0.0,
    })
    evidence: Dict[str, Dict[str, int]] = defaultdict(lambda: {
        "events": 0,
        "alerts": 0,
        "critical_alerts": 0,
        "escalating_events": 0,
        "documents": 0,
    })

    event_countries: Dict[str, set[str]] = {}
    for e in recent_events:
        countries = _event_country_set(e)
        if not countries:
            continue
        event_countries[e.id] = countries
        bucket = _event_type_bucket(e)
        weight = max(1.0, float(e.trend_score or 0.0))
        if (e.status or "").lower() in {"escalating", "active"}:
            weight += 1.5

        for country in countries:
            evidence[country]["events"] += 1
            if (e.status or "").lower() == "escalating":
                evidence[country]["escalating_events"] += 1
            components[country][bucket] += weight
            components[country]["information"] += max(0.2, float(e.confidence_score or 0.0))

    for a in recent_alerts:
        countries = event_countries.get(a.event_id)
        if not countries:
            linked_event = session.query(Event).filter(Event.id == a.event_id).first()
            countries = _event_country_set(linked_event) if linked_event else set()
        if not countries:
            continue

        sev = _safe_str(a.severity).upper()
        sev_w = {"LOW": 1.0, "MEDIUM": 2.0, "HIGH": 3.5, "CRITICAL": 5.0}.get(sev, 1.0)
        is_conflict = _safe_str(a.alert_type).lower() in {"anomaly", "threshold", "pattern"}

        for country in countries:
            evidence[country]["alerts"] += 1
            if sev == "CRITICAL":
                evidence[country]["critical_alerts"] += 1
            components[country]["security"] += sev_w
            if is_conflict:
                components[country]["conflict"] += 0.7 * sev_w

    # Fallback path: if no geocoded events/alerts, estimate country pressure from fresh documents
    # using source-to-country mappings. This avoids fully empty CII when ingestion is ahead of
    # event synthesis.
    if not components:
        recent_docs = (
            session.query(Document)
            .filter(Document.published_at >= since)
            .order_by(Document.published_at.desc())
            .limit(3000)
            .all()
        )

        source_ids = [d.source_id for d in recent_docs if d.source_id]
        source_rows = (
            session.query(Source)
            .filter(Source.id.in_(source_ids))
            .all()
            if source_ids
            else []
        )
        source_by_id: Dict[str, Source] = {s.id: s for s in source_rows}

        for doc in recent_docs:
            source = source_by_id.get(doc.source_id) if doc.source_id else None
            countries = _source_countries(source, doc)
            if not countries:
                continue

            trust = float(source.trust_score) if source and source.trust_score is not None else 0.5
            info_w = max(0.6, min(2.0, 0.8 + trust))
            for country in countries:
                evidence[country]["documents"] += 1
                components[country]["information"] += info_w

    country_scores: List[Dict[str, Any]] = []
    for country, comp in components.items():
        ev = evidence[country]

        unrest_component = min(25.0, comp["unrest"] * 2.0)
        conflict_component = min(30.0, comp["conflict"] * 1.7)
        security_component = min(25.0, comp["security"] * 1.5)
        info_component = min(20.0, comp["information"] * 1.6)

        floor_score = 0.0
        if ev["critical_alerts"] >= 2:
            floor_score = max(floor_score, 60.0)
        if ev["escalating_events"] >= 3:
            floor_score = max(floor_score, 55.0)

        boost = 0.0
        if ev["alerts"] >= 5:
            boost += 6.0
        if ev["events"] >= 8:
            boost += 5.0

        raw = comp["baseline"] + unrest_component + conflict_component + security_component + info_component + boost
        score = _bounded_score(max(raw, floor_score))

        level = "low"
        if score >= 80:
            level = "critical"
        elif score >= 65:
            level = "high"
        elif score >= 45:
            level = "elevated"
        elif score >= 30:
            level = "normal"

        country_scores.append(
            {
                "country": country,
                "score": round(score, 2),
                "level": level,
                "components": {
                    "baseline": round(comp["baseline"], 2),
                    "unrest": round(unrest_component, 2),
                    "conflict": round(conflict_component, 2),
                    "security": round(security_component, 2),
                    "information": round(info_component, 2),
                    "boost": round(boost, 2),
                    "floor_applied": round(floor_score, 2),
                },
                "evidence": dict(ev),
            }
        )

    country_scores.sort(key=lambda x: x["score"], reverse=True)

    payload: Dict[str, Any] = {
        "generated_at": _utc_now().isoformat(),
        "window_hours": hours,
        "countries": country_scores,
        "count": len(country_scores),
        "method": {
            "scale": "0-100",
            "components": ["baseline", "unrest", "conflict", "security", "information"],
            "floors": ["critical_alerts>=2 => min60", "escalating_events>=3 => min55"],
            "boosts": ["alerts>=5 => +6", "events>=8 => +5"],
        },
    }

    if include_choropleth:
        payload["choropleth"] = {
            "stops": [
                {"min": 0, "max": 30, "level": "low", "color": "#2f9e44"},
                {"min": 31, "max": 50, "level": "normal", "color": "#e6b422"},
                {"min": 51, "max": 65, "level": "elevated", "color": "#f08c00"},
                {"min": 66, "max": 80, "level": "high", "color": "#e03131"},
                {"min": 81, "max": 100, "level": "critical", "color": "#7f1d1d"},
            ],
            "values": [{"country": c["country"], "score": c["score"], "level": c["level"]} for c in country_scores],
        }

    return payload


def build_cii_choropleth(session: Session, *, hours: int = 24) -> Dict[str, Any]:
    data = build_country_instability_index(session, hours=hours, include_choropleth=True)
    return {
        "generated_at": data["generated_at"],
        "window_hours": data["window_hours"],
        "choropleth": data.get("choropleth", {}),
        "countries": data.get("count", 0),
    }


@dataclass
class _Welford:
    n: int = 0
    mean: float = 0.0
    m2: float = 0.0

    def add(self, x: float) -> None:
        self.n += 1
        delta = x - self.mean
        self.mean += delta / self.n
        delta2 = x - self.mean
        self.m2 += delta * delta2

    @property
    def variance(self) -> float:
        if self.n < 2:
            return 0.0
        return self.m2 / (self.n - 1)

    @property
    def stddev(self) -> float:
        return sqrt(self.variance)


def _country_window_counts(events: Iterable[Event], *, start: datetime, end: datetime) -> Dict[str, int]:
    counts: Dict[str, int] = defaultdict(int)
    for e in events:
        ts = e.last_updated
        if ts is None or ts < start or ts > end:
            continue
        countries = _event_country_set(e)
        for country in countries:
            counts[country] += 1
    return counts


def _country_window_doc_counts(
    doc_points: Iterable[Tuple[datetime, List[str]]], *, start: datetime, end: datetime
) -> Dict[str, int]:
    counts: Dict[str, int] = defaultdict(int)
    for ts, countries in doc_points:
        if ts is None or ts < start or ts > end:
            continue
        for country in countries:
            if country:
                counts[country] += 1
    return counts


def build_temporal_baseline_anomalies(
    session: Session,
    *,
    lookback_days: int = 90,
    window_hours: int = 24,
    min_samples: int = 10,
    z_threshold_low: float = 1.5,
    z_threshold_medium: float = 2.0,
    z_threshold_high: float = 3.0,
) -> Dict[str, Any]:
    now = _utc_now()
    lookback_since = now - timedelta(days=max(7, lookback_days))
    current_start = now - timedelta(hours=max(1, window_hours))

    events = (
        session.query(Event)
        .filter(Event.last_updated >= lookback_since)
        .order_by(Event.last_updated.asc())
        .all()
    )

    doc_points: List[Tuple[datetime, List[str]]] = []
    use_doc_fallback = False
    if not events:
        docs = (
            session.query(Document)
            .filter(Document.published_at >= lookback_since)
            .order_by(Document.published_at.asc())
            .limit(7000)
            .all()
        )
        if docs:
            source_ids = [d.source_id for d in docs if d.source_id]
            source_rows = (
                session.query(Source)
                .filter(Source.id.in_(source_ids))
                .all()
                if source_ids
                else []
            )
            source_by_id: Dict[str, Source] = {s.id: s for s in source_rows}
            for d in docs:
                source = source_by_id.get(d.source_id) if d.source_id else None
                countries = _source_countries(source, d)
                if not countries:
                    continue
                doc_points.append((d.published_at, countries))
        use_doc_fallback = bool(doc_points)

    baseline: Dict[Tuple[str, int, int], _Welford] = defaultdict(_Welford)

    # Build historical samples excluding current analysis window.
    cursor_start = lookback_since
    step = timedelta(hours=max(1, window_hours))
    while cursor_start < current_start:
        cursor_end = min(cursor_start + step, current_start)
        if use_doc_fallback:
            counts = _country_window_doc_counts(doc_points, start=cursor_start, end=cursor_end)
        else:
            counts = _country_window_counts(events, start=cursor_start, end=cursor_end)
        weekday = cursor_start.weekday()
        month = cursor_start.month
        for country, value in counts.items():
            baseline[(country, weekday, month)].add(float(value))
        cursor_start = cursor_end

    if use_doc_fallback:
        current_counts = _country_window_doc_counts(doc_points, start=current_start, end=now)
    else:
        current_counts = _country_window_counts(events, start=current_start, end=now)

    anomalies: List[Dict[str, Any]] = []
    baselines: List[Dict[str, Any]] = []
    weekday = current_start.weekday()
    month = current_start.month

    keys = set((country, weekday, month) for country in current_counts.keys())
    for key in keys:
        country = key[0]
        stats = baseline.get(key, _Welford())
        observed = float(current_counts.get(country, 0))
        std = stats.stddev
        z = 0.0 if std <= 0 else (observed - stats.mean) / std

        baselines.append(
            {
                "country": country,
                "weekday": weekday,
                "month": month,
                "samples": stats.n,
                "mean": round(stats.mean, 4),
                "stddev": round(std, 4),
                "observed": observed,
            }
        )

        if stats.n < min_samples:
            continue
        az = abs(z)
        if az < z_threshold_low:
            continue

        severity = "low"
        if az >= z_threshold_high:
            severity = "high"
        elif az >= z_threshold_medium:
            severity = "medium"

        anomalies.append(
            {
                "country": country,
                "observed": observed,
                "expected_mean": round(stats.mean, 4),
                "stddev": round(std, 4),
                "z_score": round(z, 4),
                "severity": severity,
                "direction": "spike" if z > 0 else "drop",
                "samples": stats.n,
            }
        )

    anomalies.sort(key=lambda a: abs(float(a["z_score"])), reverse=True)
    baselines.sort(key=lambda a: float(a["observed"]), reverse=True)

    return {
        "generated_at": now.isoformat(),
        "lookback_days": lookback_days,
        "window_hours": window_hours,
        "fallback_mode": "documents" if use_doc_fallback else "events",
        "thresholds": {
            "low": z_threshold_low,
            "medium": z_threshold_medium,
            "high": z_threshold_high,
            "min_samples": min_samples,
        },
        "anomalies": anomalies,
        "baselines": baselines[:200],
    }


def _keyword_spikes(session: Session, *, now: datetime) -> Dict[str, int]:
    short_since = now - timedelta(hours=2)
    long_since = now - timedelta(days=7)

    docs_short = (
        session.query(Document)
        .filter(Document.published_at >= short_since)
        .order_by(Document.published_at.desc())
        .limit(1200)
        .all()
    )
    docs_long = (
        session.query(Document)
        .filter(Document.published_at >= long_since)
        .order_by(Document.published_at.desc())
        .limit(5000)
        .all()
    )

    token_re = re.compile(r"[a-zA-Z][a-zA-Z0-9\-]{2,}")
    short_counts: Dict[str, int] = defaultdict(int)
    long_counts: Dict[str, int] = defaultdict(int)

    for d in docs_short:
        text = f"{_safe_str(d.title)} {_safe_str(d.content)[:200]}"
        for tok in set(t.lower() for t in token_re.findall(text)):
            short_counts[tok] += 1

    for d in docs_long:
        text = f"{_safe_str(d.title)} {_safe_str(d.content)[:200]}"
        for tok in set(t.lower() for t in token_re.findall(text)):
            long_counts[tok] += 1

    spikes: Dict[str, int] = {}
    for tok, s_count in short_counts.items():
        l_count = max(1, long_counts.get(tok, 0))
        # Approximate 2h vs 7d baseline multiplier
        baseline_2h = l_count * (2.0 / (24.0 * 7.0))
        if s_count >= 3 and s_count >= baseline_2h * 3.0:
            spikes[tok] = s_count
    return spikes


def build_correlation_engine(
    session: Session,
    *,
    hours: int = 24,
    min_signal_types: int = 3,
) -> Dict[str, Any]:
    since = _utc_now() - timedelta(hours=max(1, hours))

    events = (
        session.query(Event)
        .filter(Event.last_updated >= since)
        .order_by(Event.last_updated.desc())
        .limit(2000)
        .all()
    )
    alerts = (
        session.query(Alert)
        .filter(Alert.created_at >= since)
        .order_by(Alert.created_at.desc())
        .limit(2000)
        .all()
    )

    event_country_map: Dict[str, set[str]] = {}
    signals_by_country: Dict[str, set[str]] = defaultdict(set)
    counts_by_country: Dict[str, Dict[str, int]] = defaultdict(lambda: defaultdict(int))

    for e in events:
        countries = _event_country_set(e)
        if not countries:
            continue
        event_country_map[e.id] = countries
        e_type = _event_type_bucket(e)
        for country in countries:
            signals_by_country[country].add(f"event:{e_type}")
            counts_by_country[country]["events"] += 1
            if (e.status or "").lower() == "escalating":
                signals_by_country[country].add("event:escalating")
                counts_by_country[country]["escalating_events"] += 1

    for a in alerts:
        sev = _safe_str(a.severity).upper()
        countries = event_country_map.get(a.event_id)
        if not countries:
            e = session.query(Event).filter(Event.id == a.event_id).first()
            countries = _event_country_set(e) if e else set()
        if not countries:
            continue
        for country in countries:
            signals_by_country[country].add(f"alert:{_safe_str(a.alert_type).lower()}")
            signals_by_country[country].add(f"alert_severity:{sev.lower()}")
            counts_by_country[country]["alerts"] += 1
            if sev == "CRITICAL":
                counts_by_country[country]["critical_alerts"] += 1

    # Fallback: when event/alert signals are empty, derive multi-signal convergence from
    # recent documents and source-country mapping.
    if not signals_by_country:
        recent_docs = (
            session.query(Document)
            .filter(Document.published_at >= since)
            .order_by(Document.published_at.desc())
            .limit(3000)
            .all()
        )

        source_ids = [d.source_id for d in recent_docs if d.source_id]
        source_rows = (
            session.query(Source)
            .filter(Source.id.in_(source_ids))
            .all()
            if source_ids
            else []
        )
        source_by_id: Dict[str, Source] = {s.id: s for s in source_rows}
        source_sets_by_country: Dict[str, set[str]] = defaultdict(set)

        for doc in recent_docs:
            source = source_by_id.get(doc.source_id) if doc.source_id else None
            countries = _source_countries(source, doc)
            if not countries:
                continue
            source_key = _safe_str((source.name if source else None) or doc.source or "unknown")

            for country in countries:
                counts_by_country[country]["documents"] += 1
                source_sets_by_country[country].add(source_key)
                signals_by_country[country].add("doc_presence")

        for country, srcs in source_sets_by_country.items():
            counts_by_country[country]["sources"] = len(srcs)
            if len(srcs) >= 2:
                signals_by_country[country].add("source_diversity")
            if len(srcs) >= 4:
                signals_by_country[country].add("source_burst")

    spikes = _keyword_spikes(session, now=_utc_now())
    if spikes:
        # Assign keyword_spike as global narrative signal to active countries.
        for country in list(signals_by_country.keys()):
            signals_by_country[country].add("keyword_spike")
            counts_by_country[country]["keyword_spikes"] = len(spikes)

    # Entity triangulation signal: entity appears in multiple events within same window.
    links = (
        session.query(CanonicalEntityMention.canonical_entity_id, EventDocument.event_id)
        .join(EventDocument, EventDocument.document_id == CanonicalEntityMention.document_id)
        .all()
    )
    entity_events: Dict[str, set[str]] = defaultdict(set)
    for row in links:
        if row.canonical_entity_id and row.event_id:
            entity_events[str(row.canonical_entity_id)].add(str(row.event_id))

    correlated_entities = {eid for eid, evs in entity_events.items() if len(evs) >= 2}
    if correlated_entities:
        for country in list(signals_by_country.keys()):
            signals_by_country[country].add("entity_triangulation")
            counts_by_country[country]["triangulated_entities"] = len(correlated_entities)

    correlations: List[Dict[str, Any]] = []
    for country, signal_types in signals_by_country.items():
        if len(signal_types) < min_signal_types:
            continue
        c = counts_by_country[country]
        score = min(100.0, len(signal_types) * 12.0 + c.get("critical_alerts", 0) * 6.0 + c.get("escalating_events", 0) * 5.0)
        correlations.append(
            {
                "country": country,
                "score": round(score, 2),
                "signal_types": sorted(signal_types),
                "metrics": dict(c),
                "correlation_kind": "geo_multisignal_convergence",
            }
        )

    correlations.sort(key=lambda x: x["score"], reverse=True)

    return {
        "generated_at": _utc_now().isoformat(),
        "window_hours": hours,
        "min_signal_types": min_signal_types,
        "keyword_spikes": [{"term": t, "count": n} for t, n in sorted(spikes.items(), key=lambda i: i[1], reverse=True)[:20]],
        "correlations": correlations,
        "count": len(correlations),
    }


def build_map_capabilities_catalog() -> Dict[str, Any]:
    layers = [
        {"id": "conflicts", "label": "Conflicts", "renderers": ["flat", "globe"], "group": "geopolitical"},
        {"id": "protests", "label": "Protests", "renderers": ["flat", "globe"], "group": "geopolitical"},
        {"id": "military_flights", "label": "Military Flights", "renderers": ["flat", "globe"], "group": "military"},
        {"id": "naval_activity", "label": "Naval Activity", "renderers": ["flat", "globe"], "group": "military"},
        {"id": "critical_infra", "label": "Critical Infrastructure", "renderers": ["flat", "globe"], "group": "infrastructure"},
        {"id": "earthquakes", "label": "Earthquakes", "renderers": ["flat", "globe"], "group": "disaster"},
        {"id": "wildfires", "label": "Wildfires", "renderers": ["flat", "globe"], "group": "disaster"},
        {"id": "data_freshness", "label": "Data Freshness", "renderers": ["flat"], "group": "intel"},
        {"id": "cii_choropleth", "label": "CII Choropleth", "renderers": ["flat", "globe"], "group": "intel"},
        {"id": "signals_heat", "label": "Signal Heat", "renderers": ["flat", "globe"], "group": "intel"},
        {"id": "trade_routes", "label": "Trade Routes", "renderers": ["flat"], "group": "economic"},
        {"id": "market_hubs", "label": "Market Hubs", "renderers": ["flat", "globe"], "group": "economic"},
    ]
    presets = [
        {"id": "global", "label": "Global", "layers": ["conflicts", "signals_heat", "cii_choropleth"]},
        {"id": "mena", "label": "MENA", "layers": ["conflicts", "military_flights", "naval_activity", "critical_infra"]},
        {"id": "europe", "label": "Europe", "layers": ["conflicts", "protests", "earthquakes", "trade_routes"]},
        {"id": "asia", "label": "Asia", "layers": ["conflicts", "military_flights", "market_hubs", "trade_routes"]},
    ]
    return {
        "generated_at": _utc_now().isoformat(),
        "engines": [
            {"id": "flat", "label": "Flat Map", "status": "available"},
            {"id": "globe", "label": "3D Globe", "status": "planned"},
        ],
        "layers": layers,
        "presets": presets,
        "url_state_schema": {
            "example": "?view=mena&zoom=4&layers=conflicts,military_flights&hours=24",
            "fields": ["view", "zoom", "lat", "lon", "layers", "hours"],
        },
    }


def build_variant_catalog() -> Dict[str, Any]:
    return {
        "generated_at": _utc_now().isoformat(),
        "variants": [
            {
                "id": "full",
                "label": "Basir Full",
                "focus": "geopolitical + conflict + infrastructure",
                "default_panels": ["signals", "freshness", "explainability", "briefs", "cii", "correlation"],
                "default_layers": ["conflicts", "signals_heat", "cii_choropleth"],
            },
            {
                "id": "tech",
                "label": "Basir Tech",
                "focus": "cyber + startups + platform risk",
                "default_panels": ["signals", "freshness", "cyber_ioc", "keyword_spikes"],
                "default_layers": ["signals_heat", "critical_infra"],
            },
            {
                "id": "finance",
                "label": "Basir Finance",
                "focus": "macro + markets + supply chain",
                "default_panels": ["signals", "market_risk", "trade_routes", "briefs"],
                "default_layers": ["trade_routes", "market_hubs", "cii_choropleth"],
            },
            {
                "id": "happy",
                "label": "Basir Positive",
                "focus": "positive development signals",
                "default_panels": ["positive_news", "progress_indicators", "freshness"],
                "default_layers": ["signals_heat"],
            },
        ],
        "runtime_switching": {
            "enabled": True,
            "selector_storage_key": "basir-variant",
        },
    }
