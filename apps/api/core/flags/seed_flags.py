"""
Seed Content Flags
تهيئة Flags افتراضية للتعلّم (P2).

ملاحظة: نُنشئ Flags مرتبطة بأحدث مستندات حتى تظهر مباشرة في الواجهة.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, Optional

from configs.settings import settings
from core.logging_config import get_logger
from core.storage.database import ContentFlag, Document, get_database_engine, get_session_factory

logger = get_logger(__name__)


def _pick_recent_document_id(session) -> Optional[str]:
    try:
        row = session.query(Document.id).order_by(Document.published_at.desc()).first()
        return row[0] if row else None
    except Exception:
        return None


def seed_demo_flags(limit: int = 3) -> int:
    """
    Seed a few demo flags (only if none exist).
    """
    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()
    try:
        existing = session.query(ContentFlag).count()
        if existing > 0:
            return 0

        doc_id = _pick_recent_document_id(session)
        if not doc_id:
            return 0

        demo: Dict[str, Dict[str, Any]] = {
            "misinfo": {"severity": 4, "rationale_text": "مراجعة: قد يحتوي ادعاءات غير موثقة."},
            "narrative": {"severity": 3, "rationale_text": "مراجعة: تكرار سردية معينة."},
            "propaganda": {"severity": 3, "rationale_text": "مراجعة: لغة دعائية/تحريضية محتملة."},
        }

        created = 0
        for flag_type, meta in list(demo.items())[: max(0, int(limit))]:
            session.add(
                ContentFlag(
                    object_type="document",
                    object_id=str(doc_id),
                    flag_type=flag_type,
                    severity=int(meta.get("severity", 3)),
                    status="open",
                    rationale_text=meta.get("rationale_text"),
                    evidence_json={"seeded": True, "created_at": datetime.utcnow().isoformat()},
                    created_by="local",
                )
            )
            created += 1

        session.commit()
        logger.info("✅ Seeded %d demo flags", created)
        return created
    except Exception as exc:
        session.rollback()
        logger.warning("⚠️ Failed to seed demo flags: %s", exc)
        return 0
    finally:
        session.close()

