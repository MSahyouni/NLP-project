"""
Metrics Routes
مسارات API للمقاييس
"""

from fastapi import APIRouter, HTTPException, Depends, Query
from typing import List, Optional
from datetime import datetime, timedelta
from api.auth.deps import get_current_user
from core.ingestion.metrics import get_metrics_collector, IngestionMetrics
from core.storage.database import get_database_engine, get_session_factory
from configs.settings import settings
from sqlalchemy import text

router = APIRouter(prefix="/metrics", tags=["Metrics"])


@router.get("/ingestion/current")
async def get_current_ingestion_metrics(
    current_user: dict = Depends(get_current_user)
):
    """الحصول على مقاييس الجلب الحالية"""
    try:
        metrics_collector = get_metrics_collector()
        current_metrics = metrics_collector.get_current_metrics()
        
        if not current_metrics:
            return {
                "status": "no_active_collection",
                "message": "لا توجد عملية جلب نشطة حالياً"
            }
        
        return {
            "status": "active",
            "metrics": current_metrics.to_dict()
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"خطأ: {str(e)}")


@router.get("/ingestion/historical")
async def get_historical_ingestion_metrics(
    limit: int = Query(10, ge=1, le=100, description="عدد السجلات"),
    current_user: dict = Depends(get_current_user)
):
    """الحصول على المقاييس التاريخية"""
    try:
        metrics_collector = get_metrics_collector()
        historical = metrics_collector.get_historical_metrics(limit=limit)
        
        return {
            "count": len(historical),
            "metrics": [m.to_dict() for m in historical]
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"خطأ: {str(e)}")


@router.get("/ingestion/summary")
async def get_ingestion_summary(
    days: int = Query(7, ge=1, le=30, description="عدد الأيام"),
    current_user: dict = Depends(get_current_user)
):
    """الحصول على ملخص المقاييس لفترة محددة"""
    try:
        metrics_collector = get_metrics_collector()
        historical = metrics_collector.get_historical_metrics(limit=100)
        
        # تصفية حسب الفترة
        cutoff_date = datetime.now() - timedelta(days=days)
        filtered = [
            m for m in historical
            if m.start_time and m.start_time >= cutoff_date
        ]
        
        if not filtered:
            return {
                "period_days": days,
                "total_collections": 0,
                "message": "لا توجد بيانات للفترة المحددة"
            }
        
        # حساب الإجماليات
        total_documents = sum(m.total_documents_fetched for m in filtered)
        total_duplicates = sum(m.total_duplicates for m in filtered)
        total_unique = sum(m.total_unique for m in filtered)
        total_duration = sum(m.total_duration for m in filtered)
        
        # حساب المتوسطات
        avg_documents = total_documents / len(filtered) if filtered else 0
        avg_duplicate_rate = (total_duplicates / total_documents * 100) if total_documents > 0 else 0
        avg_duration = total_duration / len(filtered) if filtered else 0
        
        # إحصائيات المصادر
        source_stats = {}
        for m in filtered:
            for source_id, source_metrics in m.source_metrics.items():
                if source_id not in source_stats:
                    source_stats[source_id] = {
                        'source_name': source_metrics.source_name,
                        'source_type': source_metrics.source_type,
                        'fetch_count': 0,
                        'success_count': 0,
                        'error_count': 0,
                        'total_documents': 0,
                        'total_duplicates': 0,
                        'total_unique': 0,
                        'total_fetch_time': 0.0
                    }
                
                stats = source_stats[source_id]
                stats['fetch_count'] += source_metrics.fetch_count
                stats['success_count'] += source_metrics.success_count
                stats['error_count'] += source_metrics.error_count
                stats['total_documents'] += source_metrics.total_documents
                stats['total_duplicates'] += source_metrics.duplicate_count
                stats['total_unique'] += source_metrics.unique_count
                stats['total_fetch_time'] += source_metrics.total_fetch_time
        
        # حساب المتوسطات للمصادر
        for source_id, stats in source_stats.items():
            if stats['fetch_count'] > 0:
                stats['success_rate'] = (stats['success_count'] / stats['fetch_count']) * 100
                stats['error_rate'] = (stats['error_count'] / stats['fetch_count']) * 100
                stats['avg_fetch_time'] = stats['total_fetch_time'] / stats['fetch_count']
            else:
                stats['success_rate'] = 0.0
                stats['error_rate'] = 0.0
                stats['avg_fetch_time'] = 0.0
            
            if stats['total_documents'] > 0:
                stats['duplicate_rate'] = (stats['total_duplicates'] / stats['total_documents']) * 100
            else:
                stats['duplicate_rate'] = 0.0
        
        return {
            "period_days": days,
            "total_collections": len(filtered),
            "summary": {
                "total_documents": total_documents,
                "total_duplicates": total_duplicates,
                "total_unique": total_unique,
                "overall_duplicate_rate": avg_duplicate_rate,
                "avg_documents_per_collection": avg_documents,
                "avg_duration_seconds": avg_duration,
                "total_duration_seconds": total_duration
            },
            "source_statistics": source_stats
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"خطأ: {str(e)}")


