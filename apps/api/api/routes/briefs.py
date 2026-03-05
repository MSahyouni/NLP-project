"""
AI Briefs API - API endpoints للتقارير الموجزة
AI Briefs API endpoints
"""

import logging
from typing import Any, Dict, Optional

from fastapi import APIRouter, Body, Depends, HTTPException, status, Query
from fastapi.responses import Response

from core.reports.ai_brief import generate_ai_brief
from core.reports.pdf_brief import build_pdf_brief
from core.ai.schemas import LegacyAIBrief as AIBrief  # Use legacy format for API
from api.auth.deps import get_current_user
from core.auth.audit import get_audit_logger

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/briefs", tags=["AI Briefs"])


@router.post("/daily", response_model=AIBrief)
async def generate_daily_brief(
    current_user: dict = Depends(get_current_user)
):
    """
    توليد تقرير موجز يومي (آخر 24 ساعة)
    """
    try:
        brief = generate_ai_brief(period_hours=24)
        logger.info(f"Daily brief generated | User={current_user.get('username')}")
        try:
            get_audit_logger().log(
                user_id=current_user.get("sub"),
                username=current_user.get("sub", "unknown"),
                action="generate",
                resource_type="brief",
                resource_id="24h",
                details={"period_hours": 24},
            )
        except Exception as exc:
            logger.warning("Failed to log audit for brief: %s", exc)
        return brief
    except Exception as e:
        logger.error(f"Failed to generate daily brief | Error={e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"فشل في توليد التقرير الموجز اليومي: {str(e)}"
        )


@router.post("/weekly", response_model=AIBrief)
async def generate_weekly_brief(
    current_user: dict = Depends(get_current_user)
):
    """
    توليد تقرير موجز أسبوعي (آخر 168 ساعة = 7 أيام)
    """
    try:
        brief = generate_ai_brief(period_hours=168)
        logger.info(f"Weekly brief generated | User={current_user.get('username')}")
        try:
            get_audit_logger().log(
                user_id=current_user.get("sub"),
                username=current_user.get("sub", "unknown"),
                action="generate",
                resource_type="brief",
                resource_id="168h",
                details={"period_hours": 168},
            )
        except Exception as exc:
            logger.warning("Failed to log audit for brief: %s", exc)
        return brief
    except Exception as e:
        logger.error(f"Failed to generate weekly brief | Error={e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"فشل في توليد التقرير الموجز الأسبوعي: {str(e)}"
        )


@router.post("/custom", response_model=AIBrief)
async def generate_custom_brief(
    hours: int = Query(..., ge=1, le=720, description="عدد الساعات للفترة"),
    current_user: dict = Depends(get_current_user)
):
    """
    توليد تقرير موجز مخصص (1-720 ساعة)
    """
    try:
        brief = generate_ai_brief(period_hours=hours)
        logger.info(f"Custom brief generated | Period={hours}h | User={current_user.get('username')}")
        try:
            get_audit_logger().log(
                user_id=current_user.get("sub"),
                username=current_user.get("sub", "unknown"),
                action="generate",
                resource_type="brief",
                resource_id=f"custom_{hours}h",
                details={"period_hours": hours},
            )
        except Exception as exc:
            logger.warning("Failed to log audit for brief: %s", exc)
        return brief
    except Exception as e:
        logger.error(f"Failed to generate custom brief | Period={hours}h | Error={e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"فشل في توليد التقرير الموجز: {str(e)}"
        )


@router.get("/latest", response_model=AIBrief)
async def get_latest_brief(
    period: str = Query("daily", pattern="^(daily|weekly)$", description="نوع التقرير: daily أو weekly"),
    current_user: dict = Depends(get_current_user)
):
    """
    الحصول على آخر تقرير موجز (يتم توليده تلقائياً إذا لم يكن موجوداً)
    
    ملاحظة: حالياً يتم توليد التقرير عند كل طلب.
    لاحقاً يمكن إضافة cache أو حفظ في قاعدة البيانات.
    """
    try:
        period_hours = 24 if period == "daily" else 168
        brief = generate_ai_brief(period_hours=period_hours)
        return brief
    
    except Exception as e:
        logger.error(f"Failed to get latest brief | Period={period} | Error={e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"فشل في جلب التقرير الموجز: {str(e)}"
        )


@router.post("/export-pdf")
async def export_brief_pdf(
    body: Dict[str, Any] = Body(..., description="التقرير الموجز (نفس بنية /custom)"),
    current_user: dict = Depends(get_current_user),
):
    """
    تصدير التقرير الموجز كـ PDF منسق للقيادة (عنوان، تاريخ، ملخص، تنبيهات، أحداث، توصيات).
    """
    try:
        brief = body.get("brief", body)
        title = body.get("title") or brief.get("title") or "تقرير موجز AI"
        period_label = body.get("period_label") or brief.get("period") or ""
        pdf_bytes = build_pdf_brief(brief, title=title, period_label=period_label)
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={
                "Content-Disposition": "attachment; filename=brief_report.pdf",
            },
        )
    except Exception as e:
        logger.error(f"Failed to export brief PDF | Error={e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"فشل في تصدير التقرير PDF: {str(e)}",
        )
