"""
Seed Early Warning Thresholds
تهيئة عتبات افتراضية للإنذار المبكر (P2) للتعلّم والوضع المحلي.
"""

from __future__ import annotations

from typing import Dict

from configs.settings import settings
from core.logging_config import get_logger
from core.storage.database import EarlyWarningThreshold, get_database_engine, get_session_factory

logger = get_logger(__name__)


def _default_thresholds() -> Dict[str, float]:
    """
    Default thresholds tuned for demo usage.

    Notes:
    - These are *starting points*; adjust based on your data volume.
    - The engine reads them as {metric: value}.
    """
    return {
        # Generic anomaly/spike sensitivity
        "anomaly_deviation_threshold": 2.0,
        "spike_zscore_threshold": 2.5,
        # Time windows
        "spike_time_window_hours": 6.0,
        "trend_window_hours": 24.0,
        # Minimum activity to consider
        "min_docs_for_detection": 10.0,
        # Geographic spread / key actor heuristics
        "geo_spread_min_regions": 3.0,
        "key_actor_min_mentions": 5.0,
    }


def seed_default_thresholds() -> int:
    """
    Seed global thresholds if table is empty.

    Returns:
        int: number of thresholds inserted
    """
    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()
    try:
        existing = (
            session.query(EarlyWarningThreshold)
            .filter(EarlyWarningThreshold.scope == "global")
            .filter(EarlyWarningThreshold.scope_value == None)  # noqa: E711
            .count()
        )
        if existing > 0:
            return 0

        created = 0
        for metric, value in _default_thresholds().items():
            session.add(
                EarlyWarningThreshold(
                    scope="global",
                    scope_value=None,
                    metric=str(metric),
                    value=float(value),
                    is_enabled=True,
                )
            )
            created += 1
        session.commit()
        logger.info("✅ Seeded %d default early-warning thresholds", created)
        return created
    except Exception as exc:
        session.rollback()
        logger.warning("⚠️ Failed to seed early-warning thresholds: %s", exc)
        return 0
    finally:
        session.close()

