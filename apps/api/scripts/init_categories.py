"""
Initialize Categories
سكربت تهيئة الفئات في قاعدة البيانات
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from core.storage.database import Category, init_database
from core.nlp.labels import CLASSIFICATION_CATEGORIES
from configs.settings import settings


def init_categories():
    """إدراج الفئات في قاعدة البيانات"""
    # إنشاء محرك قاعدة البيانات
    engine = create_engine(settings.DATABASE_URL)
    
    # تهيئة الجداول
    print("🚀 تهيئة قاعدة البيانات...")
    init_database(engine)
    
    # إنشاء Session
    Session = sessionmaker(bind=engine)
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
        print(f"✅ تم إدراج {len(CLASSIFICATION_CATEGORIES)} فئة بنجاح!")
        
    except Exception as e:
        session.rollback()
        print(f"❌ خطأ: {e}")
        raise
    finally:
        session.close()


if __name__ == "__main__":
    print("=" * 50)
    print("تهيئة فئات التصنيف - Basir-OSINT")
    print("=" * 50)
    try:
        init_categories()
    except Exception as e:
        print(f"❌ فشل التهيئة: {e}")
        sys.exit(1)

