"""
Normalization utilities for entity intelligence (P0-1).
Deterministic and explainable (rule-based).
"""

from __future__ import annotations

import re
from typing import Optional


_AR_DIACRITICS_RE = re.compile(r"[\u064B-\u0652\u0670]")
_PUNCT_RE = re.compile(r"[^\w\u0600-\u06FF\s]+", re.UNICODE)


def normalize_arabic(text: str) -> str:
    """
    Basic Arabic normalization:
    - Remove diacritics
    - Normalize alef forms
    - Normalize taa marbuta/yaa forms lightly
    """
    if not text:
        return ""
    t = text
    t = _AR_DIACRITICS_RE.sub("", t)
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا")
    t = t.replace("ى", "ي")
    t = t.replace("ة", "ه")
    return t


def normalize_name(name: Optional[str]) -> str:
    """
    Normalize an entity name for matching/dedup:
    - Trim
    - Lowercase (for latin)
    - Remove punctuation
    - Collapse whitespace
    - Apply light Arabic normalization
    """
    if not name:
        return ""
    t = name.strip()
    t = _PUNCT_RE.sub(" ", t)
    t = normalize_arabic(t)
    t = t.lower()
    t = " ".join(t.split())
    return t


def jaccard_similarity(a: str, b: str) -> float:
    """
    Token-based Jaccard similarity over normalized names.
    """
    na = normalize_name(a)
    nb = normalize_name(b)
    if not na or not nb:
        return 0.0
    sa = set(na.split())
    sb = set(nb.split())
    if not sa or not sb:
        return 0.0
    inter = len(sa & sb)
    union = len(sa | sb)
    return inter / union if union else 0.0

