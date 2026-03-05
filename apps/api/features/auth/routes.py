# api/auth/routes.py
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from api.auth.jwt import create_access_token
from api.auth.security import verify_password
from core.storage.database import get_database_engine
from core.storage.user_model import User
from sqlalchemy.orm import sessionmaker
from configs.settings import settings

router = APIRouter(prefix="/auth", tags=["Authentication"])


class LoginRequest(BaseModel):
    """طلب تسجيل الدخول"""
    username: str
    password: str


# كلمات مرور افتراضية ممنوعة في الإنتاج (تأمين)
_DEFAULT_INSECURE_USER = "admin"
_DEFAULT_INSECURE_PASSWORD = "admin123"


@router.post("/login")
def login(login_data: LoginRequest):
    """تسجيل الدخول والحصول على JWT token"""
    try:
        # منع استخدام admin/admin123 في بيئة الإنتاج
        if settings.ENVIRONMENT and settings.ENVIRONMENT.lower() == "production":
            if (login_data.username.strip().lower() == _DEFAULT_INSECURE_USER
                    and login_data.password == _DEFAULT_INSECURE_PASSWORD):
                raise HTTPException(
                    status_code=403,
                    detail="استخدام كلمة المرور الافتراضية غير مسموح في بيئة الإنتاج. يرجى تغيير كلمة مرور المستخدم admin.",
                )

        engine = get_database_engine(settings.DATABASE_URL)
        Session = sessionmaker(bind=engine)
        session = Session()
        
        try:
            user = session.query(User).filter(User.username == login_data.username).first()
            
            if not user:
                raise HTTPException(status_code=401, detail="Invalid credentials")
            
            if not user.is_active:
                raise HTTPException(status_code=401, detail="User is inactive")
            
            if not verify_password(login_data.password, user.hashed_password):
                raise HTTPException(status_code=401, detail="Invalid credentials")

            # تعيين role افتراضي إذا لم يكن للمستخدم أي role
            if not user.roles:
                from core.auth.rbac import get_rbac_manager
                rbac_manager = get_rbac_manager()
                # إذا كان المستخدم admin، أعطه role admin
                if user.username == "admin":
                    rbac_manager.assign_role_to_user(user.id, "admin")
                elif user.username == "executive":
                    rbac_manager.assign_role_to_user(user.id, "executive")
                else:
                    # للمستخدمين الآخرين، أعطهم role viewer
                    rbac_manager.assign_role_to_user(user.id, "viewer")
            
            # إضافة role إلى JWT token
            user_roles = [role.name for role in user.roles]

            # إضافة role إلى JWT payload
            user_roles = [role.name for role in user.roles]
            token = create_access_token({
                "sub": user.username,
                "role": user_roles[0] if user_roles else "viewer",
                "roles": user_roles
            })
            return {
                "access_token": token,
                "token_type": "bearer",
                "role": user_roles[0] if user_roles else "viewer"
            }
        finally:
            session.close()
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"خطأ في تسجيل الدخول: {str(e)}")
