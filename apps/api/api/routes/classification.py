"""
Classification Routes
مسارات API للتصنيف
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import List, Optional
from core.storage.models import Document
from datetime import datetime
from slowapi import Limiter
from slowapi.util import get_remote_address
from fastapi import Request

router = APIRouter(prefix="/classification", tags=["Classification"])

limiter = Limiter(key_func=get_remote_address)

class ClassifyRequest(BaseModel):
    """طلب تصنيف نص"""
    text: str
    title: Optional[str] = None
    return_all: bool = False


class ClassifyResponse(BaseModel):
    """استجابة التصنيف"""
    primary_category: str
    primary_category_ar: str
    confidence: float
    secondary_categories: Optional[List[str]] = None
    all_scores: Optional[List[dict]] = None


@router.post("/", response_model=ClassifyResponse)
@limiter.limit("10/minute")
async def classify_text(request: Request, body: ClassifyRequest):
    """
    تصنيف نص واحد
    """
    try:
        # Lazy import لتجنب تحميل torch عند بدء API
        from core.nlp.pipeline import get_pipeline
        pipeline = get_pipeline()
        classifier = pipeline.classifier

        # ✅ الصحيح: نستخدم body وليس request
        full_text = f"{body.title}\n{body.text}" if body.title else body.text

        result = classifier.classify(
            full_text,
            return_all=body.return_all
        )

        return ClassifyResponse(**result)

    except ImportError:
        raise HTTPException(
            status_code=503,
            detail="خدمة التصنيف غير متاحة. يرجى تثبيت متطلبات NLP داخل البيئة الافتراضية: python -m pip install torch transformers"
        )
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"خطأ في التصنيف: {str(e)}"
        )



@router.post("/batch")
@limiter.limit("3/minute")
async def classify_batch(
    request: Request,
    texts: List[str],
    return_all: bool = False
):
    """
    تصنيف مجموعة نصوص
    
    Args:
        texts: قائمة النصوص
        return_all: إرجاع جميع الاحتمالات
        
    Returns:
        قائمة نتائج التصنيف
    """
    try:
        # Lazy import
        from core.nlp.pipeline import get_pipeline
        pipeline = get_pipeline()
        classifier = pipeline.classifier
        
        results = classifier.classify_batch(texts, return_all=return_all)
        
        return {"results": results, "count": len(results)}
        
    except ImportError as e:
        raise HTTPException(
            status_code=503, 
            detail="خدمة التصنيف غير متاحة. يرجى تثبيت متطلبات NLP داخل البيئة الافتراضية: python -m pip install torch transformers"
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"خطأ في التصنيف: {str(e)}")


@router.post("/document")
@limiter.limit("2/minute")
async def classify_document(
    request: Request,
    document: Document
):
    """
    تصنيف مستند كامل
    
    Args:
        document: المستند
        
    Returns:
        نتائج المعالجة الكاملة
    """
    try:
        # Lazy import
        from core.nlp.pipeline import get_pipeline
        pipeline = get_pipeline()
        result = pipeline.process_document(document)
        
        return result
        
    except ImportError as e:
        raise HTTPException(
            status_code=503, 
            detail="خدمة التصنيف غير متاحة. يرجى تثبيت متطلبات NLP داخل البيئة الافتراضية: python -m pip install torch transformers"
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"خطأ في المعالجة: {str(e)}")

