"""
Migration: ربط المستندات الموجودة بجدول المصادر (تعبئة source_id).
One-time script to link existing documents to sources table by domain.
"""

import sys
import os
from urllib.parse import urlparse

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import logging
from core.storage.database import get_database_engine, get_session_factory, Document
from configs.settings import settings
from configs.rss_countries import get_source_info
from core.ingestion.source_manager import SourceManager, SourceType, SourceTag

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def _domain_from_url(url: str) -> str:
    """استخراج النطاق من URL (بدون www.) للمقارنة."""
    if not url or not url.strip():
        return ""
    try:
        parsed = urlparse(url.strip())
        host = (parsed.netloc or "").lower()
        if host.startswith("www."):
            host = host[4:]
        return host
    except Exception:
        return ""


def run():
    """ربط المستندات التي source_id فيها NULL بجدول sources حسب نطاق source_url."""
    feed_urls = getattr(settings, "RSS_SOURCES", None) or []
    if not feed_urls:
        logger.warning("RSS_SOURCES فارغ؛ لا يوجد ما يُحدّث.")
        return 0

    # بناء خريطة نطاق -> (rss_url, source_info) ثم الحصول على source_id من جدول sources
    source_manager = SourceManager()
    domain_to_source_id = {}
    for feed_url in feed_urls:
        domain = _domain_from_url(feed_url)
        if not domain:
            continue
        source_info = get_source_info(feed_url)
        try:
            ns = source_manager.get_or_create_source(
                name=source_info.get("name") or "RSS",
                url=feed_url,
                source_type=SourceType.RSS,
                source_tag=SourceTag.MEDIA,
                trust_score=0.5,
                language=source_info.get("language") or "ar",
            )
            sid = getattr(ns, "id", None)
            if sid:
                domain_to_source_id[domain] = sid
        except Exception as e:
            logger.warning("تخطي مصدر %s: %s", feed_url[:50], e)
    logger.info("تم تحميل %d مصدر (نطاق -> source_id).", len(domain_to_source_id))

    engine = get_database_engine(settings.DATABASE_URL)
    session_factory = get_session_factory(engine)
    updated = 0
    skipped = 0

    with session_factory() as session:
        try:
            # مستندات فقط التي source_id فيها NULL
            docs = session.query(Document).filter(Document.source_id == None).all()
            total = len(docs)
            logger.info("عدد المستندات ذات source_id فارغ: %d", total)
            for doc in docs:
                if not (doc.source_url and doc.source_url.strip()):
                    skipped += 1
                    continue
                doc_domain = _domain_from_url(doc.source_url)
                sid = domain_to_source_id.get(doc_domain)
                if not sid:
                    skipped += 1
                    continue
                try:
                    doc.source_id = sid
                    updated += 1
                    if updated <= 5 or updated % 500 == 0:
                        logger.info("ربط المستند: id=%s domain=%s -> source_id=%s", doc.id, doc_domain, sid[:8])
                except Exception as e:
                    logger.warning("خطأ عند تحديث doc %s: %s", getattr(doc, "id", "?"), e)
            session.commit()
            logger.info("تم الربط: %d مستند، تخطي %d", updated, skipped)
            return updated
        except Exception as e:
            session.rollback()
            logger.error("فشل الهجرة: %s", e, exc_info=True)
            raise


if __name__ == "__main__":
    try:
        n = run()
        print("\n" + "=" * 60)
        print("تم ربط %d مستند بجدول المصادر بنجاح." % n)
        print("=" * 60)
        sys.exit(0)
    except Exception as e:
        print("\nفشل السكربت: %s" % e)
        sys.exit(1)
