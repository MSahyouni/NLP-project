"""
Simple Scheduler
جدولة بسيطة لجلب RSS تلقائياً
"""

import sys
import os
import time
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from scripts.venv_guard import require_venv

require_venv()

from sqlalchemy.orm import Session
from core.storage.database import (
    get_database_engine,
    get_session_factory,
    Document
)
from core.ingestion.unified_manager import UnifiedIngestionManager
from core.ingestion.source_manager import SourceTag
from core.ingestion.metrics import get_metrics_collector
from core.nlp.pipeline import get_pipeline
from core.events.event_engine import get_event_engine
from core.events.early_warning import get_early_warning_system
from configs.settings import settings


def fetch_and_save_rss():
    """جلب وحفظ البيانات من جميع المصادر (مع Deduplication + Metrics)"""
    print(f"\n{'='*50}")
    print(f"🔄 جلب البيانات - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"{'='*50}")

    # بدء جمع المقاييس
    metrics_collector = get_metrics_collector()
    metrics = metrics_collector.start_collection()

    # استخدام Unified Manager الجديد
    unified_manager = UnifiedIngestionManager()

    # جلب البيانات من جميع المصادر (RSS حالياً - من آخر 48 ساعة فقط)
    documents = unified_manager.fetch_all(
        rss_urls=settings.RSS_SOURCES if settings.RSS_SOURCES else [],
        limit_per_source=5,
        hours_back=48
    )

    # إنهاء جمع المقاييس
    finished_metrics = metrics_collector.finish_collection()
    
    # عرض المقاييس
    if finished_metrics:
        summary = finished_metrics.to_dict()
        print(f"\n📊 المقاييس:")
        print(f"   • إجمالي المستندات: {summary['total_documents_fetched']}")
        print(f"   • مستندات فريدة: {summary['total_unique']}")
        print(f"   • مكررات: {summary['total_duplicates']}")
        print(f"   • نسبة التكرار: {summary['overall_duplicate_rate']:.2f}%")
        print(f"   • المدة الإجمالية: {summary['total_duration_seconds']:.2f}s")
        
        if summary.get('source_metrics'):
            print(f"\n   📈 مقاييس المصادر:")
            for source_id, source_data in summary['source_metrics'].items():
                print(f"      • {source_data['source_name']}:")
                print(f"        - نجاح: {source_data['success_rate']:.1f}%")
                print(f"        - تكرار: {source_data['duplicate_rate']:.1f}%")
                print(f"        - متوسط الزمن: {source_data['avg_fetch_time']:.2f}s")

    if not documents:
        print("❌ لم يتم جلب أي مستندات")
        return

    print(f"✅ تم جلب {len(documents)} مستند")
    
    # حفظ في قاعدة البيانات
    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()
    
    try:
        saved_count = 0
        skipped_count = 0
        
        for doc in documents:
            # التحقق من عدم التكرار
            existing = session.query(Document).filter_by(source_url=doc.source_url).first()
            if existing:
                skipped_count += 1
                continue
            
            # استخراج source_id و content_hash من metadata إن وجد
            source_id = doc.metadata.get('source_id')
            content_hash = doc.metadata.get('content_hash')
            
            # حفظ المستند
            db_doc = Document(
                id=doc.id,
                title=doc.title,
                content=doc.content,
                source=doc.source,
                source_id=source_id,  # ربط بالمصدر
                source_url=doc.source_url,
                content_hash=content_hash,  # Hash للمحتوى
                published_at=doc.published_at,
                collected_at=doc.collected_at,
                language=doc.language,
                meta_data=doc.metadata
            )
            
            session.add(db_doc)
            saved_count += 1
            
            # معالجة NLP تلقائية (اختياري - يمكن تعطيله إذا كان بطيئاً)
            try:
                from core.storage.models import Document as DocModel
                pipeline = get_pipeline()
                result = pipeline.process_document(doc)
                
                if result.get("status") == "success" and result.get("classification"):
                    from core.storage.database import Classification, Category
                    classification = result["classification"]
                    
                    # البحث عن الفئة
                    category = session.query(Category).filter_by(
                        code=classification.primary_category
                    ).first()
                    
                    if category:
                        # حفظ التصنيف
                        db_classification = Classification(
                            document_id=doc.id,
                            category_id=category.id,
                            confidence=classification.confidence,
                            is_primary=True
                        )
                        session.add(db_classification)
            except Exception as e:
                # تجاهل أخطاء NLP (لعدم إيقاف عملية الجلب)
                print(f"⚠️  خطأ في معالجة NLP للمستند {doc.id}: {e}")
        
        session.commit()
        
        print(f"✅ تم حفظ {saved_count} مستند جديد")
        if skipped_count > 0:
            print(f"⏭️  تم تخطي {skipped_count} مستند (موجود)")
        
        total = session.query(Document).count()
        print(f"📊 إجمالي المستندات: {total}")
        
        # =====================================================
        # Early Warning Check (كل 10 مستندات)
        # =====================================================
        if saved_count > 0 and saved_count % 10 == 0:
            try:
                from core.storage.database import Event
                
                # جلب الأحداث من آخر ساعة
                recent_events = session.query(Event).filter(
                    Event.last_updated >= datetime.now() - timedelta(hours=1)
                ).all()
                
                if recent_events:
                    events_dict = [
                        {
                            'id': event.id,
                            'title': event.title,
                            'category': event.category_id or 'general',
                            'source_count': event.source_count or len(event.documents),
                            'confidence_score': event.confidence_score or 0.0,
                            'first_seen': event.first_seen,
                            'last_updated': event.last_updated,
                        }
                        for event in recent_events
                    ]
                    
                    warning_system = get_early_warning_system()
                    alerts = warning_system.detect_patterns(events_dict)
                    
                    if alerts:
                        print(f"\n⚠️  تم اكتشاف {len(alerts)} تنبيه:")
                        for alert in alerts[:5]:  # أول 5 تنبيهات
                            print(f"   • {alert.level.value.upper()}: {alert.message[:60]}")
            
            except Exception as e:
                print(f"⚠️  خطأ في Early Warning Check: {e}")
        
    except Exception as e:
        session.rollback()
        print(f"❌ خطأ: {e}")
    finally:
        session.close()


def run_scheduler(interval_minutes=60):
    """
    تشغيل Scheduler
    
    Args:
        interval_minutes: الفترة بين كل جلب بالدقائق (افتراضي: 60)
    """
    print("=" * 50)
    print("🚀 بدء Scheduler - Basir-OSINT")
    print("=" * 50)
    print(f"⏰ الفترة: كل {interval_minutes} دقيقة ({interval_minutes * 60} ثانية)")
    print("اضغط Ctrl+C للإيقاف")
    print()
    
    try:
        while True:
            fetch_and_save_rss()
            wait_seconds = interval_minutes * 60
            print(f"\n⏳ انتظار {interval_minutes} دقيقة ({wait_seconds} ثانية) حتى الجلب التالي...")
            time.sleep(wait_seconds)
    except KeyboardInterrupt:
        print("\n\n✅ تم إيقاف Scheduler")


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Scheduler لجلب RSS")
    parser.add_argument(
        "--interval",
        type=int,
        default=60,
        help="الفترة بالدقائق (افتراضي: 60)"
    )
    
    args = parser.parse_args()
    
    # إضافة مصادر RSS إذا لم تكن موجودة
    if not settings.RSS_SOURCES:
        print("⚠️  لا توجد مصادر RSS. إضافة مصدر افتراضي...")
        settings.RSS_SOURCES = ["https://feeds.bbci.co.uk/arabic/rss.xml"]
    
    run_scheduler(args.interval)

