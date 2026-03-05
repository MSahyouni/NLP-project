"""
Seed Sources
تهيئة مصادر RSS في قاعدة البيانات (للوضع المحلي/التطوير)
"""

from __future__ import annotations

from urllib.parse import urlparse
from typing import Iterable

from configs.settings import settings
from core.logging_config import get_logger
from core.storage.database import get_database_engine, get_session_factory, Source
from core.ingestion.source_manager import SourceManager, SourceType, SourceTag

logger = get_logger(__name__)


def _pretty_name_from_feed_url(feed_url: str) -> str:
    try:
        host = urlparse(feed_url).netloc or ""
        host = host.replace("www.", "")
        return host or "rss"
    except Exception:
        return "rss"


def seed_rss_sources_from_settings() -> int:
    """
    Ensure RSS sources exist in DB based on settings.RSS_SOURCES.

    Returns:
        int: number of seed attempts (urls processed)
    """
    rss_urls: Iterable[str] = getattr(settings, "RSS_SOURCES", []) or []

    # 1) Remove legacy/buggy sources with empty url (created when feed_url was missing).
    try:
        engine = get_database_engine(settings.DATABASE_URL)
        Session = get_session_factory(engine)
        session = Session()
        try:
            bad = (
                session.query(Source)
                .filter((Source.url == "") | (Source.url.is_(None)))
                .all()
            )
            if bad:
                names = [s.name or s.id or "?" for s in bad]
                for s in bad:
                    session.delete(s)
                session.commit()
                logger.info("🧹 Removed %d source(s) with empty url: %s", len(bad), ", ".join(names))
        finally:
            session.close()
    except Exception as exc:
        logger.warning("⚠️ Failed to cleanup empty-url sources: %s", exc)

    # 2) Seed RSS sources from settings
    sm = SourceManager()
    count = 0
    for u in rss_urls:
        u = (u or "").strip()
        if not u:
            continue
        count += 1
        try:
            sm.get_or_create_source(
                name=_pretty_name_from_feed_url(u),
                url=u,
                source_type=SourceType.RSS,
                source_tag=SourceTag.MEDIA,
                trust_score=0.5,
            )
        except Exception as exc:
            logger.warning("⚠️ Failed seeding source url=%s err=%s", u, exc)
    logger.info("✅ Seeded RSS sources from settings (%d urls)", count)
    return count

