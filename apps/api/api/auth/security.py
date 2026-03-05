from datetime import datetime, timedelta
from jose import jwt
import bcrypt  # Using bcrypt directly
from configs.settings import settings


def hash_password(password: str) -> str:
    """تشفير كلمة المرور باستخدام bcrypt"""
    password_bytes = password.encode('utf-8')
    salt = bcrypt.gensalt()
    hashed = bcrypt.hashpw(password_bytes, salt)
    return hashed.decode('utf-8')


def verify_password(password: str, hashed_password: str) -> bool:
    """التحقق من كلمة المرور"""
    try:
        password_bytes = password.encode('utf-8')
        hashed_bytes = hashed_password.encode('utf-8')
        return bcrypt.checkpw(password_bytes, hashed_bytes)
    except Exception:
        return False