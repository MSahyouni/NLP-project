"""
Audit Log Routes
مسارات API لسجل التدقيق
"""

import io
import csv
from fastapi import APIRouter, HTTPException, Depends, Query
from fastapi.responses import StreamingResponse
from typing import Optional
from datetime import datetime, timedelta
from api.auth.deps import get_current_user
from core.auth.audit import get_audit_logger
from core.auth.rbac import get_rbac_manager
from core.storage.database import get_database_engine, get_session_factory
from core.storage.user_model import User
from configs.settings import settings

router = APIRouter(prefix="/audit", tags=["Audit"])


@router.get("/logs")
async def get_audit_logs(
    user_id: Optional[str] = None,
    username: Optional[str] = None,
    resource_type: Optional[str] = None,
    resource_id: Optional[str] = None,
    limit: int = Query(100, ge=1, le=1000),
    current_user: dict = Depends(get_current_user)
):
    """الحصول على سجل التدقيق"""
    try:
        # التحقق من صلاحيات المستخدم
        username_current = current_user.get('sub')
        engine = get_database_engine(settings.DATABASE_URL)
        Session = get_session_factory(engine)
        session = Session()
        
        try:
            current_user_obj = session.query(User).filter(User.username == username_current).first()
            if not current_user_obj:
                raise HTTPException(status_code=401, detail="المستخدم غير موجود")
            
            rbac_manager = get_rbac_manager()
            if not rbac_manager.check_permission(current_user_obj.id, 'audit.read'):
                raise HTTPException(status_code=403, detail="ليس لديك صلاحية لقراءة سجل التدقيق")
            
            audit_logger = get_audit_logger()
            
            if resource_type:
                logs = audit_logger.get_resource_activity(resource_type, resource_id, limit)
            elif user_id or username:
                logs = audit_logger.get_user_activity(user_id, username, limit)
            else:
                # جلب جميع السجلات
                from core.storage.rbac_models import AuditLog
                logs_query = session.query(AuditLog).order_by(AuditLog.timestamp.desc()).limit(limit).all()
                logs = [
                    {
                        'id': log.id,
                        'user_id': log.user_id,
                        'username': log.username,
                        'action': log.action,
                        'resource_type': log.resource_type,
                        'resource_id': log.resource_id,
                        'ip_address': log.ip_address,
                        'timestamp': log.timestamp.isoformat(),
                        'details': log.details
                    }
                    for log in logs_query
                ]
            
            return {
                "logs": logs,
                "total": len(logs)
            }
        finally:
            session.close()
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"خطأ: {str(e)}")


@router.get("/user/{user_id}/activity")
async def get_user_activity(
    user_id: str,
    limit: int = Query(100, ge=1, le=1000),
    current_user: dict = Depends(get_current_user)
):
    """الحصول على نشاط مستخدم"""
    try:
        audit_logger = get_audit_logger()
        logs = audit_logger.get_user_activity(user_id=user_id, limit=limit)
        
        return {
            "user_id": user_id,
            "activity": logs,
            "total": len(logs)
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"خطأ: {str(e)}")


@router.get("/resource/{resource_type}/activity")
async def get_resource_activity(
    resource_type: str,
    resource_id: Optional[str] = None,
    limit: int = Query(100, ge=1, le=1000),
    current_user: dict = Depends(get_current_user)
):
    """الحصول على نشاط مورد"""
    try:
        audit_logger = get_audit_logger()
        logs = audit_logger.get_resource_activity(resource_type, resource_id, limit)
        
        return {
            "resource_type": resource_type,
            "resource_id": resource_id,
            "activity": logs,
            "total": len(logs)
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"خطأ: {str(e)}")


@router.get("/export")
async def export_audit_logs(
    from_date: Optional[str] = Query(None, description="بداية الفترة ISO8601 أو YYYY-MM-DD"),
    to_date: Optional[str] = Query(None, description="نهاية الفترة ISO8601 أو YYYY-MM-DD"),
    resource_type: Optional[str] = Query(None, description="نوع المورد: document, event, source, ..."),
    format: str = Query("json", description="صيغة التصدير: json أو csv"),
    limit: int = Query(5000, ge=1, le=50000),
    current_user: dict = Depends(get_current_user)
):
    """
    تصدير سجلات التدقيق لفترة محددة و/أو نوع مورد.
    يدعم JSON (استجابة مباشرة) و CSV (تحميل ملف).
    يتطلب صلاحية audit.read.
    """
    try:
        engine = get_database_engine(settings.DATABASE_URL)
        Session = get_session_factory(engine)
        session = Session()
        try:
            username_current = current_user.get("sub")
            user_obj = session.query(User).filter(User.username == username_current).first()
            if not user_obj:
                raise HTTPException(status_code=401, detail="المستخدم غير موجود")
            rbac_manager = get_rbac_manager()
            if not rbac_manager.check_permission(user_obj.id, "audit.read"):
                raise HTTPException(status_code=403, detail="ليس لديك صلاحية لقراءة سجل التدقيق")
        finally:
            session.close()

        from_dt = None
        to_dt = None
        if from_date:
            try:
                from_dt = datetime.fromisoformat(from_date.replace("Z", "+00:00"))
            except ValueError:
                from_dt = datetime.strptime(from_date, "%Y-%m-%d")
        if to_date:
            try:
                to_dt = datetime.fromisoformat(to_date.replace("Z", "+00:00"))
            except ValueError:
                to_dt = datetime.strptime(to_date + " 23:59:59", "%Y-%m-%d %H:%M:%S")

        audit_logger = get_audit_logger()
        logs = audit_logger.get_logs_export(
            from_date=from_dt,
            to_date=to_dt,
            resource_type=resource_type,
            limit=limit,
        )

        if format == "csv":
            buf = io.StringIO()
            writer = csv.writer(buf)
            writer.writerow(["id", "timestamp", "username", "user_id", "action", "resource_type", "resource_id", "ip_address", "details"])
            for row in logs:
                writer.writerow([
                    row.get("id"),
                    row.get("timestamp"),
                    row.get("username"),
                    row.get("user_id"),
                    row.get("action"),
                    row.get("resource_type"),
                    row.get("resource_id"),
                    row.get("ip_address"),
                    row.get("details") or "",
                ])
            buf.seek(0)
            return StreamingResponse(
                iter([buf.getvalue()]),
                media_type="text/csv",
                headers={"Content-Disposition": "attachment; filename=audit_logs.csv"},
            )

        return {"logs": logs, "total": len(logs)}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"خطأ: {str(e)}")
