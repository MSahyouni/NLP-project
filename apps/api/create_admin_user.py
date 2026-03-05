from sqlalchemy.orm import sessionmaker
from core.storage.database import Base
from core.storage.user_model import User
from api.auth.security import hash_password
from configs.settings import settings
from sqlalchemy import create_engine

# إنشاء Engine بنفس إعدادات المشروع
engine = create_engine(settings.DATABASE_URL)

# ✅ إنشاء الجداول (هذا هو السطر المهم)
Base.metadata.create_all(bind=engine)

Session = sessionmaker(bind=engine)
db = Session()

# تهيئة RBAC أولاً (لضمان وجود الأدوار)
from core.auth.rbac import get_rbac_manager
rbac_manager = get_rbac_manager()

# إنشاء أو تحديث مستخدم admin
user = db.query(User).filter(User.username == "admin").first()
if not user:
    user = User(
        username="admin",
        hashed_password=hash_password("admin123")
    )
    db.add(user)
    db.flush()  # للحصول على user.id
    print("✅ Admin user created")
else:
    print("ℹ️ Admin user already exists")

# تعيين role admin للمستخدم
try:
    rbac_manager.assign_role_to_user(user.id, "admin")
    print("✅ Admin role assigned to user")
except Exception as e:
    print(f"⚠️ Warning: Could not assign admin role: {e}")

db.commit()
db.close()

print("✅ Admin user setup completed successfully")
