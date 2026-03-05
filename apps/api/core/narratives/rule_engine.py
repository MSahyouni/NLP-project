"""
P2: Narrative rule engine (deterministic).
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from core.logging_config import get_logger
from core.storage.database import Document, NarrativeHit, NarrativeRule

logger = get_logger(__name__)


@dataclass
class NarrativeMatch:
    matched: bool
    score: float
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


def evaluate_rule(rule: NarrativeRule, doc: Document) -> NarrativeMatch:
    """
    rule_json supports (minimal):
    - keywords: list[str]
    - keyword_fields: both|title|content
    - logic: AND|OR
    """
    rj = rule.rule_json if isinstance(rule.rule_json, dict) else {}
    keywords = rj.get("keywords") or []
    logic = str(rj.get("logic") or "OR").upper().strip()
    fields = str(rj.get("keyword_fields") or "both").lower().strip()

    text = _safe_lower(_doc_text(doc, fields))
    hits: List[str] = []
    for kw in (keywords if isinstance(keywords, list) else []):
        k = _safe_lower(kw).strip()
        if k and k in text:
            hits.append(str(kw))

    if not keywords:
        matched = False
    elif logic == "AND":
        matched = len(hits) == len([k for k in keywords if _safe_lower(k).strip()])
    else:
        matched = len(hits) > 0

    score = float(len(hits))
    # Optional: blend with AI semantic relevance when AI_NARRATIVES_SEMANTIC_SCORE is True
    try:
        from configs.settings import settings
        if getattr(settings, "AI_NARRATIVES_SEMANTIC_SCORE", False) and matched:
            ai_score = _narrative_semantic_score(rule, doc)
            if ai_score is not None:
                norm_keyword = min(1.0, score / max(1, len(keywords)))
                score = 0.6 * norm_keyword + 0.4 * ai_score
    except Exception as e:
        logger.debug("Narrative semantic score skip: %s", e)

    evidence = {
        "rule_id": rule.id,
        "matched_keywords": hits,
        "logic": logic,
        "fields": fields,
        "document_id": doc.id,
        "source": doc.source,
        "published_at": doc.published_at.isoformat() if doc.published_at else None,
    }
    return NarrativeMatch(matched=matched, score=score, evidence=evidence)


def _narrative_semantic_score(rule: NarrativeRule, doc: Document) -> Optional[float]:
    """AI-based relevance 0.0-1.0 for document vs rule theme. Returns None on failure."""
    try:
        from core.ai import get_ai_cfg
        from core.ai.client import AIClient, _extract_json
        from configs.settings import settings

        theme = (rule.name or "") + " " + " ".join(
            str(k) for k in ((rule.rule_json or {}).get("keywords") or [])[:10]
        )
        snippet = f"{doc.title or ''}\n{(doc.content or '')[:1500]}"
        cfg = get_ai_cfg(settings)
        client = AIClient(cfg)
        system = "أعد JSON فقط: {\"relevance\": 0.0-1.0} حيث relevance = درجة صلة النص بموضوع/السردية."
        user = f"الموضوع/السردية: {theme[:300]}\n\nالنص:\n{snippet[:1200]}\n\nأعد relevance (رقم فقط بين 0 و 1)."

        raw = client._call(system=system, user=user)
        try:
            payload = _extract_json(raw)
            data = json.loads(payload)
            relevance = float(data.get("relevance"))
            return max(0.0, min(1.0, relevance))
        except Exception:
            pass

        return _parse_relevance_from_text(raw)
    except Exception as e:
        logger.debug("_narrative_semantic_score failed: %s", e)
        return None


def _parse_relevance_from_text(raw: Any) -> Optional[float]:
    txt = str(raw or "").replace(",", ".")

    m01 = re.search(r"(?<!\d)(?:0(?:\.\d+)?|1(?:\.0+)?)(?!\d)", txt)
    if m01:
        return max(0.0, min(1.0, float(m01.group(0))))

    mp = re.search(r"(?<!\d)(\d{1,3}(?:\.\d+)?)\s*%", txt)
    if mp:
        return max(0.0, min(1.0, float(mp.group(1)) / 100.0))

    mn = re.search(r"-?\d+(?:\.\d+)?", txt)
    if mn:
        v = float(mn.group(0))
        if 0.0 <= v <= 1.0:
            return v
        if 1.0 < v <= 100.0:
            return v / 100.0
        return 1.0 if v > 100.0 else 0.0

    return None


def run_narratives(
    session: Session,
    *,
    hours: int = 24,
    limit_docs: int = 2000,
) -> Dict[str, Any]:
    """Scan recent documents against enabled narrative rules and create hits."""
    since = datetime.utcnow() - timedelta(hours=int(hours))
    rules = session.query(NarrativeRule).filter(NarrativeRule.is_enabled == True).all()  # noqa: E712
    if not rules:
        return {"rules": 0, "documents": 0, "hits_created": 0, "since": since.isoformat()}

    docs = (
        session.query(Document)
        .filter(Document.published_at >= since)
        .order_by(Document.published_at.desc())
        .limit(limit_docs)
        .all()
    )

    created = 0
    for rule in rules:
        for doc in docs:
            match = evaluate_rule(rule, doc)
            if not match.matched:
                continue
            existing = (
                session.query(NarrativeHit)
                .filter(NarrativeHit.rule_id == rule.id)
                .filter(NarrativeHit.document_id == doc.id)
                .first()
            )
            if existing:
                continue
            session.add(
                NarrativeHit(
                    rule_id=rule.id,
                    document_id=doc.id,
                    hit_time=doc.published_at or datetime.utcnow(),
                    score=float(match.score),
                    evidence_json=match.evidence,
                )
            )
            created += 1

    session.flush()
    return {"rules": len(rules), "documents": len(docs), "hits_created": created, "since": since.isoformat()}

