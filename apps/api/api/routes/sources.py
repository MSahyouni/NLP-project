"""
Sources Routes
مسارات API للمصادر
"""

from fastapi import APIRouter, HTTPException, Depends, Query
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field
from datetime import datetime
from api.auth.deps import get_current_user
from core.ingestion.source_manager import SourceManager, SourceType, SourceTag
from core.storage.database import get_database_engine, get_session_factory, Source
from configs.settings import settings
from core.logging_config import get_logger
from core.sources.reliability import (
    effective_trust_score,
    grade_from_trust_score,
    trust_score_from_grade,
)

router = APIRouter(prefix="/sources", tags=["Sources"])
logger = get_logger(__name__)


class SourceCreateRequest(BaseModel):
    """طلب إنشاء مصدر"""
    name: str
    url: str
    source_type: str  # RSS, WEB, TWITTER
    source_tag: str = "MEDIA"  # OFFICIAL, SEMI_OFFICIAL, MEDIA, INDIVIDUAL
    trust_score: float = 0.5
    language: str = "ar"


class SourceUpdateRequest(BaseModel):
    """طلب تحديث مصدر"""
    name: Optional[str] = None
    url: Optional[str] = None
    source_tag: Optional[str] = None
    trust_score: Optional[float] = None
    language: Optional[str] = None
    is_enabled: Optional[bool] = None


class SourceResponse(BaseModel):
    """استجابة مصدر"""
    id: str
    name: str
    url: str
    canonical_url: Optional[str]
    source_type: str
    source_tag: str
    trust_score: float
    language: str
    is_active: bool
    is_enabled: bool
    last_checked: Optional[str]
    check_count: int
    success_count: int
    error_count: int
    created_at: str


class SourceProfileResponse(SourceResponse):
    """Source profile: legacy fields + P0-2 profile fields + computed values."""

    profile_type: Optional[str] = None  # media|social|ngo|gov|other
    reliability_grade: Optional[str] = None  # A-F
    bias_vector: Optional[Dict[str, Any]] = None
    historical_accuracy: Optional[int] = None  # 0-100
    notes: Optional[str] = None

    effective_trust_score: float = Field(..., ge=0.0, le=1.0)
    computed_grade: str = Field(..., description="Grade computed from trust_score when reliability_grade is missing")


class SourceEvaluateRequest(BaseModel):
    """Update source reliability/profile fields (P0-2)."""

    profile_type: Optional[str] = Field(None, description="media|social|ngo|gov|other")
    reliability_grade: Optional[str] = Field(None, description="A-F")
    bias_vector: Optional[Dict[str, Any]] = None
    historical_accuracy: Optional[int] = Field(None, ge=0, le=100)
    notes: Optional[str] = None
    trust_score: Optional[float] = Field(None, ge=0.0, le=1.0, description="Optional: keep backward compatibility")


@router.get("/", response_model=List[SourceResponse])
async def get_sources(
    source_type: Optional[str] = Query(None, description="نوع المصدر (RSS, WEB, TWITTER)"),
    enabled_only: bool = Query(True, description="فقط المصادر المفعلة"),
    min_trust_score: float = Query(0.0, ge=0.0, le=1.0, description="الحد الأدنى لـ Trust Score"),
    current_user: dict = Depends(get_current_user)
):
    """الحصول على قائمة المصادر"""
    try:
        source_manager = SourceManager()
        
        source_type_enum = None
        if source_type:
            try:
                source_type_enum = SourceType[source_type.upper()]
            except KeyError:
                raise HTTPException(status_code=400, detail=f"نوع مصدر غير صحيح: {source_type}")
        
        sources = source_manager.get_active_sources(
            source_type=source_type_enum,
            min_trust_score=min_trust_score,
            enabled_only=enabled_only
        )
        
        return [
            SourceResponse(
                id=source.id,
                name=source.name,
                url=source.url,
                canonical_url=source.canonical_url,
                source_type=source.source_type,
                source_tag=source.source_tag,
                trust_score=source.trust_score,
                language=source.language,
                is_active=source.is_active,
                is_enabled=source.is_enabled,
                last_checked=source.last_checked.isoformat() if source.last_checked else None,
                check_count=source.check_count,
                success_count=source.success_count,
                error_count=source.error_count,
                created_at=source.created_at.isoformat() if source.created_at else ""
            )
            for source in sources
        ]
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"خطأ: {str(e)}")


