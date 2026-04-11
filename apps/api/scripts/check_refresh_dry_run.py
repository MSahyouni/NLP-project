"""
تشغيل جلب RSS فقط (بدون إدراج) لمعرفة كم مستند يُجلب وكم منها جديد.
استخدام: من مجلد المشروع وباستخدام .venv:
    Windows: .venv\Scripts\python apps/api/scripts/check_refresh_dry_run.py
    Linux/macOS: .venv/bin/python apps/api/scripts/check_refresh_dry_run.py
"""
import os
import sys
import time

# جعل جذر المشروع في المسار

API_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if API_DIR not in sys.path:
    sys.path.insert(0, API_DIR)

from scripts.venv_guard import require_venv

require_venv()
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def main():
    from configs.settings import settings
    from core.storage.database import get_database_engine, get_session_factory, Document
    from core.ingestion.unified_manager import UnifiedIngestionManager

    print("جاري جلب الأخبار من RSS (بدون إدراج)...")
    t0 = time.time()
    rss_urls = getattr(settings, "RSS_SOURCES", None) or []
    if not rss_urls:
        print("لا توجد مصادر RSS في الإعدادات.")
        return

    limit = getattr(settings, "RSS_LIMIT_PER_SOURCE", 50)
    hours = getattr(settings, "RSS_HOURS_BACK", 168)

    manager = UnifiedIngestionManager()
    documents = manager.fetch_all(
        rss_urls=rss_urls,
        limit_per_source=limit,
        hours_back=hours,
    )
    total_fetched = len(documents) if documents else 0

    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()
    try:
        existing_urls = {url for (url,) in session.query(Document.source_url).all() if url}
        new_urls = [d.source_url for d in (documents or []) if d.source_url and d.source_url not in existing_urls]
        would_insert = len(new_urls)
    finally:
        session.close()

    elapsed = time.time() - t0
    print(f"  المجلوب من RSS: {total_fetched}")
    print(f"  موجود مسبقاً في DB: {total_fetched - would_insert}")
    print(f"  سيُدرج لو شغّلت التحديث الكامل: {would_insert}")
    print(f"  الوقت: {elapsed:.1f}s")
    if would_insert == 0 and total_fetched > 0:
        print("  → جميع الأخبار المجلوبة موجودة مسبقاً. شغّل التحديث لاحقاً أو دورياً.")

if __name__ == "__main__":
    main()
