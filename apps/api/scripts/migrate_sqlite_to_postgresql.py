"""
SQLite to PostgreSQL Migration Script
سكربت ترحيل البيانات من SQLite إلى PostgreSQL
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import create_engine, text, inspect
from sqlalchemy.orm import sessionmaker
from configs.settings import settings
from core.storage.database import Base, get_database_engine, init_database
from core.storage.models import Document, Category, Classification
from core.storage.user_model import User
import json
from datetime import datetime


def migrate_data():
    """ترحيل البيانات من SQLite إلى PostgreSQL"""
    print("=" * 60)
    print("🔄 ترحيل البيانات من SQLite إلى PostgreSQL")
    print("=" * 60)
    print()
    
    # التحقق من DATABASE_URL
    if not settings.DATABASE_URL.startswith("postgresql"):
        print("⚠️  DATABASE_URL لا يشير إلى PostgreSQL")
        print(f"   القيمة الحالية: {settings.DATABASE_URL}")
        print()
        print("يرجى تعديل configs/settings.py أو ملف .env:")
        print('   DATABASE_URL="postgresql://user:password@localhost:5432/basir_db"')
        print()
        return False
    
    # SQLite source
    sqlite_url = "sqlite:///./basir.db"
    
    try:
        # الاتصال بـ SQLite
        print("📂 الاتصال بـ SQLite...")
        sqlite_engine = create_engine(sqlite_url)
        sqlite_session = sessionmaker(bind=sqlite_engine)()
        
        # التحقق من وجود ملف SQLite
        if not os.path.exists("./basir.db"):
            print("❌ ملف basir.db غير موجود")
            return False
        
        print("✅ تم الاتصال بـ SQLite")
        print()
        
        # الاتصال بـ PostgreSQL
        print("📡 الاتصال بـ PostgreSQL...")
        pg_engine = get_database_engine(settings.DATABASE_URL)
        
        # إنشاء الجداول في PostgreSQL
        print("📋 إنشاء الجداول في PostgreSQL...")
        Base.metadata.create_all(bind=pg_engine)
        print("✅ تم إنشاء الجداول")
        print()
        
        pg_session = sessionmaker(bind=pg_engine)()
        
        # ترحيل الفئات (Categories)
        print("📂 ترحيل الفئات...")
        sqlite_categories = sqlite_session.query(Category).all()
        category_map = {}  # لربط IDs القديمة بالجديدة
        
        for cat in sqlite_categories:
            # التحقق من وجود الفئة في PostgreSQL
            existing = pg_session.query(Category).filter(Category.code == cat.code).first()
            if existing:
                category_map[cat.id] = existing.id
                print(f"   ℹ️  الفئة '{cat.name}' موجودة بالفعل")
            else:
                new_cat = Category(
                    code=cat.code,
                    name=cat.name,
                    description=cat.description
                )
                pg_session.add(new_cat)
                pg_session.flush()
                category_map[cat.id] = new_cat.id
                print(f"   ✅ تم ترحيل الفئة '{cat.name}'")
        
        pg_session.commit()
        print(f"✅ تم ترحيل {len(category_map)} فئة")
        print()
        
        # ترحيل المستندات (Documents)
        print("📄 ترحيل المستندات...")
        sqlite_documents = sqlite_session.query(Document).all()
        document_map = {}  # لربط IDs القديمة بالجديدة
        
        for doc in sqlite_documents:
            new_doc = Document(
                id=doc.id,
                title=doc.title,
                content=doc.content,
                source=doc.source,
                source_url=doc.source_url,
                published_at=doc.published_at,
                collected_at=doc.collected_at,
                language=doc.language
            )
            pg_session.add(new_doc)
            document_map[doc.id] = doc.id
            if len(document_map) % 100 == 0:
                print(f"   📄 تم ترحيل {len(document_map)} مستند...")
        
        pg_session.commit()
        print(f"✅ تم ترحيل {len(document_map)} مستند")
        print()
        
        # ترحيل التصنيفات (Classifications)
        print("🏷️  ترحيل التصنيفات...")
        sqlite_classifications = sqlite_session.query(Classification).all()
        
        for cls in sqlite_classifications:
            # تحديث category_id و document_id
            new_category_id = category_map.get(cls.primary_category_id)
            new_document_id = document_map.get(cls.document_id)
            
            if new_category_id and new_document_id:
                new_cls = Classification(
                    document_id=new_document_id,
                    primary_category_id=new_category_id,
                    confidence=cls.confidence,
                    created_at=cls.created_at if hasattr(cls, 'created_at') else datetime.now()
                )
                pg_session.add(new_cls)
        
        pg_session.commit()
        print(f"✅ تم ترحيل {len(sqlite_classifications)} تصنيف")
        print()
        
        # ترحيل المستخدمين (Users)
        print("👥 ترحيل المستخدمين...")
        sqlite_users = sqlite_session.query(User).all()
        
        for user in sqlite_users:
            # التحقق من وجود المستخدم
            existing = pg_session.query(User).filter(User.username == user.username).first()
            if not existing:
                new_user = User(
                    username=user.username,
                    hashed_password=user.hashed_password,
                    is_active=user.is_active
                )
                pg_session.add(new_user)
                print(f"   ✅ تم ترحيل المستخدم '{user.username}'")
            else:
                print(f"   ℹ️  المستخدم '{user.username}' موجود بالفعل")
        
        pg_session.commit()
        print(f"✅ تم ترحيل {len(sqlite_users)} مستخدم")
        print()
        
        # إحصائيات نهائية
        print("=" * 60)
        print("📊 إحصائيات الترحيل:")
        print("=" * 60)
        print(f"   الفئات: {len(category_map)}")
        print(f"   المستندات: {len(document_map)}")
        print(f"   التصنيفات: {len(sqlite_classifications)}")
        print(f"   المستخدمين: {len(sqlite_users)}")
        print()
        print("✅ اكتمل الترحيل بنجاح!")
        print("=" * 60)
        
        sqlite_session.close()
        pg_session.close()
        return True
        
    except Exception as e:
        print()
        print("❌ خطأ في الترحيل:")
        print(f"   {e}")
        import traceback
        traceback.print_exc()
        print()
        return False


if __name__ == "__main__":
    try:
        success = migrate_data()
        sys.exit(0 if success else 1)
    except KeyboardInterrupt:
        print("\n\n⚠️  تم إلغاء العملية")
        sys.exit(1)

