"""
Migration Script for Documents Table
سكريبت Migration لإضافة حقول جديدة إلى جدول documents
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


def migrate_documents_table():
    """إضافة حقول جديدة إلى جدول documents"""
    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()
    
    try:
        # التحقق من نوع قاعدة البيانات
        db_url = settings.DATABASE_URL
        is_sqlite = 'sqlite' in db_url.lower()
        
        logger.info("🔄 بدء Migration لجدول documents...")
        
        # الحقول المطلوبة
        new_columns = [
            ('source_id', 'VARCHAR', None),  # Foreign key to sources.id
            ('content_hash', 'VARCHAR', None),  # Hash للمحتوى
            ('source_type', 'VARCHAR', 'RSS'),  # RSS, WEB, TWITTER
            ('trust_score', 'REAL', 0.5),  # 0.0 - 1.0
            ('tags', 'TEXT', '[]'),  # JSON array
            ('deduplication_hash', 'VARCHAR', None),  # Hash للكشف عن التكرار
            ('is_duplicate', 'BOOLEAN', 0),  # هل هو مكرر؟
            ('duplicate_of', 'VARCHAR', None),  # رابط للمستند الأصلي
        ]
        
        if is_sqlite:
            # SQLite
            for column_name, column_type, default_value in new_columns:
                try:
                    # التحقق من وجود العمود
                    result = session.execute(text(
                        f"PRAGMA table_info(documents)"
                    ))
                    columns = [row[1] for row in result]
                    
                    if column_name not in columns:
                        # إضافة العمود
                        if default_value is None:
                            default_sql = "NULL"
                        elif column_type == 'TEXT':
                            default_sql = f"'{default_value}'"
                        else:
                            default_sql = str(default_value)
                        
                        alter_sql = f"ALTER TABLE documents ADD COLUMN {column_name} {column_type}"
                        if default_value is not None:
                            alter_sql += f" DEFAULT {default_sql}"
                        
                        session.execute(text(alter_sql))
                        logger.info(f"✅ تم إضافة العمود: {column_name}")
                    else:
                        logger.info(f"⏭️  العمود موجود بالفعل: {column_name}")
                        
                except Exception as e:
                    logger.error(f"❌ خطأ في إضافة العمود {column_name}: {e}")
        else:
            # PostgreSQL
            for column_name, column_type, default_value in new_columns:
                try:
                    # التحقق من وجود العمود
                    result = session.execute(text(
                        f"""
                        SELECT column_name 
                        FROM information_schema.columns 
                        WHERE table_name='documents' AND column_name='{column_name}'
                        """
                    ))
                    
                    if not result.fetchone():
                        # إضافة العمود
                        if column_type == 'TEXT':
                            column_type = 'JSON'  # PostgreSQL يستخدم JSON
                            default_sql = f"'{default_value}'::json" if default_value else "NULL"
                        elif default_value is None:
                            default_sql = "NULL"
                        elif column_type == 'VARCHAR':
                            default_sql = f"'{default_value}'"
                        else:
                            default_sql = str(default_value)
                        
                        alter_sql = f"ALTER TABLE documents ADD COLUMN {column_name} {column_type}"
                        if default_value is not None:
                            alter_sql += f" DEFAULT {default_sql}"
                        
                        session.execute(text(alter_sql))
                        logger.info(f"✅ تم إضافة العمود: {column_name}")
                    else:
                        logger.info(f"⏭️  العمود موجود بالفعل: {column_name}")
                        
                except Exception as e:
                    logger.error(f"❌ خطأ في إضافة العمود {column_name}: {e}")
        
        session.commit()
        logger.info("✅ اكتمل Migration لجدول documents!")
        
    except Exception as e:
        logger.error(f"❌ خطأ في Migration: {e}")
        session.rollback()
        raise
    finally:
        session.close()


def main():
    """تشغيل Migration"""
    print("=" * 70)
    print("🔄 Migration Script - Documents Table")
    print("=" * 70)
    print()
    
    try:
        migrate_documents_table()
        
        print()
        print("=" * 70)
        print("✅ اكتمل Migration بنجاح!")
        print("=" * 70)
        
    except Exception as e:
        print()
        print("=" * 70)
        print(f"❌ فشل Migration: {e}")
        print("=" * 70)
        sys.exit(1)


if __name__ == "__main__":
    main()
