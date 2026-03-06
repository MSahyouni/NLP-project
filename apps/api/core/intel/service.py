"""Core intelligence service helpers for API endpoints.

This module keeps business logic outside route handlers and focuses on:
- signal aggregation
- data freshness
- alert deduplication
- feed digest generation
- entity alias indexing/search
- country/entity briefs
- explainability payload composition
"""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta
from hashlib import sha1
from threading import Lock
from typing import Any, Dict, Iterable, List, Optional
import json
import re

from sqlalchemy.orm import Session

from core.ai.brief_cache import get_cached_json, set_cached_json
from core.storage.database import (
    Alert,
    CanonicalEntity,
    CanonicalEntityMention,
    Document,
    Event,
    EventDocument,
    Source,
)


def _utc_now() -> datetime:
    return datetime.utcnow()


def _parse_json(value: Any) -> Any:
    if isinstance(value, (dict, list)):
        return value
    if not value:
        return None
    if isinstance(value, str):
        try:
            return json.loads(value)
        except Exception:
            return None
    return None


def _severity_score(severity: str) -> int:
    mapping = {"LOW": 1, "MEDIUM": 2, "HIGH": 3, "CRITICAL": 4}
    return mapping.get((severity or "").upper(), 1)


_CACHE_TTL = {
    "signals": 60,
    "freshness": 120,
    "digest": 180,
    "explainability": 120,
    "alias_index": 300,
}
_CACHE_STATS_LOCK = Lock()
_CACHE_STATS: Dict[str, Any] = {
    "hits": 0,
    "misses": 0,
    "sets": 0,
    "force_refreshes": 0,
    "per_key": defaultdict(lambda: {"hits": 0, "misses": 0, "sets": 0, "force_refreshes": 0}),
}


def _cache_stat_inc(metric: str, *, key: Optional[str] = None) -> None:
    with _CACHE_STATS_LOCK:
        _CACHE_STATS[metric] = int(_CACHE_STATS.get(metric, 0)) + 1
        if key:
            per_key = _CACHE_STATS["per_key"][key]
            per_key[metric] = int(per_key.get(metric, 0)) + 1


def get_cache_diagnostics() -> Dict[str, Any]:
    with _CACHE_STATS_LOCK:
        per_key_raw = {k: dict(v) for k, v in _CACHE_STATS["per_key"].items()}
        per_key: Dict[str, Dict[str, Any]] = {}
        for key, counters in per_key_raw.items():
            key_hits = int(counters.get("hits", 0))
            key_misses = int(counters.get("misses", 0))
            key_total_reads = key_hits + key_misses
            per_key[key] = {
                **counters,
                "hit_ratio": round((key_hits / key_total_reads), 4) if key_total_reads > 0 else None,
            }

        total_hits = int(_CACHE_STATS["hits"])
        total_misses = int(_CACHE_STATS["misses"])
        total_reads = total_hits + total_misses
        return {
            "generated_at": _utc_now().isoformat(),
            "ttl_seconds": dict(_CACHE_TTL),
            "counters": {
                "hits": total_hits,
                "misses": total_misses,
                "sets": int(_CACHE_STATS["sets"]),
                "force_refreshes": int(_CACHE_STATS["force_refreshes"]),
                "hit_ratio": round((total_hits / total_reads), 4) if total_reads > 0 else None,
            },
            "per_key": per_key,
        }


def _cache_get(key: str) -> Optional[Any]:
    value = get_cached_json(f"intel:{key}")
    if value is None:
        _cache_stat_inc("misses", key=key)
    else:
        _cache_stat_inc("hits", key=key)
    return value


def _cache_set(key: str, value: Any, ttl: int) -> Any:
    set_cached_json(f"intel:{key}", value, ttl_seconds=max(1, ttl))
    _cache_stat_inc("sets", key=key)
    return value


def _cache_build(key: str, ttl: int, builder) -> Any:
    cached = _cache_get(key)
    if cached is not None:
        return cached
    return _cache_set(key, builder(), ttl)


