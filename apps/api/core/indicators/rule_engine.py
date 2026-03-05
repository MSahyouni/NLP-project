"""
P0-4: Indicators & Warnings (I&W) rule engine.

Deterministic evaluation of indicator.rule_json over recent data.
No external services.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy.orm import Session

from core.logging_config import get_logger
from core.storage.database import Document, Entity, Indicator, IndicatorHit

logger = get_logger(__name__)


@dataclass
class RuleMatch:
    matched: bool
    reason: str
    evidence: Dict[str, Any]


def _safe_lower(s: Any) -> str:
    try:
        return str(s or "").lower()
    except Exception:
        return ""


def _doc_text(doc: Document, fields: str) -> str:
    title = doc.title or ""
    content = doc.content or ""
    if fields == "title":
        return title
    if fields == "content":
        return content
    return f"{title}\n{content}"


def _keyword_match(text: str, keywords: List[str]) -> Tuple[bool, List[str]]:
    if not keywords:
        return True, []
    t = _safe_lower(text)
    hits = []
    for kw in keywords:
        k = _safe_lower(kw).strip()
        if not k:
            continue
        if k in t:
            hits.append(kw)
    return len(hits) > 0, hits


def _entity_type_present(session: Session, doc_id: str, entity_types: List[str]) -> Tuple[bool, List[str]]:
    if not entity_types:
        return True, []
    wanted = {str(t).upper().strip() for t in entity_types if str(t).strip()}
    if not wanted:
        return True, []
    rows = session.query(Entity.label).filter(Entity.document_id == doc_id).all()
    present = {str(r[0]).upper().strip() for r in rows if r and r[0]}
    matched = sorted(list(present & wanted))
    return len(matched) > 0, matched


def _location_match(doc: Document, locations: List[str]) -> Tuple[bool, List[str]]:
    """
    Best-effort location match in document meta_data or text.
    Deterministic fallback: substring match against title+content.
    """
    if not locations:
        return True, []
    locs = [str(x).strip() for x in locations if str(x).strip()]
    if not locs:
        return True, []

    meta = doc.meta_data if isinstance(doc.meta_data, dict) else {}
    meta_loc = _safe_lower(meta.get("location") or meta.get("where") or "")
    text = _safe_lower(f"{doc.title or ''}\n{doc.content or ''}")

    hits = []
    for l in locs:
        ll = _safe_lower(l)
        if ll and (ll in meta_loc or ll in text):
            hits.append(l)
    return len(hits) > 0, hits


def evaluate_indicator_for_document(session: Session, indicator: Indicator, doc: Document) -> RuleMatch:
    """
    Evaluate a single indicator for a single document.

    Supported rule_json (minimal, deterministic):
    - keywords: list[str]
    - keyword_fields: "both" | "title" | "content" (default "both")
    - entity_types: list[str] (matches legacy Entity.label for the document)
    - locations: list[str] (substring match vs meta_data/location + text)
    - logic: "AND" | "OR" (default "AND")
    """
    rule = indicator.rule_json if isinstance(indicator.rule_json, dict) else {}
    keywords = rule.get("keywords") or []
    entity_types = rule.get("entity_types") or []
    locations = rule.get("locations") or []
    logic = str(rule.get("logic") or "AND").upper().strip()
    fields = str(rule.get("keyword_fields") or "both").lower().strip()

    text = _doc_text(doc, fields)
    kw_ok, kw_hits = _keyword_match(text, list(keywords) if isinstance(keywords, list) else [])
    et_ok, et_hits = _entity_type_present(session, doc.id, list(entity_types) if isinstance(entity_types, list) else [])
    loc_ok, loc_hits = _location_match(doc, list(locations) if isinstance(locations, list) else [])

    checks = [
        ("keywords", kw_ok),
        ("entity_types", et_ok),
        ("locations", loc_ok),
    ]
    if logic == "OR":
        matched = any(ok for _, ok in checks)
    else:
        matched = all(ok for _, ok in checks)

    evidence = {
        "document_id": doc.id,
        "source": doc.source,
        "published_at": doc.published_at.isoformat() if doc.published_at else None,
        "matched_keywords": kw_hits,
        "matched_entity_types": et_hits,
        "matched_locations": loc_hits,
        "rule_logic": logic,
    }
    reason = "matched" if matched else "no_match"
    return RuleMatch(matched=matched, reason=reason, evidence=evidence)


def run_indicators(
    session: Session,
    *,
    since: Optional[datetime] = None,
    hours: int = 24,
    limit_docs: int = 2000,
) -> Dict[str, Any]:
    """
    Run enabled indicators over documents in the last N hours.

    Behavior:
    - Evaluates rules per document.
    - Creates IndicatorHit for each (indicator, document) match, skipping duplicates.
    """
    if since is None:
        since = datetime.utcnow() - timedelta(hours=int(hours))

    indicators = session.query(Indicator).filter(Indicator.is_enabled == True).all()  # noqa: E712
    if not indicators:
        return {"indicators": 0, "documents": 0, "hits_created": 0}

    docs = (
        session.query(Document)
        .filter(Document.published_at >= since)
        .order_by(Document.published_at.desc())
        .limit(limit_docs)
        .all()
    )

    hits_created = 0
    for ind in indicators:
        window_hours = getattr(ind, "time_window_hours", None) or hours
        ind_since = datetime.utcnow() - timedelta(hours=int(window_hours))

        for doc in docs:
            # Apply per-indicator window
            try:
                if doc.published_at and doc.published_at < ind_since:
                    continue
            except Exception:
                pass

            match = evaluate_indicator_for_document(session, ind, doc)
            if not match.matched:
                continue

            # Dedup: skip if a hit already exists for this indicator+document
            existing = (
                session.query(IndicatorHit)
                .filter(IndicatorHit.indicator_id == ind.id)
                .filter(IndicatorHit.document_id == doc.id)
                .first()
            )
            if existing:
                continue

            hit_time = doc.published_at or datetime.utcnow()
            session.add(
                IndicatorHit(
                    indicator_id=ind.id,
                    event_id=None,
                    document_id=doc.id,
                    hit_time=hit_time,
                    evidence_json=match.evidence,
                )
            )
            hits_created += 1

    try:
        session.flush()
    except Exception as exc:
        logger.error("Failed to flush indicator hits: %s", exc, exc_info=True)
        session.rollback()
        raise

    return {
        "indicators": len(indicators),
        "documents": len(docs),
        "hits_created": hits_created,
        "since": since.isoformat(),
    }

