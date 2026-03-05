"""
Annotations API - ملاحظات بشرية
Human annotations on Events/Alerts/AI Outputs
"""

import logging
from typing import List, Optional, Dict
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from api.auth.deps import get_current_user
from core.storage.database import (
    get_database_engine,
    get_session_factory,
    Annotation
)
from configs.settings import settings
from datetime import datetime

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/annotations", tags=["Annotations"])


class AnnotationCreate(BaseModel):
    """نموذج إنشاء Annotation"""
    note: str
    tags: Optional[List[str]] = None


class AnnotationResponse(BaseModel):
    """نموذج Annotation Response"""
    id: str
    object_type: str
    object_id: str
    note: str
    tags: Optional[List[str]] = None
    created_by: str
    created_at: str
    updated_at: str


@router.get("/{object_type}/{object_id}", response_model=Dict)
async def get_annotations(
    object_type: str,
    object_id: str,
    current_user: dict = Depends(get_current_user)
):
    """الحصول على جميع الملاحظات لكائن"""
    try:
        engine = get_database_engine(settings.DATABASE_URL)
        Session = get_session_factory(engine)
        session = Session()
        
        try:
            annotations = session.query(Annotation).filter(
                Annotation.object_type == object_type,
                Annotation.object_id == object_id
            ).order_by(Annotation.created_at.desc()).all()
            
            return {
                "object_type": object_type,
                "object_id": object_id,
                "annotations": [
                    {
                        "id": ann.id,
                        "note": ann.note,
                        "tags": ann.tags if ann.tags else [],
                        "created_by": ann.created_by,
                        "created_at": ann.created_at.isoformat() if ann.created_at else None,
                        "updated_at": ann.updated_at.isoformat() if ann.updated_at else None
                    }
                    for ann in annotations
                ]
            }
        finally:
            session.close()
    
    except Exception as e:
        logger.error(f"Failed to get annotations | Type={object_type} | ID={object_id} | Error={e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"فشل في جلب الملاحظات: {str(e)}"
        )


@router.post("/{object_type}/{object_id}")
async def create_annotation(
    object_type: str,
    object_id: str,
    annotation: AnnotationCreate,
    current_user: dict = Depends(get_current_user)
):
    """إنشاء ملاحظة جديدة"""
    try:
        engine = get_database_engine(settings.DATABASE_URL)
        Session = get_session_factory(engine)
        session = Session()
        
        try:
            # الحصول على user_id
            from core.storage.user_model import User
            user = session.query(User).filter(User.username == current_user.get("sub")).first()
            if not user:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="المستخدم غير موجود"
                )
            
            # إنشاء Annotation
            new_annotation = Annotation(
                object_type=object_type,
                object_id=object_id,
                note=annotation.note,
                tags=annotation.tags if annotation.tags else None,
                created_by=user.id
            )
            
            session.add(new_annotation)
            session.commit()
            session.refresh(new_annotation)
            
            logger.info(f"Annotation created | Type={object_type} | ID={object_id} | User={user.username}")
            
            return {
                "id": new_annotation.id,
                "object_type": new_annotation.object_type,
                "object_id": new_annotation.object_id,
                "note": new_annotation.note,
                "tags": new_annotation.tags if new_annotation.tags else [],
                "created_by": new_annotation.created_by,
                "created_at": new_annotation.created_at.isoformat() if new_annotation.created_at else None
            }
            
        finally:
            session.close()
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to create annotation | Type={object_type} | ID={object_id} | Error={e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"فشل في إنشاء الملاحظة: {str(e)}"
        )


@router.delete("/{annotation_id}")
async def delete_annotation(
    annotation_id: str,
    current_user: dict = Depends(get_current_user)
):
    """حذف ملاحظة (فقط منشئها)"""
    try:
        engine = get_database_engine(settings.DATABASE_URL)
        Session = get_session_factory(engine)
        session = Session()
        
        try:
            # الحصول على user_id
            from core.storage.user_model import User
            user = session.query(User).filter(User.username == current_user.get("sub")).first()
            if not user:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="المستخدم غير موجود"
                )
            
            annotation = session.query(Annotation).filter(Annotation.id == annotation_id).first()
            if not annotation:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="الملاحظة غير موجودة"
                )
            
            # التحقق من الصلاحية (فقط منشئ الملاحظة أو admin)
            user_role = current_user.get("role", "viewer")
            if annotation.created_by != user.id and user_role != "admin":
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="ليس لديك صلاحية لحذف هذه الملاحظة"
                )
            
            session.delete(annotation)
            session.commit()
            
            logger.info(f"Annotation deleted | ID={annotation_id} | User={user.username}")
            
            return {"status": "deleted", "id": annotation_id}
            
        finally:
            session.close()
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to delete annotation | ID={annotation_id} | Error={e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"فشل في حذف الملاحظة: {str(e)}"
        )
