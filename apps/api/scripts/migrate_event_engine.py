"""
Migration Script for Event Engine
سكريبت Migration لإضافة حقول Event Engine إلى قاعدة البيانات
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


def migrate_events_table():
    """إضافة حقول Event Engine إلى جدول events"""
    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()
    
    try:
        # التحقق من نوع قاعدة البيانات
        db_url = settings.DATABASE_URL
        is_sqlite = 'sqlite' in db_url.lower()
        
        logger.info("🔄 بدء Migration...")
        
        # الحقول المطلوبة
        new_columns = [
            ('status', 'VARCHAR', 'emerging'),
            ('confidence_score', 'REAL', 0.0),
            ('source_count', 'INTEGER', 0),
            ('geographic_locations', 'TEXT', '[]'),
            ('strategic_analysis', 'TEXT', '{}'),
            ('scenario_projection', 'TEXT', '{}'),
            ('context_links', 'TEXT', '[]'),
        ]
        
        if is_sqlite:
            # SQLite
            for column_name, column_type, default_value in new_columns:
                try:
                    # التحقق من وجود العمود
                    result = session.execute(text(
                        f"PRAGMA table_info(events)"
                    ))
                    columns = [row[1] for row in result]
                    
                    if column_name not in columns:
                        # إضافة العمود
                        if column_type == 'TEXT':
                            default_sql = f"'{default_value}'"
                        else:
                            default_sql = str(default_value)
                        
                        session.execute(text(
                            f"ALTER TABLE events ADD COLUMN {column_name} {column_type} DEFAULT {default_sql}"
                        ))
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
                        WHERE table_name='events' AND column_name='{column_name}'
                        """
                    ))
                    
                    if not result.fetchone():
                        # إضافة العمود
                        if column_type == 'TEXT':
                            column_type = 'JSON'  # PostgreSQL يستخدم JSON
                            default_sql = f"'{default_value}'::json"
                        elif column_type == 'VARCHAR':
                            default_sql = f"'{default_value}'"
                        else:
                            default_sql = str(default_value)
                        
                        session.execute(text(
                            f"ALTER TABLE events ADD COLUMN {column_name} {column_type} DEFAULT {default_sql}"
                        ))
                        logger.info(f"✅ تم إضافة العمود: {column_name}")
                    else:
                        logger.info(f"⏭️  العمود موجود بالفعل: {column_name}")
                        
                except Exception as e:
                    logger.error(f"❌ خطأ في إضافة العمود {column_name}: {e}")
        
        session.commit()
        logger.info("✅ اكتمل Migration بنجاح!")
        
    except Exception as e:
        logger.error(f"❌ خطأ في Migration: {e}")
        session.rollback()
        raise
    finally:
        session.close()


def migrate_alerts_table():
    """إضافة حقول Early Warning System إلى جدول alerts"""
    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()
    
    try:
        db_url = settings.DATABASE_URL
        is_sqlite = 'sqlite' in db_url.lower()
        
        logger.info("🔄 بدء Migration لجدول alerts...")
        
        # الحقول المطلوبة
        new_columns = [
            ('level', 'VARCHAR', 'OPERATIONAL'),
            ('explanation', 'TEXT', ''),
        ]
        
        if is_sqlite:
            # SQLite
            for column_name, column_type, default_value in new_columns:
                try:
                    result = session.execute(text(
                        f"PRAGMA table_info(alerts)"
                    ))
                    columns = [row[1] for row in result]
                    
                    if column_name not in columns:
                        default_sql = f"'{default_value}'" if default_value else "NULL"
                        session.execute(text(
                            f"ALTER TABLE alerts ADD COLUMN {column_name} {column_type} DEFAULT {default_sql}"
                        ))
                        logger.info(f"✅ تم إضافة العمود: {column_name}")
                    else:
                        logger.info(f"⏭️  العمود موجود بالفعل: {column_name}")
                        
                except Exception as e:
                    logger.error(f"❌ خطأ في إضافة العمود {column_name}: {e}")
        else:
            # PostgreSQL
            for column_name, column_type, default_value in new_columns:
                try:
                    result = session.execute(text(
                        f"""
                        SELECT column_name 
                        FROM information_schema.columns 
                        WHERE table_name='alerts' AND column_name='{column_name}'
                        """
                    ))
                    
                    if not result.fetchone():
                        default_sql = f"'{default_value}'" if default_value else "NULL"
                        session.execute(text(
                            f"ALTER TABLE alerts ADD COLUMN {column_name} {column_type} DEFAULT {default_sql}"
                        ))
                        logger.info(f"✅ تم إضافة العمود: {column_name}")
                    else:
                        logger.info(f"⏭️  العمود موجود بالفعل: {column_name}")
                        
                except Exception as e:
                    logger.error(f"❌ خطأ في إضافة العمود {column_name}: {e}")
        
        session.commit()
        logger.info("✅ اكتمل Migration لجدول alerts!")
        
    except Exception as e:
        logger.error(f"❌ خطأ في Migration: {e}")
        session.rollback()
        raise
    finally:
        session.close()


def main():
    """تشغيل Migration"""
    print("=" * 70)
    print("🔄 Migration Script - Event Engine & Early Warning System")
    print("=" * 70)
    print()
    
    try:
        migrate_events_table()
        migrate_alerts_table()
        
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
