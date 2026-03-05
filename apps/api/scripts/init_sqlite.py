"""
Initialize SQLite Database
سكربت تهيئة قاعدة بيانات SQLite للاختبار السريع
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy.orm import Session
from core.storage.database import (
    get_database_engine,
    get_session_factory,
    init_database,
    Category
)
from core.nlp.labels import CLASSIFICATION_CATEGORIES
from configs.settings import settings


def init_categories_sqlite():
    """إدراج الفئات في قاعدة البيانات SQLite"""
    print("🚀 بدء تهيئة قاعدة بيانات SQLite...")
    print(f"📁 الملف: {settings.DATABASE_URL.replace('sqlite:///', '')}")
    
    # إنشاء محرك قاعدة البيانات
    engine = get_database_engine(settings.DATABASE_URL)
    
    # تهيئة الجداول
    print("📝 إنشاء الجداول...")
    init_database(engine)
    
    # إنشاء Session
    Session = get_session_factory(engine)
    session = Session()
    
    try:
        # التحقق من وجود الفئات
        existing_categories = session.query(Category).all()
        if existing_categories:
            print(f"ℹ️  يوجد {len(existing_categories)} فئة موجودة بالفعل")
            response = input("هل تريد إعادة إنشاء الفئات؟ (y/n): ")
            if response.lower() != 'y':
                print("✅ تم الإلغاء")
                return
            # حذف الفئات الموجودة
            session.query(Category).delete()
            session.commit()
        
        # إدراج الفئات
        print("📝 إدراج الفئات...")
        for code, info in CLASSIFICATION_CATEGORIES.items():
            category = Category(
                name=info["name"],
                code=code,
                description=info["description"],
                is_primary=info["is_primary"]
            )
            session.add(category)
            print(f"  ✅ {info['name']} ({code})")
        
        session.commit()
        print(f"\n✅ تم إدراج {len(CLASSIFICATION_CATEGORIES)} فئة بنجاح!")
        print(f"📁 قاعدة البيانات: {settings.DATABASE_URL.replace('sqlite:///', '')}")
        
    except Exception as e:
        session.rollback()
        print(f"❌ خطأ: {e}")
        import traceback
        traceback.print_exc()
        raise
    finally:
        session.close()


if __name__ == "__main__":
    print("=" * 50)
    print("تهيئة قاعدة بيانات SQLite - Basir-OSINT")
    print("=" * 50)
    print()
    try:
        init_categories_sqlite()
    except Exception as e:
        print(f"❌ فشل التهيئة: {e}")
        sys.exit(1)

