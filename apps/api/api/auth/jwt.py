# api/auth/jwt.py
from datetime import datetime, timedelta
from jose import jwt, JWTError
from configs.settings import settings


def create_access_token(data: dict, expires_delta: timedelta | None = None):
    """إنشاء JWT token"""
    to_encode = data.copy()
    expire = datetime.now() + (expires_delta or timedelta(
        minutes=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES
    ))
    to_encode.update({"exp": expire})
    return jwt.encode(
        to_encode,
        settings.JWT_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM
    )


def verify_token(token: str):
    """التحقق من JWT token"""
    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM]
        )
        return payload
    except JWTError:
        return None
