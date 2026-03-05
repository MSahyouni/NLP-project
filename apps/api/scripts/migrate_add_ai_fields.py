"""
Migration: إضافة حقول AI للأحداث والتنبيهات
Add AI fields to Events and Alerts tables
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import text
from core.storage.database import get_database_engine
from configs.settings import settings


def migrate():
    """إضافة حقول AI"""
    engine = get_database_engine(settings.DATABASE_URL)
    
    with engine.connect() as conn:
        # التحقق من نوع قاعدة البيانات
        db_url = settings.DATABASE_URL
        is_sqlite = db_url.startswith("sqlite")
        
        try:
            # إضافة حقول AI للأحداث (إذا لم تكن موجودة)
            if is_sqlite:
                # SQLite
                try:
                    conn.execute(text("""
                        ALTER TABLE events ADD COLUMN ai_summary TEXT
                    """))
                    print("✅ تم إضافة ai_summary إلى events")
                except Exception as e:
                    if "duplicate column" not in str(e).lower():
                        print(f"⚠️  ai_summary موجود بالفعل أو خطأ: {e}")
                
                try:
                    conn.execute(text("""
                        ALTER TABLE events ADD COLUMN ai_analyzed_at DATETIME
                    """))
                    print("✅ تم إضافة ai_analyzed_at إلى events")
                except Exception as e:
                    if "duplicate column" not in str(e).lower():
                        print(f"⚠️  ai_analyzed_at موجود بالفعل أو خطأ: {e}")
            else:
                # PostgreSQL
                try:
                    conn.execute(text("""
                        ALTER TABLE events ADD COLUMN IF NOT EXISTS ai_summary TEXT
                    """))
                    print("✅ تم إضافة ai_summary إلى events")
                except Exception as e:
                    print(f"⚠️  خطأ في إضافة ai_summary: {e}")
                
                try:
                    conn.execute(text("""
                        ALTER TABLE events ADD COLUMN IF NOT EXISTS ai_analyzed_at TIMESTAMP
                    """))
                    print("✅ تم إضافة ai_analyzed_at إلى events")
                except Exception as e:
                    print(f"⚠️  خطأ في إضافة ai_analyzed_at: {e}")
            
            # إضافة حقول AI للتنبيهات (إذا لم تكن موجودة)
            if is_sqlite:
                # SQLite
                try:
                    conn.execute(text("""
                        ALTER TABLE alerts ADD COLUMN ai_explanation TEXT
                    """))
                    print("✅ تم إضافة ai_explanation إلى alerts")
                except Exception as e:
                    if "duplicate column" not in str(e).lower():
                        print(f"⚠️  ai_explanation موجود بالفعل أو خطأ: {e}")
                
                try:
                    conn.execute(text("""
                        ALTER TABLE alerts ADD COLUMN ai_explained_at DATETIME
                    """))
                    print("✅ تم إضافة ai_explained_at إلى alerts")
                except Exception as e:
                    if "duplicate column" not in str(e).lower():
                        print(f"⚠️  ai_explained_at موجود بالفعل أو خطأ: {e}")
            else:
                # PostgreSQL
                try:
                    conn.execute(text("""
                        ALTER TABLE alerts ADD COLUMN IF NOT EXISTS ai_explanation TEXT
                    """))
                    print("✅ تم إضافة ai_explanation إلى alerts")
                except Exception as e:
                    print(f"⚠️  خطأ في إضافة ai_explanation: {e}")
                
                try:
                    conn.execute(text("""
                        ALTER TABLE alerts ADD COLUMN IF NOT EXISTS ai_explained_at TIMESTAMP
                    """))
                    print("✅ تم إضافة ai_explained_at إلى alerts")
                except Exception as e:
                    print(f"⚠️  خطأ في إضافة ai_explained_at: {e}")
            
            conn.commit()
            print("\n✅ تم إكمال Migration بنجاح!")
            
        except Exception as e:
            conn.rollback()
            print(f"\n❌ خطأ في Migration: {e}")
            raise


if __name__ == "__main__":
    migrate()
