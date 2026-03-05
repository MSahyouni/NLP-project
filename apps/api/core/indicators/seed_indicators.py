"""
Seed Indicators
تهيئة مؤشرات افتراضية (I&W) للتعلم والوضع المحلي.
"""

from __future__ import annotations

from typing import Any, Dict, List

from configs.settings import settings
from core.logging_config import get_logger
from core.storage.database import Indicator, get_database_engine, get_session_factory

logger = get_logger(__name__)


def _default_indicators() -> List[Dict[str, Any]]:
    # قواعد بسيطة تعتمد على keywords فقط لضمان أنها تعمل حتى لو NER غير متوفر.
    return [
        {
            "name": "هجمات/انفجارات",
            "description": "رصد مؤشرات انفجار/تفجير/عبوة ناسفة.",
            "severity": 5,
            "time_window_hours": 24,
            "is_enabled": True,
            "rule_json": {
                "keywords": ["انفجار", "تفجير", "عبوة", "عبوة ناسفة", "تفجير انتحاري"],
                "keyword_fields": "both",
                "logic": "OR",
            },
        },
        {
            "name": "قصف/غارات",
            "description": "رصد قصف/غارات/صواريخ/طيران.",
            "severity": 4,
            "time_window_hours": 24,
            "is_enabled": True,
            "rule_json": {
                "keywords": ["قصف", "غارة", "صاروخ", "طيران", "مسيرة", "درون"],
                "keyword_fields": "both",
                "logic": "OR",
            },
        },
        {
            "name": "احتجاجات/مظاهرات",
            "description": "رصد احتجاجات/تظاهرات/إضرابات.",
            "severity": 3,
            "time_window_hours": 48,
            "is_enabled": True,
            "rule_json": {
                "keywords": ["احتجاج", "مظاهرة", "تظاهرة", "إضراب", "اعتصام"],
                "keyword_fields": "both",
                "logic": "OR",
            },
        },
        {
            "name": "اختطاف/اغتيال",
            "description": "رصد اختطاف/اغتيال/قتل.",
            "severity": 5,
            "time_window_hours": 72,
            "is_enabled": True,
            "rule_json": {
                "keywords": ["اختطاف", "خطف", "اغتيال", "قتل", "إعدام"],
                "keyword_fields": "both",
                "logic": "OR",
            },
        },
        {
            "name": "نزوح/لاجئون",
            "description": "رصد نزوح/تهجير/لاجئين.",
            "severity": 3,
            "time_window_hours": 168,
            "is_enabled": True,
            "rule_json": {
                "keywords": ["نزوح", "تهجير", "لاجئون", "مخيم", "إيواء"],
                "keyword_fields": "both",
                "logic": "OR",
            },
        },
        {
            "name": "هجوم سيبراني",
            "description": "رصد اختراقات/هجمات سيبرانية وتسريب بيانات.",
            "severity": 4,
            "time_window_hours": 168,
            "is_enabled": True,
            "rule_json": {
                "keywords": ["اختراق", "هجوم سيبراني", "تسريب", "تسريب بيانات", "ransomware"],
                "keyword_fields": "both",
                "logic": "OR",
            },
        },
    ]


def seed_default_indicators() -> int:
    """
    Seed default indicators if none exist (or add missing by name).

    Returns:
        int: number of indicators inserted
    """
    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()
    created = 0
    try:
        existing_names = {r[0] for r in session.query(Indicator.name).all() if r and r[0]}
        for spec in _default_indicators():
            if spec["name"] in existing_names:
                continue
            session.add(
                Indicator(
                    name=spec["name"],
                    description=spec.get("description"),
                    severity=int(spec.get("severity", 3)),
                    rule_json=spec.get("rule_json") or {},
                    time_window_hours=int(spec.get("time_window_hours", 24)),
                    is_enabled=bool(spec.get("is_enabled", True)),
                )
            )
            created += 1
        if created:
            session.commit()
            logger.info("✅ Seeded %d default indicators", created)
        else:
            session.rollback()
        return created
    except Exception as exc:
        session.rollback()
        logger.warning("⚠️ Failed to seed indicators: %s", exc)
        return 0
    finally:
        session.close()

