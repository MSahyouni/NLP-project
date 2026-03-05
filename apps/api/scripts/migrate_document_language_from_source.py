"""
Migration: تحديث حقل language للمستندات الموجودة حسب مصدرها من rss_countries.
One-time script to fix document language based on RSS source (e.g. JPost -> en).
"""

import sys
import os
from urllib.parse import urlparse

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import logging
from core.storage.database import get_database_engine, get_session_factory, Document
from configs.settings import settings
from configs.rss_countries import get_source_info

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# لغات معتمدة للعرض (توافق واجهة وقواعد الجودة)
ALLOWED_LANGUAGES = ("ar", "en", "fr", "es", "tr")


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
    """تحديث language للمستندات حسب مصدر RSS."""
    feed_urls = getattr(settings, "RSS_SOURCES", None) or []
    if not feed_urls:
        logger.warning("RSS_SOURCES فارغ في الإعدادات؛ لا يوجد ما يُحدّث.")
        return 0

    # بناء خريطة: نطاق المصدر -> لغة
    domain_to_lang = {}
    for feed_url in feed_urls:
        info = get_source_info(feed_url)
        lang = (info.get("language") or "ar").strip().lower()
        if lang not in ALLOWED_LANGUAGES:
            lang = "ar"
        domain = _domain_from_url(feed_url)
        if domain:
            domain_to_lang[domain] = lang
    logger.info("تم تحميل %d مصدر RSS للغات.", len(domain_to_lang))

    engine = get_database_engine(settings.DATABASE_URL)
    session_factory = get_session_factory(engine)
    updated = 0
    skipped = 0
    errors = 0

    with session_factory() as session:
        try:
            docs = session.query(Document).all()
            total = len(docs)
            logger.info("عدد المستندات: %d", total)
            for doc in docs:
                if not (doc.source_url and doc.source_url.strip()):
                    skipped += 1
                    continue
                doc_domain = _domain_from_url(doc.source_url)
                if not doc_domain:
                    skipped += 1
                    continue
                new_lang = domain_to_lang.get(doc_domain)
                if not new_lang:
                    skipped += 1
                    continue
                if doc.language == new_lang:
                    skipped += 1
                    continue
                try:
                    doc.language = new_lang
                    updated += 1
                    if updated <= 5 or updated % 500 == 0:
                        logger.info("تحديث language: doc_id=%s source_url~%s -> %s", doc.id, doc_domain, new_lang)
                except Exception as e:
                    errors += 1
                    logger.warning("خطأ عند تحديث doc %s: %s", getattr(doc, "id", "?"), e)
            session.commit()
            logger.info("تم التحديث: %d مستند، تخطي %d، أخطاء %d", updated, skipped, errors)
            return updated
        except Exception as e:
            session.rollback()
            logger.error("فشل الهجرة: %s", e, exc_info=True)
            raise


if __name__ == "__main__":
    try:
        n = run()
        print("\n" + "=" * 60)
        print("تم تحديث لغة %d مستند بنجاح." % n)
        print("=" * 60)
        sys.exit(0)
    except Exception as e:
        print("\nفشل السكربت: %s" % e)
        sys.exit(1)
