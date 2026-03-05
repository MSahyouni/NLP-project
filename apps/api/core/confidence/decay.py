"""
P1: Confidence decay over time (deterministic).
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional, Tuple


def confidence_decay(
    base_confidence: float,
    *,
    last_updated: Optional[datetime],
    now: Optional[datetime] = None,
    half_life_hours: float = 72.0,
) -> Tuple[float, float]:
    """
    Exponential decay: c * 0.5^(age/half_life)

    Args:
        base_confidence: 0..100
        last_updated: reference time for staleness
        now: current time (UTC naive)
        half_life_hours: hours for confidence to halve

    Returns:
        (decayed_confidence_0_100, staleness_hours)
    """
    try:
        c = float(base_confidence)
    except Exception:
        c = 0.0
    if c < 0:
        c = 0.0
    if c > 100:
        c = 100.0

    if now is None:
        now = datetime.utcnow()
    if last_updated is None:
        return c, 0.0

    try:
        age_hours = max((now - last_updated).total_seconds() / 3600.0, 0.0)
    except Exception:
        age_hours = 0.0

    hl = float(half_life_hours) if half_life_hours else 72.0
    if hl <= 0:
        return c, age_hours

    decayed = c * (0.5 ** (age_hours / hl))
    if decayed < 0:
        decayed = 0.0
    if decayed > 100:
        decayed = 100.0
    return decayed, age_hours

