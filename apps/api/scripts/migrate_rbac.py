"""
Migration Script for RBAC System
سكريبت Migration لنظام الصلاحيات والأدوار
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


def migrate_rbac_tables():
    """إنشاء جداول RBAC"""
    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()
    
    try:
        from core.storage.rbac_models import Role, Permission, AuditLog, user_role_association, role_permission_association
        from core.storage.database import Base
        from core.storage.user_model import User  # تأكد من وجود User أولاً
        
        logger.info("🔄 بدء Migration لـ RBAC...")
        
        # إنشاء جدول users أولاً إذا لم يكن موجوداً (مع String id)
        User.__table__.create(bind=engine, checkfirst=True)
        
        # إنشاء جداول RBAC
        Role.__table__.create(bind=engine, checkfirst=True)
        Permission.__table__.create(bind=engine, checkfirst=True)
        AuditLog.__table__.create(bind=engine, checkfirst=True)
        user_role_association.create(bind=engine, checkfirst=True)
        role_permission_association.create(bind=engine, checkfirst=True)
        
        logger.info("✅ تم إنشاء جداول RBAC")
        
        # تهيئة الأدوار والصلاحيات
        from core.auth.rbac import get_rbac_manager
        rbac_manager = get_rbac_manager()
        
        logger.info("✅ تم تهيئة الأدوار والصلاحيات الافتراضية")
        
        session.commit()
        
    except Exception as e:
        logger.error(f"❌ خطأ في Migration: {e}")
        session.rollback()
        raise
    finally:
        session.close()


def migrate_users_table():
    """تحديث جدول users لإضافة حقول جديدة"""
    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()
    
    try:
        db_url = settings.DATABASE_URL
        is_sqlite = 'sqlite' in db_url.lower()
        
        logger.info("🔄 بدء Migration لجدول users...")
        
        # التحقق من نوع العمود id
        if is_sqlite:
            result = session.execute(text("PRAGMA table_info(users)"))
            columns = {row[1]: row[2] for row in result}
            
            # إذا كان id من نوع INTEGER، نحتاج لتحويله إلى String
            if 'id' in columns and 'INTEGER' in columns['id']:
                logger.info("⚠️  جدول users يستخدم INTEGER id - سيتم إنشاء جدول جديد")
                # إنشاء جدول جديد
                session.execute(text("""
                    CREATE TABLE users_new (
                        id TEXT PRIMARY KEY,
                        username TEXT UNIQUE NOT NULL,
                        hashed_password TEXT NOT NULL,
                        is_active INTEGER DEFAULT 1,
                        email TEXT,
                        full_name TEXT,
                        last_login TEXT,
                        created_at TEXT,
                        updated_at TEXT,
                        user_metadata TEXT
                    )
                """))
                
                # نسخ البيانات
                session.execute(text("""
                    INSERT INTO users_new (id, username, hashed_password, is_active)
                    SELECT CAST(id AS TEXT), username, hashed_password, is_active
                    FROM users
                """))
                
                # حذف الجدول القديم وإنشاء الجديد
                session.execute(text("DROP TABLE users"))
                session.execute(text("ALTER TABLE users_new RENAME TO users"))
                
                logger.info("✅ تم تحويل جدول users إلى String id")
        
        # إضافة الحقول الجديدة
        new_columns = [
            ('email', 'VARCHAR', None),
            ('full_name', 'VARCHAR', None),
            ('last_login', 'DATETIME', None),
            ('created_at', 'DATETIME', None),
            ('updated_at', 'DATETIME', None),
            ('metadata', 'TEXT', None),
        ]
        
        if is_sqlite:
            for column_name, column_type, default_value in new_columns:
                try:
                    result = session.execute(text("PRAGMA table_info(users)"))
                    columns = [row[1] for row in result]
                    
                    if column_name not in columns:
                        default_sql = "NULL"
                        alter_sql = f"ALTER TABLE users ADD COLUMN {column_name} {column_type} DEFAULT {default_sql}"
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
                    result = session.execute(text(
                        f"""
                        SELECT column_name 
                        FROM information_schema.columns 
                        WHERE table_name='users' AND column_name='{column_name}'
                        """
                    ))
                    
                    if not result.fetchone():
                        default_sql = "NULL"
                        alter_sql = f"ALTER TABLE users ADD COLUMN {column_name} {column_type} DEFAULT {default_sql}"
                        session.execute(text(alter_sql))
                        logger.info(f"✅ تم إضافة العمود: {column_name}")
                    else:
                        logger.info(f"⏭️  العمود موجود بالفعل: {column_name}")
                except Exception as e:
                    logger.error(f"❌ خطأ في إضافة العمود {column_name}: {e}")
        
        session.commit()
        logger.info("✅ اكتمل Migration لجدول users!")
        
    except Exception as e:
        logger.error(f"❌ خطأ في Migration: {e}")
        session.rollback()
        raise
    finally:
        session.close()


def main():
    """تشغيل Migration"""
    print("=" * 70)
    print("🔄 Migration Script - RBAC System")
    print("=" * 70)
    print()
    
    try:
        migrate_users_table()
        migrate_rbac_tables()
        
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
