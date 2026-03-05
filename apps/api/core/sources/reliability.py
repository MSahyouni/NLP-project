"""
Deterministic source reliability scoring helpers (P0-2).

We preserve legacy semantics:
- `trust_score` remains the primary 0.0–1.0 signal.
- `reliability_grade` is a human-friendly profile field (A–F) that can
  optionally be used to set/derive trust_score.
"""

from __future__ import annotations

from typing import Any, Optional


def grade_from_trust_score(trust_score: float) -> str:
    """
    Map trust_score (0.0–1.0) to grade A–F.
    """
    try:
        x = float(trust_score)
    except Exception:
        x = 0.5

    if x >= 0.85:
        return "A"
    if x >= 0.70:
        return "B"
    if x >= 0.55:
        return "C"
    if x >= 0.40:
        return "D"
    if x >= 0.25:
        return "E"
    return "F"


def trust_score_from_grade(grade: str) -> float:
    """
    Representative midpoint trust_score for a given grade.
    """
    g = (grade or "").strip().upper()
    mapping = {
        "A": 0.90,
        "B": 0.77,
        "C": 0.62,
        "D": 0.47,
        "E": 0.32,
        "F": 0.10,
    }
    if g not in mapping:
        raise ValueError("Invalid reliability_grade (expected A-F)")
    return mapping[g]


def effective_trust_score(source: Any) -> float:
    """
    Compute effective trust score for a Source-like object.

    Rules:
    - If trust_score is present -> use it
    - Else if reliability_grade exists -> convert grade
    - Else fallback 0.5
    """
    if source is None:
        return 0.5

    trust = getattr(source, "trust_score", None)
    if trust is not None:
        try:
            return float(trust)
        except Exception:
            pass

    grade = getattr(source, "reliability_grade", None)
    if grade:
        try:
            return trust_score_from_grade(str(grade))
        except Exception:
            return 0.5

    return 0.5

