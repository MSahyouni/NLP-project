"""
Migration Script: Add Document Quality Fields
سكربت ترحيل: إضافة حقول جودة المستندات
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import text
from core.storage.database import get_database_engine, get_session_factory
from configs.settings import settings
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def migrate():
    """إضافة حقول جودة المستندات والجدول الجديد"""
    print("=" * 60)
    print("ترحيل قاعدة البيانات: إضافة حقول جودة المستندات")
    print("=" * 60)
    print()
    
    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()
    
    try:
        # التحقق من نوع قاعدة البيانات
        db_url = settings.DATABASE_URL
        is_sqlite = 'sqlite' in db_url.lower()
        
        logger.info("🔄 بدء Migration...")
        
        # 1. إضافة حقول جودة في جدول documents
        print("📝 إضافة حقول جودة في جدول documents...")
        
        new_columns = [
            ('quality_score', 'REAL', None),
            ('extraction_confidence', 'REAL', None),
            ('source_reliability_score', 'REAL', None),
            ('last_quality_check', 'DATETIME', None),
            ('quality_flags', 'TEXT', None),
        ]
        
        if is_sqlite:
            # SQLite
            for col_name, col_type, default_val in new_columns:
                try:
                    # التحقق من وجود العمود أولاً
                    result = session.execute(text(
                        f"PRAGMA table_info(documents)"
                    )).fetchall()
                    column_names = [row[1] for row in result]
                    
                    if col_name not in column_names:
                        if col_type == 'REAL':
                            session.execute(text(
                                f"ALTER TABLE documents ADD COLUMN {col_name} REAL"
                            ))
                        elif col_type == 'DATETIME':
                            session.execute(text(
                                f"ALTER TABLE documents ADD COLUMN {col_name} DATETIME"
                            ))
                        elif col_type == 'TEXT':
                            session.execute(text(
                                f"ALTER TABLE documents ADD COLUMN {col_name} TEXT"
                            ))
                        print(f"   ✅ تم إضافة العمود: {col_name}")
                    else:
                        print(f"   ℹ️  العمود {col_name} موجود بالفعل")
                except Exception as e:
                    print(f"   ⚠️  خطأ في إضافة {col_name}: {e}")
        else:
            # PostgreSQL
            for col_name, col_type, default_val in new_columns:
                try:
                    # التحقق من وجود العمود أولاً
                    result = session.execute(text(
                        """
                        SELECT column_name 
                        FROM information_schema.columns 
                        WHERE table_name='documents' AND column_name=:col_name
                        """
                    ), {"col_name": col_name}).fetchone()
                    
                    if not result:
                        if col_type == 'REAL':
                            session.execute(text(
                                f"ALTER TABLE documents ADD COLUMN {col_name} REAL"
                            ))
                        elif col_type == 'DATETIME':
                            session.execute(text(
                                f"ALTER TABLE documents ADD COLUMN {col_name} TIMESTAMP"
                            ))
                        elif col_type == 'TEXT':
                            session.execute(text(
                                f"ALTER TABLE documents ADD COLUMN {col_name} JSONB"
                            ))
                        print(f"   ✅ تم إضافة العمود: {col_name}")
                    else:
                        print(f"   ℹ️  العمود {col_name} موجود بالفعل")
                except Exception as e:
                    print(f"   ⚠️  خطأ في إضافة {col_name}: {e}")
        
        session.commit()
        print("✅ تم إضافة حقول جودة المستندات")
        print()
        
        # 2. إنشاء جدول document_quality_metrics
        print("📝 إنشاء جدول document_quality_metrics...")
        from core.storage.database import DocumentQualityMetrics
        
        try:
            DocumentQualityMetrics.__table__.create(engine, checkfirst=True)
            print("✅ تم إنشاء جدول document_quality_metrics")
        except Exception as e:
            print(f"   ⚠️  خطأ في إنشاء الجدول: {e}")
            # قد يكون موجوداً بالفعل
            if "already exists" in str(e).lower() or "duplicate" in str(e).lower():
                print("   ℹ️  الجدول موجود بالفعل")
            else:
                raise
        
        print()
        print("✅ تم إكمال الترحيل!")
        print()
        print("الحقول المضافة في جدول documents:")
        print("  - quality_score: درجة الجودة (0.0 - 1.0)")
        print("  - extraction_confidence: ثقة الاستخراج (0.0 - 1.0)")
        print("  - source_reliability_score: موثوقية المصدر (0.0 - 1.0)")
        print("  - last_quality_check: آخر فحص جودة")
        print("  - quality_flags: أعلام الجودة (JSON)")
        print()
        print("الجدول الجديد document_quality_metrics:")
        print("  - تتبع جودة الاستخراج والتحسينات المقترحة")
        print("  - مقاييس الاستخراج والمحتوى")
        print("  - تحليل المصدر")
        print("  - تحسينات مقترحة")
        
    except Exception as e:
        session.rollback()
        print(f"❌ خطأ في الترحيل: {e}")
        import traceback
        traceback.print_exc()
        return False
    finally:
        session.close()
    
    return True


if __name__ == "__main__":
    migrate()
