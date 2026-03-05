"""
P2: Configurable thresholds for Early Warning System.
"""

from __future__ import annotations

from typing import Dict, Optional

from sqlalchemy.orm import Session

from core.logging_config import get_logger
from core.storage.database import EarlyWarningThreshold

logger = get_logger(__name__)


def load_thresholds(
    session: Session,
    *,
    scope: str = "global",
    scope_value: Optional[str] = None,
) -> Dict[str, float]:
    """
    Load enabled thresholds as {metric: value}.
    Scope is additive: global thresholds can be merged with category/region by caller.
    """
    q = session.query(EarlyWarningThreshold).filter(EarlyWarningThreshold.is_enabled == True)  # noqa: E712
    q = q.filter(EarlyWarningThreshold.scope == scope)
    if scope_value is None:
        q = q.filter(EarlyWarningThreshold.scope_value == None)  # noqa: E711
    else:
        q = q.filter(EarlyWarningThreshold.scope_value == scope_value)

    rows = q.all()
    out: Dict[str, float] = {}
    for r in rows:
        try:
            out[str(r.metric)] = float(r.value)
        except Exception:
            continue
    return out

