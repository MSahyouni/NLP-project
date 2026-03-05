"""
Entity extraction service (P0-1).

Primary: when AI_ENTITY_EXTRACTION_USE_AI is True, uses AI NER (core.entities.ai_entity_extractor).
Fallback: deterministic/rule-based implementation below (same interface).
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from typing import Iterable, List, Literal

from core.entities.normalization import normalize_name

logger = logging.getLogger(__name__)

EntityType = Literal["person", "org", "location"]


@dataclass(frozen=True)
class ExtractedMention:
    entity_type: EntityType
    canonical_name: str
    span_text: str
    start_offset: int
    end_offset: int
    confidence: float


_EN_PROPER_NOUN_RE = re.compile(r"\b[A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,3}\b")

# Arabic patterns (lightweight heuristics)
_AR_PERSON_TITLES_RE = re.compile(
    r"(?:\b|^)(الرئيس|الوزير|الدكتور|الشيخ|السيد|السيده)\s+([^\n\r\t]{2,60})"
)
_AR_ORG_HINTS = ("حزب", "جماعه", "تنظيم", "قوات", "جيش", "وزاره", "هيئه", "مجلس", "حركه")
_AR_LOC_HINTS = ("مدينه", "محافظه", "ولايه", "منطقه", "بلده", "قريه")

# Small seed lists (P0: deterministic)
_COMMON_AR_LOCATIONS = {
    "سوريا",
    "دمشق",
    "حلب",
    "اللاذقيه",
    "حمص",
    "حماه",
    "درعا",
    "العراق",
    "لبنان",
    "تركيا",
    "ايران",
    "اسرائيل",
    "فلسطين",
}

_KNOWN_ORGS = {"UN", "NATO", "EU", "ISIS", "WHO"}


def _guess_type_from_name(name: str) -> EntityType:
    n = normalize_name(name)
    if not n:
        return "org"
    if any(h in n for h in _AR_LOC_HINTS) or n in {normalize_name(x) for x in _COMMON_AR_LOCATIONS}:
        return "location"
    if any(h in n for h in _AR_ORG_HINTS):
        return "org"
    # English acronyms / common orgs
    if name.strip() in _KNOWN_ORGS:
        return "org"
    if re.search(r"\b(inc|corp|ltd|llc|ministry|agency|army)\b", n):
        return "org"
    # default: person (safer for "John Doe" style)
    if len(n.split()) >= 2:
        return "person"
    return "org"


def extract_mentions(text: str, *, max_mentions: int = 50) -> List[ExtractedMention]:
    """
    Extract entity mentions from raw document text.
    When AI_ENTITY_EXTRACTION_USE_AI is True, uses AI NER first; on failure or disable, uses rule-based.
    """
    if not text:
        return []
    try:
        from configs.settings import settings
        if getattr(settings, "AI_ENTITY_EXTRACTION_USE_AI", False):
            from core.entities.ai_entity_extractor import extract_mentions_ai
            ai_mentions = extract_mentions_ai(text, max_mentions=max_mentions)
            if ai_mentions:
                return ai_mentions
    except Exception as e:
        logger.debug("AI entity extraction skipped, using rule-based: %s", e)

    mentions: List[ExtractedMention] = []

    def _add(entity_type: EntityType, span: str, start: int, end: int, conf: float) -> None:
        canon = span.strip()
        if not canon:
            return
        mentions.append(
            ExtractedMention(
                entity_type=entity_type,
                canonical_name=canon,
                span_text=span,
                start_offset=start,
                end_offset=end,
                confidence=conf,
            )
        )

    # English proper nouns
    for m in _EN_PROPER_NOUN_RE.finditer(text):
        span = m.group(0)
        et = _guess_type_from_name(span)
        _add(et, span, m.start(), m.end(), conf=0.55)
        if len(mentions) >= max_mentions:
            return _dedup_mentions(mentions)[:max_mentions]

    # Arabic title-based person pattern
    for m in _AR_PERSON_TITLES_RE.finditer(text):
        # Use the name group as canonical, but keep full span for mention
        span = m.group(0)
        name = m.group(2).strip()
        # limit name length to avoid greedy matches
        name = name.split("،")[0].split(".")[0].strip()
        if name:
            _add("person", name, m.start(2), m.start(2) + len(name), conf=0.6)
        if len(mentions) >= max_mentions:
            return _dedup_mentions(mentions)[:max_mentions]

    # Arabic location seed matches (simple substring scans)
    lowered = normalize_name(text)
    for loc in _COMMON_AR_LOCATIONS:
        nloc = normalize_name(loc)
        if not nloc:
            continue
        # naive find in original text (best-effort; offsets approximate if normalization differs)
        idx = text.find(loc)
        if idx != -1:
            _add("location", loc, idx, idx + len(loc), conf=0.65)
            if len(mentions) >= max_mentions:
                return _dedup_mentions(mentions)[:max_mentions]

    return _dedup_mentions(mentions)[:max_mentions]


def _dedup_mentions(mentions: Iterable[ExtractedMention]) -> List[ExtractedMention]:
    """
    Deduplicate by (type, normalized canonical, start_offset, end_offset).
    Keeps the highest confidence mention for a given key.
    """
    best = {}
    for m in mentions:
        key = (m.entity_type, normalize_name(m.canonical_name), m.start_offset, m.end_offset)
        prev = best.get(key)
        if prev is None or m.confidence > prev.confidence:
            best[key] = m
    return list(best.values())