@router.get("/{source_id}", response_model=SourceResponse)
async def get_source(
    source_id: str,
    current_user: dict = Depends(get_current_user)
):
    """الحصول على مصدر محدد"""
    try:
        source_manager = SourceManager()
        source = source_manager.get_source_by_id(source_id)
        
        if not source:
            raise HTTPException(status_code=404, detail="المصدر غير موجود")
        
        return SourceResponse(
            id=source.id,
            name=source.name,
            url=source.url,
            canonical_url=source.canonical_url,
            source_type=source.source_type,
            source_tag=source.source_tag,
            trust_score=source.trust_score,
            language=source.language,
            is_active=source.is_active,
            is_enabled=source.is_enabled,
            last_checked=source.last_checked.isoformat() if source.last_checked else None,
            check_count=source.check_count,
            success_count=source.success_count,
            error_count=source.error_count,
            created_at=source.created_at.isoformat() if source.created_at else ""
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"خطأ: {str(e)}")


@router.get("/{source_id}/profile", response_model=SourceProfileResponse)
async def get_source_profile(
    source_id: str,
    current_user: dict = Depends(get_current_user),
):
    """
    Get full source profile (P0-2).

    Returns:
    - legacy fields (same as `SourceResponse`)
    - new profile fields (profile_type, reliability_grade, bias_vector, historical_accuracy, notes)
    - computed: effective_trust_score, computed_grade
    """
    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()
    try:
        source = session.query(Source).filter(Source.id == source_id).first()
        if not source:
            raise HTTPException(status_code=404, detail="المصدر غير موجود")

        eff = effective_trust_score(source)
        computed_grade = source.reliability_grade or grade_from_trust_score(source.trust_score)

        return SourceProfileResponse(
            id=source.id,
            name=source.name,
            url=source.url,
            canonical_url=source.canonical_url,
            source_type=source.source_type,
            source_tag=source.source_tag,
            trust_score=source.trust_score,
            language=source.language,
            is_active=source.is_active,
            is_enabled=source.is_enabled,
            last_checked=source.last_checked.isoformat() if source.last_checked else None,
            check_count=source.check_count,
            success_count=source.success_count,
            error_count=source.error_count,
            created_at=source.created_at.isoformat() if source.created_at else "",
            profile_type=getattr(source, "profile_type", None),
            reliability_grade=getattr(source, "reliability_grade", None),
            bias_vector=getattr(source, "bias_vector", None),
            historical_accuracy=getattr(source, "historical_accuracy", None),
            notes=getattr(source, "notes", None),
            effective_trust_score=eff,
            computed_grade=computed_grade,
        )
    finally:
        session.close()


