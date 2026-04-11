"""
جلب الأخبار من مصادر RSS
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from scripts.venv_guard import require_venv

require_venv()

from datetime import datetime
from core.ingestion.unified_manager import UnifiedIngestionManager
from core.storage.database import get_database_engine, get_session_factory, Document
from configs.settings import settings
import logging

logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')

def fetch_news():
    print("=" * 60)
    print("جلب الأخبار من مصادر RSS")
    print("=" * 60)
    print(f"الوقت: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
    
    # استخدام Unified Manager
    unified_manager = UnifiedIngestionManager()
    
    print(f"عدد المصادر: {len(settings.RSS_SOURCES)}\n")
    
    # جلب البيانات (من آخر 48 ساعة فقط)
    print("⏳ جاري جلب الأخبار (من آخر 48 ساعة)...")
    documents = unified_manager.fetch_all(
        rss_urls=settings.RSS_SOURCES if settings.RSS_SOURCES else [],
        limit_per_source=20,
        hours_back=48
    )
    
    if not documents:
        print("\n❌ لم يتم جلب أي مستندات")
        return
    
    print(f"\n✅ تم جلب {len(documents)} مستند")
    
    # عرض عينة
    print("\n📰 عينة من الأخبار المجلوبة:")
    for i, doc in enumerate(documents[:5], 1):
        title = doc.title[:70] if doc.title else '—'
        source = doc.source or '—'
        print(f"  {i}. [{source}] {title}")
    
    # حفظ في قاعدة البيانات
    print("\n💾 جاري حفظ المستندات...")
    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()
    
    try:
        saved_count = 0
        skipped_count = 0
        rejected_count = 0
        
        existing_urls = {
            url for (url,) in session.query(Document.source_url).all() if url
        }
        
        for doc in documents:
            # التحقق من التكرار
            if doc.source_url and doc.source_url in existing_urls:
                skipped_count += 1
                continue
            
            # التحقق من الجودة (إذا لم يتم فحصها مسبقاً)
            quality_flags = doc.metadata.get('quality_flags', [])
            if 'excluded_category' in quality_flags:
                rejected_count += 1
                continue
            
            # حفظ المستند
            db_doc = Document(
                id=doc.id,
                title=doc.title or "",
                content=doc.content or "",
                source=doc.source or "RSS",
                source_id=doc.metadata.get('source_id'),
                source_url=doc.source_url or "",
                content_hash=doc.metadata.get('content_hash'),
                published_at=doc.published_at or datetime.utcnow(),
                collected_at=doc.collected_at or datetime.utcnow(),
                language=doc.language or "ar",
                meta_data=doc.metadata or {}
            )
            
            session.add(db_doc)
            saved_count += 1
        
        session.commit()
        
        print("\n" + "=" * 60)
        print("النتائج:")
        print("=" * 60)
        print(f"✅ تم حفظ: {saved_count} مستند جديد")
        print(f"⏭️  تم تخطي: {skipped_count} مستند (موجود)")
        print(f"🚫 تم رفض: {rejected_count} مستند (فني/رياضي)")
        print(f"📊 إجمالي المستندات في قاعدة البيانات: {session.query(Document).count()}")
        print("=" * 60)
        
    except Exception as e:
        session.rollback()
        print(f"\n❌ خطأ في الحفظ: {e}")
        import traceback
        traceback.print_exc()
    finally:
        session.close()

if __name__ == "__main__":
    fetch_news()
