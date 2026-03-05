"""
Migration Script: Add AI Reviews Table
سكربت ترحيل: إضافة جدول ai_reviews
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.storage.database import Base, AIReview, AIOutput, get_database_engine, get_session_factory
from configs.settings import settings
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def migrate():
    """إضافة جدول ai_reviews وحقول Review Locking"""
    print("=" * 60)
    print("ترحيل قاعدة البيانات: إضافة جدول ai_reviews")
    print("=" * 60)
    print()
    
    try:
        engine = get_database_engine(settings.DATABASE_URL)
        Session = get_session_factory(engine)
        session = Session()
        
        try:
            # 1. إضافة حقول Review Locking في ai_outputs
            print("📝 إضافة حقول Review Locking في ai_outputs...")
            db_url = settings.DATABASE_URL
            is_sqlite = 'sqlite' in db_url.lower()
            
            from sqlalchemy import text
            
            new_columns = [
                ('locked_by', 'TEXT', None),
                ('locked_until', 'DATETIME', None),
            ]
            
            for col_name, col_type, default_val in new_columns:
                try:
                    if is_sqlite:
                        result = session.execute(text("PRAGMA table_info(ai_outputs)")).fetchall()
                        column_names = [row[1] for row in result]
                    else:
                        result = session.execute(text(
                            """
                            SELECT column_name 
                            FROM information_schema.columns 
                            WHERE table_name='ai_outputs' AND column_name=:col_name
                            """
                        ), {"col_name": col_name}).fetchone()
                        column_names = [] if result else []
                    
                    if col_name not in column_names:
                        if col_type == 'TEXT':
                            session.execute(text(f"ALTER TABLE ai_outputs ADD COLUMN {col_name} TEXT"))
                        elif col_type == 'DATETIME':
                            session.execute(text(f"ALTER TABLE ai_outputs ADD COLUMN {col_name} DATETIME"))
                        print(f"   ✅ تم إضافة العمود: {col_name}")
                    else:
                        print(f"   ℹ️  العمود {col_name} موجود بالفعل")
                except Exception as e:
                    print(f"   ⚠️  خطأ في إضافة {col_name}: {e}")
            
            session.commit()
            print("✅ تم إضافة حقول Review Locking")
            print()
            
            # 2. إنشاء جدول ai_reviews
            print("📝 إنشاء جدول ai_reviews...")
            try:
                AIReview.__table__.create(engine, checkfirst=True)
                print("✅ تم إنشاء جدول ai_reviews")
            except Exception as e:
                print(f"   ⚠️  خطأ في إنشاء الجدول: {e}")
                if "already exists" in str(e).lower() or "duplicate" in str(e).lower():
                    print("   ℹ️  الجدول موجود بالفعل")
                else:
                    raise
            
            print()
            print("✅ تم إكمال الترحيل!")
            print()
            print("الحقول المضافة في ai_outputs:")
            print("  - locked_by: user_id الذي قفل المراجعة")
            print("  - locked_until: وقت انتهاء القفل")
            print()
            print("الجدول الجديد ai_reviews:")
            print("  - سجل تاريخي لجميع المراجعات")
            print("  - reviewer_id, decision, quality_score")
            print("  - feedback_text, suggested_improvements")
            
        finally:
            session.close()
            
    except Exception as e:
        print(f"❌ خطأ في الترحيل: {e}")
        import traceback
        traceback.print_exc()
        return False
    
    return True


if __name__ == "__main__":
    migrate()