@router.post("/{source_id}/evaluate", response_model=SourceProfileResponse)
async def evaluate_source(
    source_id: str,
    body: SourceEvaluateRequest,
    current_user: dict = Depends(get_current_user),
):
    """
    Evaluate/update source reliability profile (P0-2).

    Behavior:
    - Updates profile fields (profile_type, reliability_grade, bias_vector, historical_accuracy, notes)
    - Optionally updates trust_score (backward compatible)
    - If reliability_grade is provided and trust_score is not provided, trust_score is set from grade.
    """
    allowed_profile_types = {"media", "social", "ngo", "gov", "other"}

    if body.profile_type is not None:
        pt = body.profile_type.strip().lower()
        if pt not in allowed_profile_types:
            raise HTTPException(status_code=400, detail="profile_type غير صحيح (media|social|ngo|gov|other)")

    if body.reliability_grade is not None:
        g = body.reliability_grade.strip().upper()
        if g not in {"A", "B", "C", "D", "E", "F"}:
            raise HTTPException(status_code=400, detail="reliability_grade غير صحيح (A-F)")

    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()
    try:
        source = session.query(Source).filter(Source.id == source_id).first()
        if not source:
            raise HTTPException(status_code=404, detail="المصدر غير موجود")

        # Apply updates (additive fields)
        if body.profile_type is not None:
            source.profile_type = body.profile_type.strip().lower()
        if body.reliability_grade is not None:
            source.reliability_grade = body.reliability_grade.strip().upper()

        if body.bias_vector is not None:
            if not isinstance(body.bias_vector, dict):
                raise HTTPException(status_code=400, detail="bias_vector يجب أن يكون JSON object")
            source.bias_vector = body.bias_vector

        if body.historical_accuracy is not None:
            source.historical_accuracy = int(body.historical_accuracy)

        if body.notes is not None:
            source.notes = body.notes

        # Backward compatible trust_score update
        if body.trust_score is not None:
            source.trust_score = float(body.trust_score)
        else:
            # If grade set and trust_score not provided, sync trust_score from grade
            if body.reliability_grade is not None:
                try:
                    source.trust_score = trust_score_from_grade(source.reliability_grade)
                except ValueError:
                    raise HTTPException(status_code=400, detail="reliability_grade غير صحيح (A-F)")

        session.commit()
        session.refresh(source)

        eff = effective_trust_score(source)
        computed_grade = source.reliability_grade or grade_from_trust_score(source.trust_score)

        # Minimal audit trail in meta_data (additive; no schema changes)
        try:
            meta = source.meta_data if isinstance(source.meta_data, dict) else {}
            meta.setdefault("profile_updates", []).append(
                {
                    "updated_at": datetime.utcnow().isoformat(),
                    "updated_by": current_user.get("sub", "unknown"),
                    "fields": {
                        "profile_type": source.profile_type,
                        "reliability_grade": source.reliability_grade,
                        "historical_accuracy": source.historical_accuracy,
                    },
                }
            )
            source.meta_data = meta
            session.commit()
        except Exception as e:
            logger.warning("Failed to append source profile update meta: %s", e)
            session.rollback()

        return SourceProfileResponse(
            id=source.id,
            name=source.name,
            url=source.url,
            canonical_url=source.canonical_url,
            source_type=source.source_type,
            source_tag=source.source_tag,
            trust_score=source.trust_score,
            language=source.language,
            is_active=source.is_active,
            is_enabled=source.is_enabled,
            last_checked=source.last_checked.isoformat() if source.last_checked else None,
            check_count=source.check_count,
            success_count=source.success_count,
            error_count=source.error_count,
            created_at=source.created_at.isoformat() if source.created_at else "",
            profile_type=getattr(source, "profile_type", None),
            reliability_grade=getattr(source, "reliability_grade", None),
            bias_vector=getattr(source, "bias_vector", None),
            historical_accuracy=getattr(source, "historical_accuracy", None),
            notes=getattr(source, "notes", None),
            effective_trust_score=eff,
            computed_grade=computed_grade,
        )
    except HTTPException:
        session.rollback()
        raise
    except Exception as e:
        session.rollback()
        raise HTTPException(status_code=500, detail=f"خطأ: {str(e)}")
    finally:
        session.close()


