"""
Migration Script: Add canonical_url to sources table
سكريبت Migration: إضافة عمود canonical_url إلى جدول sources
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import text
from core.storage.database import get_database_engine, get_session_factory
from core.ingestion.url_utils import canonicalize_url
from configs.settings import settings
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def migrate_add_canonical_url():
    """إضافة عمود canonical_url وتحديث القيم الموجودة"""
    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()
    
    try:
        db_url = settings.DATABASE_URL
        is_sqlite = 'sqlite' in db_url.lower()
        
        logger.info("🔄 بدء Migration لإضافة canonical_url...")
        
        # إضافة العمود
        if is_sqlite:
            # التحقق من وجود العمود
            result = session.execute(text("PRAGMA table_info(sources)"))
            columns = [row[1] for row in result]
            
            if 'canonical_url' not in columns:
                logger.info("⚠️  عمود canonical_url غير موجود - سيتم إضافته...")
                session.execute(text("ALTER TABLE sources ADD COLUMN canonical_url TEXT"))
                session.commit()
                logger.info("✅ تم إضافة عمود canonical_url")
            else:
                logger.info("✅ عمود canonical_url موجود بالفعل")
            
            if 'language' not in columns:
                logger.info("⚠️  عمود language غير موجود - سيتم إضافته...")
                session.execute(text("ALTER TABLE sources ADD COLUMN language TEXT DEFAULT 'ar'"))
                session.commit()
                logger.info("✅ تم إضافة عمود language")
            
            if 'is_enabled' not in columns:
                logger.info("⚠️  عمود is_enabled غير موجود - سيتم إضافته...")
                session.execute(text("ALTER TABLE sources ADD COLUMN is_enabled INTEGER DEFAULT 1"))
                session.commit()
                logger.info("✅ تم إضافة عمود is_enabled")
        else:
            # PostgreSQL
            for column_name, column_type, default_value in [
                ('canonical_url', 'TEXT', None),
                ('language', 'VARCHAR', "'ar'"),
                ('is_enabled', 'BOOLEAN', 'TRUE')
            ]:
                try:
                    result = session.execute(text(
                        f"""
                        SELECT column_name 
                        FROM information_schema.columns 
                        WHERE table_name='sources' AND column_name='{column_name}'
                        """
                    ))
                    
                    if not result.fetchone():
                        default_sql = f"DEFAULT {default_value}" if default_value else ""
                        alter_sql = f"ALTER TABLE sources ADD COLUMN {column_name} {column_type} {default_sql}"
                        session.execute(text(alter_sql))
                        session.commit()
                        logger.info(f"✅ تم إضافة العمود: {column_name}")
                    else:
                        logger.info(f"⏭️  العمود موجود بالفعل: {column_name}")
                except Exception as e:
                    logger.error(f"❌ خطأ في إضافة العمود {column_name}: {e}")
        
        # تحديث القيم الموجودة
        logger.info("🔄 تحديث canonical_url للمصادر الموجودة...")
        from core.storage.database import Source
        sources = session.query(Source).all()
        
        updated_count = 0
        for source in sources:
            if not source.canonical_url and source.url:
                source.canonical_url = canonicalize_url(source.url)
                updated_count += 1
            
            if not hasattr(source, 'language') or not source.language:
                source.language = 'ar'
            
            if not hasattr(source, 'is_enabled'):
                source.is_enabled = True
        
        session.commit()
        logger.info(f"✅ تم تحديث {updated_count} مصدر")
        
    except Exception as e:
        logger.error(f"❌ خطأ في Migration: {e}")
        session.rollback()
        raise
    finally:
        session.close()


def main():
    """تشغيل Migration"""
    print("=" * 70)
    print("🔄 Migration Script - Add canonical_url to sources")
    print("=" * 70)
    print()
    
    try:
        migrate_add_canonical_url()
        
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
