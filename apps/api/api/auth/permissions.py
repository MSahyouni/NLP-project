"""
Permission Decorators
مزخرفات الصلاحيات
"""

import inspect
from functools import wraps
from fastapi import HTTPException, Depends, Request
from api.auth.deps import get_current_user
from core.auth.rbac import get_rbac_manager


def require_permission(permission_name: str):
    """
    مزخرف للتحقق من الصلاحيات
    
    Usage:
        @router.get("/documents")
        @require_permission("documents.read")
        async def get_documents(current_user: dict = Depends(get_current_user)):
            ...
    """
    def decorator(func):
        # التحقق من معاملات الدالة - نمرر user/user_id فقط إذا قبلتها
        sig = inspect.signature(func)
        accepts_user = 'user' in sig.parameters
        accepts_user_id = 'user_id' in sig.parameters

        @wraps(func)
        async def wrapper(*args, **kwargs):
            # استخراج current_user من kwargs
            current_user = kwargs.get('current_user')
            if not current_user:
                # محاولة استخراج من args
                for arg in args:
                    if isinstance(arg, dict) and 'sub' in arg:
                        current_user = arg
                        break
            
            if not current_user:
                raise HTTPException(status_code=401, detail="المستخدم غير مصرح")
            
            username = current_user.get('sub')
            if not username:
                raise HTTPException(status_code=401, detail="المستخدم غير مصرح")

            # Auth disabled mode: bypass permission checks entirely
            try:
                from configs.settings import settings
                if getattr(settings, "AUTH_DISABLED", False):
                    if accepts_user_id:
                        kwargs['user_id'] = "local"
                    if accepts_user:
                        kwargs['user'] = {"id": "local", "username": username}
                    return await func(*args, **kwargs)
            except Exception:
                # If settings cannot be loaded, fall back to normal behavior
                pass
            
            # جلب معرف المستخدم من قاعدة البيانات
            from core.storage.database import get_database_engine, get_session_factory
            from core.storage.user_model import User
            from configs.settings import settings
            
            engine = get_database_engine(settings.DATABASE_URL)
            Session = get_session_factory(engine)
            session = Session()
            
            try:
                user = session.query(User).filter(User.username == username).first()
                if not user:
                    raise HTTPException(status_code=401, detail="المستخدم غير موجود")
                
                # التحقق من الصلاحية
                rbac_manager = get_rbac_manager()
                if not rbac_manager.check_permission(user.id, permission_name):
                    raise HTTPException(
                        status_code=403,
                        detail=f"ليس لديك صلاحية: {permission_name}"
                    )
                
                # إضافة user/user_id إلى kwargs فقط إذا الدالة تقبلهما
                if accepts_user:
                    kwargs['user'] = user
                if accepts_user_id:
                    kwargs['user_id'] = user.id
                
                return await func(*args, **kwargs)
            finally:
                session.close()
        
        return wrapper
    return decorator


def log_audit(action: str, resource_type: str):
    """
    مزخرف لتسجيل Audit Log
    
    Usage:
        @router.get("/documents/{doc_id}")
        @log_audit("read", "document")
        async def get_document(doc_id: str, current_user: dict = Depends(get_current_user)):
            ...
    """
    def decorator(func):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            from fastapi import Request
            
            # استخراج current_user
            current_user = kwargs.get('current_user')
            user_id = kwargs.get('user_id')
            username = current_user.get('sub') if current_user else None
            
            # استخراج resource_id من kwargs
            resource_id = kwargs.get('doc_id') or kwargs.get('event_id') or kwargs.get('source_id') or None
            
            # استخراج Request للحصول على IP و User Agent
            request = None
            for arg in args:
                if isinstance(arg, Request):
                    request = arg
                    break
            
            ip_address = None
            user_agent = None
            if request:
                ip_address = request.client.host if request.client else None
                user_agent = request.headers.get('user-agent')
            
            # تسجيل Audit Log
            from core.auth.audit import get_audit_logger
            audit_logger = get_audit_logger()
            audit_logger.log(
                user_id=user_id,
                username=username,
                action=action,
                resource_type=resource_type,
                resource_id=resource_id,
                ip_address=ip_address,
                user_agent=user_agent
            )
            
            return await func(*args, **kwargs)
        
        return wrapper
    return decorator