@router.post("/", response_model=SourceResponse)
async def create_source(
    request: SourceCreateRequest,
    current_user: dict = Depends(get_current_user)
):
    """إنشاء مصدر جديد"""
    try:
        source_manager = SourceManager()
        
        # التحقق من source_type
        try:
            source_type_enum = SourceType[request.source_type.upper()]
        except KeyError:
            raise HTTPException(status_code=400, detail=f"نوع مصدر غير صحيح: {request.source_type}")
        
        # التحقق من source_tag
        try:
            source_tag_enum = SourceTag[request.source_tag.upper()]
        except KeyError:
            raise HTTPException(status_code=400, detail=f"تصنيف مصدر غير صحيح: {request.source_tag}")
        
        # التحقق من trust_score
        if not 0.0 <= request.trust_score <= 1.0:
            raise HTTPException(status_code=400, detail="Trust Score يجب أن يكون بين 0.0 و 1.0")
        
        # إنشاء المصدر
        source = source_manager.get_or_create_source(
            name=request.name,
            url=request.url,
            source_type=source_type_enum,
            source_tag=source_tag_enum,
            trust_score=request.trust_score,
            language=request.language
        )
        
        return SourceResponse(
            id=source.id,
            name=source.name,
            url=source.url,
            canonical_url=source.canonical_url,
            source_type=source.source_type,
            source_tag=source.source_tag,
            trust_score=source.trust_score,
            language=source.language,
            is_active=source.is_active,
            is_enabled=source.is_enabled,
            last_checked=source.last_checked.isoformat() if source.last_checked else None,
            check_count=source.check_count,
            success_count=source.success_count,
            error_count=source.error_count,
            created_at=source.created_at.isoformat() if source.created_at else ""
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"خطأ: {str(e)}")


@router.put("/{source_id}", response_model=SourceResponse)
async def update_source(
    source_id: str,
    request: SourceUpdateRequest,
    current_user: dict = Depends(get_current_user)
):
    """تحديث مصدر"""
    try:
        source_manager = SourceManager()
        source = source_manager.get_source_by_id(source_id)
        
        if not source:
            raise HTTPException(status_code=404, detail="المصدر غير موجود")
        
        engine = get_database_engine(settings.DATABASE_URL)
        Session = get_session_factory(engine)
        session = Session()
        
        try:
            # تحديث الحقول
            if request.name is not None:
                source.name = request.name
            if request.url is not None:
                from core.ingestion.url_utils import canonicalize_url
                source.url = request.url
                source.canonical_url = canonicalize_url(request.url)
            if request.source_tag is not None:
                try:
                    source_tag_enum = SourceTag[request.source_tag.upper()]
                    source.source_tag = source_tag_enum.value
                except KeyError:
                    raise HTTPException(status_code=400, detail=f"تصنيف مصدر غير صحيح: {request.source_tag}")
            if request.trust_score is not None:
                if not 0.0 <= request.trust_score <= 1.0:
                    raise HTTPException(status_code=400, detail="Trust Score يجب أن يكون بين 0.0 و 1.0")
                source.trust_score = request.trust_score
            if request.language is not None:
                source.language = request.language
            if request.is_enabled is not None:
                source.is_enabled = request.is_enabled
            
            session.commit()
            session.refresh(source)
            session.expunge(source)
            try:
                from core.auth.audit import get_audit_logger
                get_audit_logger().log(
                    user_id=current_user.get("sub"),
                    username=current_user.get("sub", "unknown"),
                    action="update",
                    resource_type="source",
                    resource_id=source_id,
                    details={"name": source.name},
                )
            except Exception as exc:
                import logging
                logging.getLogger(__name__).warning("Audit log failed: %s", exc)
            return SourceResponse(
                id=source.id,
                name=source.name,
                url=source.url,
                canonical_url=source.canonical_url,
                source_type=source.source_type,
                source_tag=source.source_tag,
                trust_score=source.trust_score,
                language=source.language,
                is_active=source.is_active,
                is_enabled=source.is_enabled,
                last_checked=source.last_checked.isoformat() if source.last_checked else None,
                check_count=source.check_count,
                success_count=source.success_count,
                error_count=source.error_count,
                created_at=source.created_at.isoformat() if source.created_at else ""
            )
        finally:
            session.close()
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"خطأ: {str(e)}")