def _normalize_alias_key(value: str) -> str:
    """Normalize aliases for cross-locale search matching.

    - lowercase
    - collapse whitespace
    - strip common punctuation
    - strip Arabic definite article for broad matching
    """
    text = (value or "").strip().lower()
    text = re.sub(r"[\u200f\u200e\u061f\u060c,;:.\-_/()\[\]{}]+", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    if text.startswith("ال") and len(text) > 3:
        text = text[2:]
    return text


def build_signal_aggregation(session: Session, *, hours: int = 24, limit: int = 200) -> Dict[str, Any]:
    since = _utc_now() - timedelta(hours=max(1, hours))

    alerts = (
        session.query(Alert)
        .filter(Alert.created_at >= since)
        .order_by(Alert.created_at.desc())
        .limit(limit)
        .all()
    )
    events = (
        session.query(Event)
        .filter(Event.last_updated >= since)
        .order_by(Event.last_updated.desc())
        .limit(limit)
        .all()
    )

    signals: List[Dict[str, Any]] = []
    by_type: Dict[str, int] = defaultdict(int)
    by_severity: Dict[str, int] = defaultdict(int)
    country_heat: Dict[str, int] = defaultdict(int)

    for a in alerts:
        sev = (a.severity or "LOW").upper()
        score = _severity_score(sev)
        item = {
            "id": f"alert:{a.id}",
            "kind": "alert",
            "type": a.alert_type or "unknown",
            "severity": sev,
            "score": score,
            "timestamp": a.created_at.isoformat() if a.created_at else None,
            "title": a.message,
            "event_id": a.event_id,
            "acknowledged": bool(a.acknowledged),
        }
        signals.append(item)
        by_type[item["type"]] += 1
        by_severity[sev] += 1

    for e in events:
        sev = "HIGH" if (e.status or "").lower() in {"escalating", "active"} else "MEDIUM"
        score = max(1, int(round(float(e.trend_score or 0.0) * 4)))
        item = {
            "id": f"event:{e.id}",
            "kind": "event",
            "type": "event_update",
            "severity": sev,
            "score": min(score, 4),
            "timestamp": e.last_updated.isoformat() if e.last_updated else None,
            "title": e.title,
            "event_id": e.id,
            "status": e.status,
            "confidence": float(e.confidence_score or 0.0),
        }
        signals.append(item)
        by_type[item["type"]] += 1
        by_severity[sev] += 1
        for loc in (e.geographic_locations or []):
            if isinstance(loc, dict):
                country = str(loc.get("country") or "").strip()
                if country:
                    country_heat[country] += item["score"]

    signals.sort(key=lambda x: (x.get("score", 0), x.get("timestamp") or ""), reverse=True)

    top_countries = [
        {"country": name, "score": score}
        for name, score in sorted(country_heat.items(), key=lambda kv: kv[1], reverse=True)[:10]
    ]

    return {
        "generated_at": _utc_now().isoformat(),
        "window_hours": hours,
        "total_signals": len(signals),
        "signals": signals[:limit],
        "by_type": dict(sorted(by_type.items(), key=lambda kv: kv[1], reverse=True)),
        "by_severity": dict(sorted(by_severity.items(), key=lambda kv: kv[1], reverse=True)),
        "country_heat": top_countries,
    }


def build_data_freshness(session: Session, *, stale_after_hours: int = 6, critical_after_hours: int = 24) -> Dict[str, Any]:
    now = _utc_now()
    rows = (
        session.query(Source, Document)
        .outerjoin(Document, Document.source_id == Source.id)
        .order_by(Source.name.asc(), Document.published_at.desc())
        .all()
    )

    latest_by_source: Dict[str, Dict[str, Any]] = {}
    for source, doc in rows:
        sid = str(source.id)
        entry = latest_by_source.get(sid)
        if entry is None:
            latest_by_source[sid] = {
                "source_id": sid,
                "source_name": source.name,
                "source_type": source.source_type,
                "is_enabled": bool(source.is_enabled),
                "last_document_at": doc.published_at if doc else None,
            }
            continue
        if doc and (entry["last_document_at"] is None or doc.published_at > entry["last_document_at"]):
            entry["last_document_at"] = doc.published_at

    statuses: List[Dict[str, Any]] = []
    summary = {"fresh": 0, "stale": 0, "critical": 0, "disabled": 0, "no_data": 0}

    for info in latest_by_source.values():
        last_doc = info["last_document_at"]
        if not info["is_enabled"]:
            status = "disabled"
            age_h = None
        elif last_doc is None:
            status = "no_data"
            age_h = None
        else:
            age_h = round((now - last_doc).total_seconds() / 3600.0, 2)
            if age_h >= critical_after_hours:
                status = "critical"
            elif age_h >= stale_after_hours:
                status = "stale"
            else:
                status = "fresh"
        summary[status] += 1
        statuses.append(
            {
                "source_id": info["source_id"],
                "source_name": info["source_name"],
                "source_type": info["source_type"],
                "status": status,
                "last_document_at": last_doc.isoformat() if last_doc else None,
                "age_hours": age_h,
            }
        )

    statuses.sort(
        key=lambda item: (
            {"critical": 0, "stale": 1, "no_data": 2, "disabled": 3, "fresh": 4}[item["status"]],
            item.get("age_hours") if item.get("age_hours") is not None else -1,
        )
    )

    return {
        "generated_at": now.isoformat(),
        "stale_after_hours": stale_after_hours,
        "critical_after_hours": critical_after_hours,
        "summary": summary,
        "sources": statuses,
    }


def dedup_create_alert(
    session: Session,
    *,
    event_id: str,
    alert_type: str,
    severity: str,
    level: str,
    message: str,
    dedup_window_minutes: int = 30,
    dedup_scope: Optional[str] = None,
) -> Dict[str, Any]:
    now = _utc_now()
    cutoff = now - timedelta(minutes=max(1, dedup_window_minutes))
    scope = (dedup_scope or "").strip() or event_id
    key_raw = f"{scope}|{alert_type.strip().lower()}|{message.strip().lower()}"
    dedup_key = sha1(key_raw.encode("utf-8")).hexdigest()

    candidates = (
        session.query(Alert)
        .filter(Alert.event_id == event_id)
        .filter(Alert.alert_type == alert_type)
        .filter(Alert.created_at >= cutoff)
        .order_by(Alert.created_at.desc())
        .all()
    )
    for c in candidates:
        meta = c.meta_data if isinstance(c.meta_data, dict) else {}
        if meta.get("dedup_key") == dedup_key:
            return {
                "created": False,
                "reason": "duplicate_in_window",
                "alert": {
                    "id": c.id,
                    "event_id": c.event_id,
                    "alert_type": c.alert_type,
                    "severity": c.severity,
                    "level": c.level,
                    "message": c.message,
                    "created_at": c.created_at.isoformat() if c.created_at else None,
                    "dedup_key": dedup_key,
                },
            }

    row = Alert(
        event_id=event_id,
        alert_type=alert_type,
        level=level,
        severity=severity,
        message=message,
        created_at=now,
        acknowledged=False,
        meta_data={
            "dedup_key": dedup_key,
            "dedup_scope": scope,
            "dedup_window_minutes": dedup_window_minutes,
        },
    )
    session.add(row)
    session.commit()
    session.refresh(row)
    return {
        "created": True,
        "reason": "created",
        "alert": {
            "id": row.id,
            "event_id": row.event_id,
            "alert_type": row.alert_type,
            "severity": row.severity,
            "level": row.level,
            "message": row.message,
            "created_at": row.created_at.isoformat() if row.created_at else None,
            "dedup_key": dedup_key,
        },
    }


def build_feed_digest(
    session: Session,
    *,
    hours: int = 24,
    per_source_limit: int = 5,
    source_type: str = "RSS",
) -> Dict[str, Any]:
    since = _utc_now() - timedelta(hours=max(1, hours))

    rows = (
        session.query(Document, Source)
        .join(Source, Source.id == Document.source_id)
        .filter(Source.is_enabled == True)  # noqa: E712
        .filter(Source.source_type == source_type)
        .filter(Document.published_at >= since)
        .order_by(Document.published_at.desc())
        .all()
    )

    by_source: Dict[str, Dict[str, Any]] = {}
    for doc, src in rows:
        sid = str(src.id)
        bucket = by_source.get(sid)
        if bucket is None:
            bucket = {
                "source_id": sid,
                "source_name": src.name,
                "source_url": src.url,
                "source_tag": src.source_tag,
                "language": src.language,
                "trust_score": float(src.trust_score or 0.5),
                "items": [],
            }
            by_source[sid] = bucket
        if len(bucket["items"]) >= per_source_limit:
            continue
        bucket["items"].append(
            {
                "document_id": doc.id,
                "title": doc.title,
                "published_at": doc.published_at.isoformat() if doc.published_at else None,
                "source_url": doc.source_url,
            }
        )

    groups = sorted(by_source.values(), key=lambda g: len(g["items"]), reverse=True)
    total_items = sum(len(g["items"]) for g in groups)
    return {
        "generated_at": _utc_now().isoformat(),
        "window_hours": hours,
        "source_type": source_type,
        "total_sources": len(groups),
        "total_items": total_items,
        "sources": groups,
    }


def _is_arabic_text(text: str) -> bool:
    for ch in text:
        if "\u0600" <= ch <= "\u06FF":
            return True
    return False


def build_entity_alias_index(session: Session) -> Dict[str, List[Dict[str, Any]]]:
    entities = session.query(CanonicalEntity).all()
    alias_index: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for e in entities:
        names: List[str] = []
        if e.canonical_name:
            names.append(str(e.canonical_name))
        if isinstance(e.aliases, list):
            names.extend([str(x) for x in e.aliases if x])

        seen = set()
        for name in names:
            key = _normalize_alias_key(name)
            if not key or key in seen:
                continue
            seen.add(key)
            alias_index[key].append(
                {
                    "entity_id": e.id,
                    "canonical_name": e.canonical_name,
                    "type": e.entity_type,
                    "lang": "ar" if _is_arabic_text(name) else "en",
                    "alias": name,
                    "confidence": float(e.confidence or 0.0),
                }
            )
    return alias_index


def search_alias_index(
    session: Session,
    *,
    q: str,
    lang: Optional[str] = None,
    limit: int = 30,
) -> Dict[str, Any]:
    query = _normalize_alias_key(q or "")
    if not query:
        return {"query": q, "results": [], "total": 0}

    index = _cache_build("alias_index", _CACHE_TTL["alias_index"], lambda: build_entity_alias_index(session))
    matches: List[Dict[str, Any]] = []
    for alias_key, records in index.items():
        if query in alias_key:
            for rec in records:
                if lang and rec["lang"] != lang:
                    continue
                score = 2 if alias_key.startswith(query) else 1
                row = dict(rec)
                row["match_score"] = score
                matches.append(row)
    matches.sort(key=lambda r: (r["match_score"], r["confidence"]), reverse=True)
    return {"query": q, "lang": lang, "results": matches[:limit], "total": len(matches)}


def _build_entity_brief_from_entity(
    session: Session,
    *,
    entity: CanonicalEntity,
    hours: int,
    include_explanations: bool,
) -> Dict[str, Any]:
    since = _utc_now() - timedelta(hours=max(1, hours))

    mentions = (
        session.query(CanonicalEntityMention)
        .filter(CanonicalEntityMention.canonical_entity_id == entity.id)
        .filter(CanonicalEntityMention.created_at >= since)
        .all()
    )
    doc_ids = list({m.document_id for m in mentions if m.document_id})

    docs = []
    if doc_ids:
        docs = (
            session.query(Document)
            .filter(Document.id.in_(doc_ids))
            .order_by(Document.published_at.desc())
            .limit(20)
            .all()
        )

    event_ids: List[str] = []
    if doc_ids:
        links = (
            session.query(EventDocument)
            .filter(EventDocument.document_id.in_(doc_ids))
            .all()
        )
        event_ids = list({ln.event_id for ln in links if ln.event_id})

    events = []
    if event_ids:
        events = (
            session.query(Event)
            .filter(Event.id.in_(event_ids))
            .order_by(Event.last_updated.desc())
            .limit(15)
            .all()
        )

    related_alerts = []
    if event_ids:
        related_alerts = (
            session.query(Alert)
            .filter(Alert.event_id.in_(event_ids))
            .order_by(Alert.created_at.desc())
            .limit(20)
            .all()
        )

    explainability = []
    if include_explanations:
        for a in related_alerts[:10]:
            parsed = _parse_json(a.ai_explanation)
            explainability.append(
                {
                    "alert_id": a.id,
                    "message": a.message,
                    "severity": a.severity,
                    "created_at": a.created_at.isoformat() if a.created_at else None,
                    "explanation": parsed,
                }
            )

    return {
        "generated_at": _utc_now().isoformat(),
        "window_hours": hours,
        "entity": {
            "id": entity.id,
            "canonical_name": entity.canonical_name,
            "type": entity.entity_type,
            "aliases": list(entity.aliases or []),
            "confidence": float(entity.confidence or 0.0),
        },
        "stats": {
            "mentions": len(mentions),
            "documents": len(docs),
            "events": len(events),
            "alerts": len(related_alerts),
        },
        "top_documents": [
            {
                "id": d.id,
                "title": d.title,
                "source": d.source,
                "published_at": d.published_at.isoformat() if d.published_at else None,
            }
            for d in docs[:10]
        ],
        "top_events": [
            {
                "id": e.id,
                "title": e.title,
                "status": e.status,
                "trend_score": float(e.trend_score or 0.0),
                "last_updated": e.last_updated.isoformat() if e.last_updated else None,
                "assessment_text": e.assessment_text,
            }
            for e in events[:10]
        ],
        "explainability": explainability,
    }


def build_entity_brief(
    session: Session,
    *,
    entity_id: str,
    hours: int = 72,
    include_explanations: bool = True,
) -> Optional[Dict[str, Any]]:
    entity = session.query(CanonicalEntity).filter(CanonicalEntity.id == entity_id).first()
    if not entity:
        return None
    return _build_entity_brief_from_entity(
        session,
        entity=entity,
        hours=hours,
        include_explanations=include_explanations,
    )


def build_country_brief(
    session: Session,
    *,
    country: str,
    hours: int = 72,
    include_explanations: bool = True,
) -> Optional[Dict[str, Any]]:
    q = _normalize_alias_key(country or "")
    if not q:
        return None

    entities = session.query(CanonicalEntity).filter(CanonicalEntity.entity_type == "location").all()
    matched: Optional[CanonicalEntity] = None
    for e in entities:
        names = [_normalize_alias_key(str(e.canonical_name or ""))]
        names.extend([_normalize_alias_key(str(x)) for x in (e.aliases or [])])
        if q in names:
            matched = e
            break
    if not matched:
        # Fallback: detect most-mentioned location entity in recent docs containing country keyword.
        since = _utc_now() - timedelta(hours=max(1, hours))
        docs = (
            session.query(Document.id)
            .filter(Document.published_at >= since)
            .filter((Document.title.ilike(f"%{country}%")) | (Document.content.ilike(f"%{country}%")))
            .limit(300)
            .all()
        )
        doc_ids = [d.id for d in docs]
        if doc_ids:
            mentions = (
                session.query(CanonicalEntityMention.canonical_entity_id)
                .join(CanonicalEntity, CanonicalEntity.id == CanonicalEntityMention.canonical_entity_id)
                .filter(CanonicalEntity.entity_type == "location")
                .filter(CanonicalEntityMention.document_id.in_(doc_ids))
                .all()
            )
            counts: Dict[str, int] = defaultdict(int)
            for row in mentions:
                if row.canonical_entity_id:
                    counts[str(row.canonical_entity_id)] += 1
            if counts:
                best_entity_id = max(counts.items(), key=lambda item: item[1])[0]
                matched = session.query(CanonicalEntity).filter(CanonicalEntity.id == best_entity_id).first()
    if not matched:
        return None
    result = _build_entity_brief_from_entity(
        session,
        entity=matched,
        hours=hours,
        include_explanations=include_explanations,
    )
    result["country_query"] = country
    return result


def build_explainability_payload(session: Session, *, hours: int = 24) -> Dict[str, Any]:
    signals = build_signal_aggregation(session, hours=hours, limit=150)
    freshness = build_data_freshness(session)

    since = _utc_now() - timedelta(hours=max(1, hours))
    recent_alerts = (
        session.query(Alert)
        .filter(Alert.created_at >= since)
        .order_by(Alert.created_at.desc())
        .limit(25)
        .all()
    )
    recent_events = (
        session.query(Event)
        .filter(Event.last_updated >= since)
        .order_by(Event.last_updated.desc())
        .limit(20)
        .all()
    )

    alert_explanations = []
    for a in recent_alerts:
        parsed = _parse_json(a.ai_explanation)
        if not parsed and not a.explanation:
            continue
        alert_explanations.append(
            {
                "alert_id": a.id,
                "event_id": a.event_id,
                "message": a.message,
                "severity": a.severity,
                "created_at": a.created_at.isoformat() if a.created_at else None,
                "explanation": parsed or a.explanation,
            }
        )

    event_explanations = []
    for e in recent_events:
        if not e.ai_summary and not e.assessment_text and not e.ai_assessment_text:
            continue
        event_explanations.append(
            {
                "event_id": e.id,
                "title": e.title,
                "status": e.status,
                "updated_at": e.last_updated.isoformat() if e.last_updated else None,
                "ai_summary": e.ai_summary,
                "assessment_text": e.assessment_text,
                "ai_assessment_text": e.ai_assessment_text,
                "analyst_judgment_text": e.analyst_judgment_text,
            }
        )

    return {
        "generated_at": _utc_now().isoformat(),
        "window_hours": hours,
        "signal_overview": {
            "total_signals": signals["total_signals"],
            "by_type": signals["by_type"],
            "by_severity": signals["by_severity"],
            "country_heat": signals["country_heat"],
        },
        "data_freshness": freshness,
        "alert_explanations": alert_explanations[:15],
        "event_explanations": event_explanations[:15],
    }


def get_signal_aggregation_cached(session: Session, *, hours: int = 24, limit: int = 200, force_refresh: bool = False) -> Dict[str, Any]:
    key = f"signals:{hours}:{limit}"
    if force_refresh:
        _cache_stat_inc("force_refreshes", key=key)
        return _cache_set(key, build_signal_aggregation(session, hours=hours, limit=limit), _CACHE_TTL["signals"])
    return _cache_build(key, _CACHE_TTL["signals"], lambda: build_signal_aggregation(session, hours=hours, limit=limit))


def get_data_freshness_cached(
    session: Session,
    *,
    stale_after_hours: int = 6,
    critical_after_hours: int = 24,
    force_refresh: bool = False,
) -> Dict[str, Any]:
    key = f"freshness:{stale_after_hours}:{critical_after_hours}"
    if force_refresh:
        _cache_stat_inc("force_refreshes", key=key)
        return _cache_set(
            key,
            build_data_freshness(
                session,
                stale_after_hours=stale_after_hours,
                critical_after_hours=critical_after_hours,
            ),
            _CACHE_TTL["freshness"],
        )
    return _cache_build(
        key,
        _CACHE_TTL["freshness"],
        lambda: build_data_freshness(
            session,
            stale_after_hours=stale_after_hours,
            critical_after_hours=critical_after_hours,
        ),
    )


def get_feed_digest_cached(
    session: Session,
    *,
    hours: int = 24,
    per_source_limit: int = 5,
    source_type: str = "RSS",
    force_refresh: bool = False,
) -> Dict[str, Any]:
    key = f"digest:{hours}:{per_source_limit}:{source_type}"
    if force_refresh:
        _cache_stat_inc("force_refreshes", key=key)
        return _cache_set(
            key,
            build_feed_digest(
                session,
                hours=hours,
                per_source_limit=per_source_limit,
                source_type=source_type,
            ),
            _CACHE_TTL["digest"],
        )
    return _cache_build(
        key,
        _CACHE_TTL["digest"],
        lambda: build_feed_digest(
            session,
            hours=hours,
            per_source_limit=per_source_limit,
            source_type=source_type,
        ),
    )


def get_explainability_cached(session: Session, *, hours: int = 24, force_refresh: bool = False) -> Dict[str, Any]:
    key = f"explainability:{hours}"
    if force_refresh:
        _cache_stat_inc("force_refreshes", key=key)
        return _cache_set(key, build_explainability_payload(session, hours=hours), _CACHE_TTL["explainability"])
    return _cache_build(key, _CACHE_TTL["explainability"], lambda: build_explainability_payload(session, hours=hours))
