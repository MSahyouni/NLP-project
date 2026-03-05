"""
Migration Script: Update AI Outputs Table
سكربت ترحيل: تحديث جدول ai_outputs بإضافة الحقول الجديدة
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import text
from core.storage.database import get_database_engine, get_session_factory, AIUsageCounter
from configs.settings import settings
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def migrate():
    """تحديث جدول ai_outputs وإضافة ai_usage_counters"""
    print("=" * 60)
    print("ترحيل قاعدة البيانات: تحديث AI Outputs و Counters")
    print("=" * 60)
    print()
    
    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()
    
    try:
        db_url = settings.DATABASE_URL
        is_sqlite = 'sqlite' in db_url.lower()
        
        logger.info("🔄 بدء Migration...")
        
        # 1. إضافة حقول جديدة في ai_outputs
        print("📝 تحديث جدول ai_outputs...")
        
        new_columns = [
            ('prompt_name', 'TEXT', None),
            ('prompt_version', 'TEXT', None),
            ('input_preview', 'TEXT', None),
            ('input_json', 'TEXT', None),  # JSON في SQLite
            ('quality_score', 'REAL', None),
            ('error_type', 'TEXT', None),
            ('error_message', 'TEXT', None),
            ('duration_ms', 'INTEGER', None),
            ('tokens_used', 'INTEGER', None),
            ('cost_usd', 'REAL', None),
            ('created_by_role', 'TEXT', None),
            ('requested_by', 'TEXT', None),
        ]
        
        # تحديث confidence من Float إلى Integer (0-100)
        print("   📝 تحديث confidence من Float إلى Integer...")
        try:
            if is_sqlite:
                # SQLite: لا يدعم ALTER COLUMN مباشرة، نحتاج إعادة إنشاء
                # لكن يمكننا إضافة عمود جديد مؤقت
                session.execute(text(
                    "ALTER TABLE ai_outputs ADD COLUMN confidence_int INTEGER"
                ))
                # نسخ البيانات (تحويل 0.0-1.0 إلى 0-100)
                session.execute(text(
                    "UPDATE ai_outputs SET confidence_int = CAST(confidence * 100 AS INTEGER) WHERE confidence IS NOT NULL"
                ))
                # حذف العمود القديم وإعادة تسمية (يتطلب إعادة إنشاء الجدول - معقد)
                # بدلاً من ذلك، سنتركه للآن ونستخدم confidence_int
                print("   ⚠️  SQLite: تم إضافة confidence_int، يرجى تحديث الكود لاستخدامه")
            else:
                # PostgreSQL: يمكن تحويل مباشرة
                session.execute(text(
                    "ALTER TABLE ai_outputs ALTER COLUMN confidence TYPE INTEGER USING CAST(confidence * 100 AS INTEGER)"
                ))
                print("   ✅ تم تحديث confidence إلى Integer")
        except Exception as e:
            print(f"   ⚠️  خطأ في تحديث confidence: {e} (قد يكون محدثاً بالفعل)")
        
        # إضافة الحقول الجديدة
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
                    elif col_type == 'REAL':
                        session.execute(text(f"ALTER TABLE ai_outputs ADD COLUMN {col_name} REAL"))
                    elif col_type == 'INTEGER':
                        session.execute(text(f"ALTER TABLE ai_outputs ADD COLUMN {col_name} INTEGER"))
                    print(f"   ✅ تم إضافة العمود: {col_name}")
                else:
                    print(f"   ℹ️  العمود {col_name} موجود بالفعل")
            except Exception as e:
                print(f"   ⚠️  خطأ في إضافة {col_name}: {e}")
        
        # تحديث status لتشمل 'degraded'
        print("   📝 التحقق من قيم status...")
        # لا حاجة لتعديل، status هو VARCHAR
        
        session.commit()
        print("✅ تم تحديث جدول ai_outputs")
        print()
        
        # 2. تحديث ai_usage
        print("📝 تحديث جدول ai_usage...")
        ai_usage_columns = [
            ('task', 'TEXT', None),
            ('model', 'TEXT', None),
            ('provider', 'TEXT', None),
            ('duration_ms', 'INTEGER', None),
            ('error_type', 'TEXT', None),
            ('ai_output_id', 'TEXT', None),
        ]
        
        for col_name, col_type, default_val in ai_usage_columns:
            try:
                if is_sqlite:
                    result = session.execute(text("PRAGMA table_info(ai_usage)")).fetchall()
                    column_names = [row[1] for row in result]
                else:
                    result = session.execute(text(
                        """
                        SELECT column_name 
                        FROM information_schema.columns 
                        WHERE table_name='ai_usage' AND column_name=:col_name
                        """
                    ), {"col_name": col_name}).fetchone()
                    column_names = [] if result else []
                
                if col_name not in column_names:
                    if col_type == 'TEXT':
                        session.execute(text(f"ALTER TABLE ai_usage ADD COLUMN {col_name} TEXT"))
                    elif col_type == 'INTEGER':
                        session.execute(text(f"ALTER TABLE ai_usage ADD COLUMN {col_name} INTEGER"))
                    print(f"   ✅ تم إضافة العمود: {col_name}")
                else:
                    print(f"   ℹ️  العمود {col_name} موجود بالفعل")
            except Exception as e:
                print(f"   ⚠️  خطأ في إضافة {col_name}: {e}")
        
        session.commit()
        print("✅ تم تحديث جدول ai_usage")
        print()
        
        # 3. إنشاء جدول ai_usage_counters
        print("📝 إنشاء جدول ai_usage_counters...")
        try:
            AIUsageCounter.__table__.create(engine, checkfirst=True)
            print("✅ تم إنشاء جدول ai_usage_counters")
        except Exception as e:
            print(f"   ⚠️  خطأ في إنشاء الجدول: {e}")
            if "already exists" in str(e).lower() or "duplicate" in str(e).lower():
                print("   ℹ️  الجدول موجود بالفعل")
        
        print()
        print("✅ تم إكمال الترحيل!")
        print()
        print("ملاحظات:")
        print("  - تم إضافة حقول جديدة في ai_outputs")
        print("  - تم تحديث ai_usage")
        print("  - تم إنشاء ai_usage_counters للعدادات الذرية")
        print("  - confidence: يرجى استخدام 0-100 int في الكود الجديد")
        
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