@router.post("/{source_id}/enable")
async def enable_source(
    source_id: str,
    current_user: dict = Depends(get_current_user)
):
    """تفعيل مصدر"""
    try:
        source_manager = SourceManager()
        success = source_manager.enable_source(source_id)
        
        if not success:
            raise HTTPException(status_code=404, detail="المصدر غير موجود")
        try:
            from core.auth.audit import get_audit_logger
            get_audit_logger().log(
                user_id=current_user.get("sub"),
                username=current_user.get("sub", "unknown"),
                action="enable",
                resource_type="source",
                resource_id=source_id,
            )
        except Exception as exc:
            import logging
            logging.getLogger(__name__).warning("Audit log failed: %s", exc)
        return {"message": "تم تفعيل المصدر بنجاح", "success": True}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"خطأ: {str(e)}")


@router.post("/{source_id}/disable")
async def disable_source(
    source_id: str,
    current_user: dict = Depends(get_current_user)
):
    """تعطيل مصدر"""
    try:
        source_manager = SourceManager()
        success = source_manager.disable_source(source_id)
        
        if not success:
            raise HTTPException(status_code=404, detail="المصدر غير موجود")
        try:
            from core.auth.audit import get_audit_logger
            get_audit_logger().log(
                user_id=current_user.get("sub"),
                username=current_user.get("sub", "unknown"),
                action="disable",
                resource_type="source",
                resource_id=source_id,
            )
        except Exception as exc:
            import logging
            logging.getLogger(__name__).warning("Audit log failed: %s", exc)
        return {"message": "تم تعطيل المصدر بنجاح", "success": True}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"خطأ: {str(e)}")


@router.put("/{source_id}/trust-score")
async def update_trust_score(
    source_id: str,
    trust_score: float = Query(..., ge=0.0, le=1.0, description="Trust Score (0.0 - 1.0)"),
    current_user: dict = Depends(get_current_user)
):
    """تحديث Trust Score لمصدر"""
    try:
        source_manager = SourceManager()
        success = source_manager.update_source_trust_score(source_id, trust_score)
        
        if not success:
            raise HTTPException(status_code=404, detail="المصدر غير موجود")
        try:
            from core.auth.audit import get_audit_logger
            get_audit_logger().log(
                user_id=current_user.get("sub"),
                username=current_user.get("sub", "unknown"),
                action="update_trust_score",
                resource_type="source",
                resource_id=source_id,
                details={"trust_score": trust_score},
            )
        except Exception as exc:
            import logging
            logging.getLogger(__name__).warning("Audit log failed: %s", exc)
        return {"message": "تم تحديث Trust Score بنجاح", "success": True, "trust_score": trust_score}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"خطأ: {str(e)}")


@router.get("/stats/summary")
async def get_sources_stats(
    current_user: dict = Depends(get_current_user)
):
    """الحصول على إحصائيات المصادر"""
    try:
        engine = get_database_engine(settings.DATABASE_URL)
        Session = get_session_factory(engine)
        session = Session()
        
        try:
            total_sources = session.query(Source).count()
            active_sources = session.query(Source).filter(Source.is_active == True).count()
            enabled_sources = session.query(Source).filter(Source.is_enabled == True).count()
            
            # إحصائيات حسب النوع
            by_type = {}
            for source_type in SourceType:
                count = session.query(Source).filter(
                    Source.source_type == source_type.value,
                    Source.is_enabled == True
                ).count()
                by_type[source_type.value] = count
            
            # متوسط Trust Score
            avg_trust_score = session.query(
                __import__('sqlalchemy', fromlist=['func']).func.avg(Source.trust_score)
            ).filter(Source.is_enabled == True).scalar() or 0.0
            
            return {
                "total_sources": total_sources,
                "active_sources": active_sources,
                "enabled_sources": enabled_sources,
                "by_type": by_type,
                "avg_trust_score": round(avg_trust_score, 2)
            }
        finally:
            session.close()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"خطأ: {str(e)}")
