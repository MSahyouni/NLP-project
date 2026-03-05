"""
Seed Narrative Rules
تهيئة قواعد سرديات افتراضية (P2) للتعلّم والوضع المحلي.
"""

from __future__ import annotations

from typing import Any, Dict, List

from configs.settings import settings
from core.logging_config import get_logger
from core.storage.database import NarrativeRule, get_database_engine, get_session_factory

logger = get_logger(__name__)


def _default_rules() -> List[Dict[str, Any]]:
    return [
        {
            "name": "سردية: إنكار/تشكيك",
            "description": "رصد خطاب الإنكار/التشكيك: مفبرك/غير صحيح/مزعوم…",
            "time_window_hours": 72,
            "is_enabled": True,
            "rule_json": {
                "keywords": ["مفبرك", "غير صحيح", "مزاعم", "مزعوم", "كذب", "تضليل"],
                "keyword_fields": "both",
                "logic": "OR",
            },
        },
        {
            "name": "سردية: تحريض/كراهية",
            "description": "مؤشرات خطاب تحريضي/كراهية (للمراجعة البشرية).",
            "time_window_hours": 168,
            "is_enabled": True,
            "rule_json": {
                "keywords": ["خونة", "اقتل", "أباد", "تطهير", "انتقام", "سحق"],
                "keyword_fields": "both",
                "logic": "OR",
            },
        },
        {
            "name": "سردية: ذعر/تهويل",
            "description": "لغة تهويل وإثارة ذعر: كارثة/انهيار/نهاية…",
            "time_window_hours": 48,
            "is_enabled": True,
            "rule_json": {
                "keywords": ["كارثة", "انهيار", "نهاية", "هلاك", "فوضى", "مرعب"],
                "keyword_fields": "both",
                "logic": "OR",
            },
        },
        {
            "name": "سردية: مؤامرة",
            "description": "مفردات مؤامرة: مخطط/مؤامرة/جهات خارجية…",
            "time_window_hours": 168,
            "is_enabled": True,
            "rule_json": {
                "keywords": ["مؤامرة", "مخطط", "جهات خارجية", "تآمر", "عملاء"],
                "keyword_fields": "both",
                "logic": "OR",
            },
        },
    ]


def seed_default_narrative_rules() -> int:
    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()
    created = 0
    try:
        existing_names = {r[0] for r in session.query(NarrativeRule.name).all() if r and r[0]}
        for spec in _default_rules():
            if spec["name"] in existing_names:
                continue
            session.add(
                NarrativeRule(
                    name=spec["name"],
                    description=spec.get("description"),
                    rule_json=spec.get("rule_json") or {},
                    time_window_hours=int(spec.get("time_window_hours", 24)),
                    is_enabled=bool(spec.get("is_enabled", True)),
                )
            )
            created += 1
        if created:
            session.commit()
            logger.info("✅ Seeded %d default narrative rules", created)
        else:
            session.rollback()
        return created
    except Exception as exc:
        session.rollback()
        logger.warning("⚠️ Failed to seed narrative rules: %s", exc)
        return 0
    finally:
        session.close()

