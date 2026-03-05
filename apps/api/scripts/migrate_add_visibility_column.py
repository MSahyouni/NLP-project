"""
Migration: إضافة عمود visibility إلى جدول documents
Migration: Add visibility column to documents table
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import logging
from sqlalchemy import text, inspect
from core.storage.database import get_database_engine, get_session_factory
from configs.settings import settings

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def migrate_add_visibility_column():
    """إضافة عمود visibility إلى جدول documents"""
    engine = get_database_engine(settings.DATABASE_URL)
    session_factory = get_session_factory(engine)
    
    # تحديد نوع قاعدة البيانات
    is_sqlite = 'sqlite' in settings.DATABASE_URL.lower()
    is_postgresql = 'postgresql' in settings.DATABASE_URL.lower()
    
    with session_factory() as session:
        try:
            inspector = inspect(engine)
            existing_columns = [col['name'] for col in inspector.get_columns('documents')]
            
            logger.info("🔍 فحص الجدول documents...")
            
            # إضافة عمود visibility إذا لم يكن موجوداً
            if 'visibility' not in existing_columns:
                logger.info("➕ إضافة عمود visibility...")
                
                if is_sqlite:
                    # SQLite: إضافة العمود مع قيمة افتراضية
                    session.execute(text(
                        "ALTER TABLE documents ADD COLUMN visibility VARCHAR DEFAULT 'public' NOT NULL"
                    ))
                    logger.info("✅ تم إضافة العمود visibility إلى documents (SQLite)")
                    
                    # تحديث السجلات الموجودة لتكون 'public' (لكن القيمة الافتراضية يجب أن تعمل)
                    session.execute(text(
                        "UPDATE documents SET visibility = 'public' WHERE visibility IS NULL"
                    ))
                    
                elif is_postgresql:
                    # PostgreSQL: إضافة العمود مع قيمة افتراضية
                    session.execute(text(
                        "ALTER TABLE documents ADD COLUMN visibility VARCHAR DEFAULT 'public' NOT NULL"
                    ))
                    logger.info("✅ تم إضافة العمود visibility إلى documents (PostgreSQL)")
                    
                    # تحديث السجلات الموجودة
                    session.execute(text(
                        "UPDATE documents SET visibility = 'public' WHERE visibility IS NULL"
                    ))
                else:
                    logger.warning("⚠️  نوع قاعدة البيانات غير معروف، استخدام SQLite كافتراضي")
                    session.execute(text(
                        "ALTER TABLE documents ADD COLUMN visibility VARCHAR DEFAULT 'public' NOT NULL"
                    ))
                    session.execute(text(
                        "UPDATE documents SET visibility = 'public' WHERE visibility IS NULL"
                    ))
                
                session.commit()
                logger.info("✅ تم تطبيق Migration بنجاح!")
            else:
                logger.info("⏭️  العمود visibility موجود بالفعل")
            
        except Exception as e:
            session.rollback()
            logger.error(f"❌ خطأ في Migration: {e}", exc_info=True)
            raise


if __name__ == "__main__":
    try:
        migrate_add_visibility_column()
        print("\n" + "=" * 60)
        print("✅ Migration completed successfully!")
        print("=" * 60)
        sys.exit(0)
    except Exception as e:
        print(f"\n❌ Migration failed: {e}")
        sys.exit(1)
