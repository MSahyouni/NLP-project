"""
Data Models
نماذج البيانات الأساسية للنظام
"""

from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field


class Document(BaseModel):
    """نموذج المستند/المقال"""
    id: Optional[str] = None
    title: str
    content: str
    source: str  # مصدر المستند (RSS, website, etc.)
    source_url: str
    published_at: datetime
    collected_at: datetime = Field(default_factory=datetime.now)
    language: str = "ar"
    metadata: Dict[str, Any] = {}


class Entity(BaseModel):
    """نموذج الكيان المسماة"""
    id: Optional[str] = None
    text: str
    label: str  # PERSON, ORGANIZATION, LOCATION, EVENT, etc.
    confidence: float
    document_id: str
    start_pos: int
    end_pos: int
    metadata: Dict[str, Any] = {}


class Classification(BaseModel):
    """نموذج التصنيف"""
    document_id: str
    primary_category: str  # الفئة الرئيسية
    secondary_categories: List[str] = []  # فئات ثانوية متعددة
    confidence: float
    metadata: Dict[str, Any] = {}


class Event(BaseModel):
    """نموذج الحدث"""
    id: Optional[str] = None
    title: str
    description: str
    category: str
    entities: List[str]  # IDs of related entities
    documents: List[str]  # IDs of related documents
    first_seen: datetime
    last_updated: datetime
    trend_score: float = 0.0

    # حقول جديدة للتحليل AI
    ai_analysis: Optional[Dict[str, Any]] = None  # ناتج تحليل AI الكامل
    ai_summary: Optional[str] = None  # ملخص استخباراتي
    ai_importance_score: Optional[float] = None  # تقدير AI للأهمية
    ai_analyzed_at: Optional[datetime] = None  # وقت آخر تحليل
    
    metadata: Dict[str, Any] = {}


class Alert(BaseModel):
    """نموذج التنبيه"""
    id: Optional[str] = None
    event_id: str
    alert_type: str  # ANOMALY, TREND, THRESHOLD, etc.
    severity: str  # LOW, MEDIUM, HIGH, CRITICAL
    message: str
    created_at: datetime = Field(default_factory=datetime.now)
    acknowledged: bool = False
    metadata: Dict[str, Any] = {}