@router.get("/ingestion/sources/{source_id}")
async def get_source_metrics(
    source_id: str,
    days: int = Query(7, ge=1, le=30, description="عدد الأيام"),
    current_user: dict = Depends(get_current_user)
):
    """الحصول على مقاييس مصدر محدد"""
    try:
        metrics_collector = get_metrics_collector()
        historical = metrics_collector.get_historical_metrics(limit=100)
        
        # تصفية حسب الفترة والمصدر
        cutoff_date = datetime.now() - timedelta(days=days)
        filtered = [
            m for m in historical
            if m.start_time and m.start_time >= cutoff_date
        ]
        
        # جمع مقاييس المصدر
        source_metrics_list = []
        for m in filtered:
            source_metrics = m.get_source_metrics(source_id)
            if source_metrics:
                source_metrics_list.append(source_metrics)
        
        if not source_metrics_list:
            raise HTTPException(
                status_code=404,
                detail=f"لا توجد مقاييس للمصدر {source_id} في الفترة المحددة"
            )
        
        # حساب الإجماليات
        total_fetch = sum(m.fetch_count for m in source_metrics_list)
        total_success = sum(m.success_count for m in source_metrics_list)
        total_error = sum(m.error_count for m in source_metrics_list)
        total_documents = sum(m.total_documents for m in source_metrics_list)
        total_duplicates = sum(m.duplicate_count for m in source_metrics_list)
        total_unique = sum(m.unique_count for m in source_metrics_list)
        total_fetch_time = sum(m.total_fetch_time for m in source_metrics_list)
        
        # استخدام أول مصدر للحصول على المعلومات الأساسية
        first_metrics = source_metrics_list[0]
        
        return {
            "source_id": source_id,
            "source_name": first_metrics.source_name,
            "source_type": first_metrics.source_type,
            "period_days": days,
            "total_collections": len(source_metrics_list),
            "summary": {
                "fetch_count": total_fetch,
                "success_count": total_success,
                "error_count": total_error,
                "success_rate": (total_success / total_fetch * 100) if total_fetch > 0 else 0,
                "error_rate": (total_error / total_fetch * 100) if total_fetch > 0 else 0,
                "total_documents": total_documents,
                "duplicate_count": total_duplicates,
                "unique_count": total_unique,
                "duplicate_rate": (total_duplicates / total_documents * 100) if total_documents > 0 else 0,
                "avg_fetch_time": (total_fetch_time / total_fetch) if total_fetch > 0 else 0,
                "total_fetch_time": total_fetch_time
            },
            "recent_metrics": [
                {
                    "collection_time": m.last_fetch.isoformat() if m.last_fetch else None,
                    "fetch_count": m.fetch_count,
                    "success_count": m.success_count,
                    "error_count": m.error_count,
                    "documents": m.total_documents,
                    "duplicates": m.duplicate_count,
                    "unique": m.unique_count,
                    "avg_fetch_time": m.avg_fetch_time
                }
                for m in source_metrics_list[-10:]  # آخر 10 سجلات
            ]
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"خطأ: {str(e)}")


@router.get("/dashboard")
async def get_metrics_dashboard(
    days: int = Query(7, ge=1, le=30, description="عدد الأيام"),
    current_user: dict = Depends(get_current_user)
):
    """الحصول على لوحة المقاييس الكاملة"""
    try:
        # جمع جميع البيانات
        summary = await get_ingestion_summary(days=days, current_user=current_user)
        current = await get_current_ingestion_metrics(current_user=current_user)
        
        return {
            "period_days": days,
            "current_collection": current,
            "historical_summary": summary,
            "timestamp": datetime.now().isoformat()
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"خطأ: {str(e)}")
