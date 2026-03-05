"""
RBAC Routes
مسارات API للصلاحيات والأدوار
"""

from fastapi import APIRouter, HTTPException, Depends
from typing import List, Optional
from pydantic import BaseModel
from api.auth.deps import get_current_user
from core.auth.rbac import get_rbac_manager
from core.storage.database import get_database_engine, get_session_factory
from core.storage.user_model import User
from configs.settings import settings

router = APIRouter(prefix="/rbac", tags=["RBAC"])


class AssignRoleRequest(BaseModel):
    """طلب تعيين دور"""
    user_id: str
    role_name: str


class PermissionResponse(BaseModel):
    """استجابة الصلاحية"""
    name: str
    display_name: str
    resource: str
    action: str


class RoleResponse(BaseModel):
    """استجابة الدور"""
    id: str
    name: str
    display_name: str
    description: Optional[str]
    permissions: List[PermissionResponse]


@router.get("/permissions")
async def get_permissions(current_user: dict = Depends(get_current_user)):
    """الحصول على جميع الصلاحيات"""
    try:
        rbac_manager = get_rbac_manager()
        engine = get_database_engine(settings.DATABASE_URL)
        Session = get_session_factory(engine)
        session = Session()
        
        try:
            from core.storage.rbac_models import Permission
            permissions = session.query(Permission).all()
            
            return {
                "permissions": [
                    {
                        "id": perm.id,
                        "name": perm.name,
                        "display_name": perm.display_name,
                        "resource": perm.resource,
                        "action": perm.action
                    }
                    for perm in permissions
                ]
            }
        finally:
            session.close()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"خطأ: {str(e)}")


@router.get("/roles")
async def get_roles(current_user: dict = Depends(get_current_user)):
    """الحصول على جميع الأدوار"""
    try:
        engine = get_database_engine(settings.DATABASE_URL)
        Session = get_session_factory(engine)
        session = Session()
        
        try:
            from core.storage.rbac_models import Role
            roles = session.query(Role).all()
            
            return {
                "roles": [
                    {
                        "id": role.id,
                        "name": role.name,
                        "display_name": role.display_name,
                        "description": role.description,
                        "permissions": [
                            {
                                "name": perm.name,
                                "display_name": perm.display_name,
                                "resource": perm.resource,
                                "action": perm.action
                            }
                            for perm in role.permissions
                        ]
                    }
                    for role in roles
                ]
            }
        finally:
            session.close()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"خطأ: {str(e)}")


@router.get("/users/{user_id}/permissions")
async def get_user_permissions(
    user_id: str,
    current_user: dict = Depends(get_current_user)
):
    """الحصول على صلاحيات مستخدم"""
    try:
        rbac_manager = get_rbac_manager()
        permissions = rbac_manager.get_user_permissions(user_id)
        roles = rbac_manager.get_user_roles(user_id)
        
        return {
            "user_id": user_id,
            "roles": roles,
            "permissions": permissions
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"خطأ: {str(e)}")


@router.post("/assign-role")
async def assign_role(
    request: AssignRoleRequest,
    current_user: dict = Depends(get_current_user)
):
    """تعيين دور لمستخدم"""
    try:
        # التحقق من صلاحيات المستخدم الحالي
        username = current_user.get('sub')
        engine = get_database_engine(settings.DATABASE_URL)
        Session = get_session_factory(engine)
        session = Session()
        
        try:
            current_user_obj = session.query(User).filter(User.username == username).first()
            if not current_user_obj:
                raise HTTPException(status_code=401, detail="المستخدم غير موجود")
            
            rbac_manager = get_rbac_manager()
            if not rbac_manager.check_permission(current_user_obj.id, 'admin.full'):
                raise HTTPException(status_code=403, detail="ليس لديك صلاحية لتعيين الأدوار")
            
            # تعيين الدور
            success = rbac_manager.assign_role_to_user(request.user_id, request.role_name)
            
            if success:
                return {"message": "تم تعيين الدور بنجاح", "success": True}
            else:
                raise HTTPException(status_code=400, detail="فشل تعيين الدور")
        finally:
            session.close()
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"خطأ: {str(e)}")
