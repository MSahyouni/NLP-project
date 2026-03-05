from fastapi import Depends, HTTPException, status, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from api.auth.jwt import verify_token
from core.storage.database import get_database_engine, get_session_factory
from core.storage.user_model import User
from core.auth.audit import get_audit_logger
from configs.settings import settings

# Allow missing credentials when AUTH_DISABLED=True
security = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(security),
    request: Request = None
):
    # Auth disabled: return synthetic admin-like identity for local/single-user mode.
    if getattr(settings, "AUTH_DISABLED", False):
        return {
            "sub": "local",
            "role": "admin",
            "roles": ["admin"],
            "auth_disabled": True,
        }

    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
        )

    token = credentials.credentials
    payload = verify_token(token)

    if payload is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
        )
    
    # جلب معلومات المستخدم من قاعدة البيانات
    username = payload.get('sub')
    if username:
        engine = get_database_engine(settings.DATABASE_URL)
        Session = get_session_factory(engine)
        session = Session()
        
        try:
            user = session.query(User).filter(User.username == username).first()
            if user:
                # تحديث last_login
                from datetime import datetime
                user.last_login = datetime.now()
                session.commit()
                
                # تسجيل Audit Log
                if request:
                    audit_logger = get_audit_logger()
                    audit_logger.log(
                        user_id=user.id,
                        username=username,
                        action='api_access',
                        resource_type='api',
                        ip_address=request.client.host if request.client else None,
                        user_agent=request.headers.get('user-agent')
                    )
        finally:
            session.close()

    return payload
