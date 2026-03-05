"""
Ingestion Metrics
مقاييس جلب البيانات
"""

import logging
import time
from typing import Dict, List, Optional
from datetime import datetime, timedelta
from dataclasses import dataclass, field
from collections import defaultdict

logger = logging.getLogger(__name__)


@dataclass
class SourceMetrics:
    """مقاييس مصدر واحد"""
    source_id: str
    source_name: str
    source_type: str
    
    # إحصائيات الجلب
    fetch_count: int = 0
    success_count: int = 0
    error_count: int = 0
    
    # إحصائيات التكرار
    total_documents: int = 0
    duplicate_count: int = 0
    unique_count: int = 0
    
    # إحصائيات الوقت
    total_fetch_time: float = 0.0  # بالثواني
    avg_fetch_time: float = 0.0
    min_fetch_time: float = float('inf')
    max_fetch_time: float = 0.0
    
    # إحصائيات الأخطاء
    timeout_count: int = 0
    parse_error_count: int = 0
    network_error_count: int = 0
    other_error_count: int = 0
    
    # آخر تحديث
    last_fetch: Optional[datetime] = None
    last_success: Optional[datetime] = None
    last_error: Optional[datetime] = None
    
    def calculate_duplicate_rate(self) -> float:
        """حساب نسبة التكرار"""
        if self.total_documents == 0:
            return 0.0
        return (self.duplicate_count / self.total_documents) * 100
    
    def calculate_success_rate(self) -> float:
        """حساب نسبة النجاح"""
        if self.fetch_count == 0:
            return 0.0
        return (self.success_count / self.fetch_count) * 100
    
    def calculate_error_rate(self) -> float:
        """حساب نسبة الأخطاء"""
        if self.fetch_count == 0:
            return 0.0
        return (self.error_count / self.fetch_count) * 100
    
    def record_fetch(self, success: bool, fetch_time: float, error_type: Optional[str] = None):
        """تسجيل عملية جلب"""
        self.fetch_count += 1
        self.total_fetch_time += fetch_time
        self.last_fetch = datetime.now()
        
        if success:
            self.success_count += 1
            self.last_success = datetime.now()
        else:
            self.error_count += 1
            self.last_error = datetime.now()
            
            # تصنيف الأخطاء
            if error_type == 'timeout':
                self.timeout_count += 1
            elif error_type == 'parse':
                self.parse_error_count += 1
            elif error_type == 'network':
                self.network_error_count += 1
            else:
                self.other_error_count += 1
        
        # تحديث المتوسطات
        if self.fetch_count > 0:
            self.avg_fetch_time = self.total_fetch_time / self.fetch_count
        
        # تحديث Min/Max
        if fetch_time < self.min_fetch_time:
            self.min_fetch_time = fetch_time
        if fetch_time > self.max_fetch_time:
            self.max_fetch_time = fetch_time
    
    def record_documents(self, total: int, duplicates: int, unique: int):
        """تسجيل المستندات"""
        self.total_documents += total
        self.duplicate_count += duplicates
        self.unique_count += unique


@dataclass
class IngestionMetrics:
    """مقاييس جلب البيانات الإجمالية"""
    start_time: datetime = field(default_factory=datetime.now)
    end_time: Optional[datetime] = None
    
    # إحصائيات عامة
    total_sources: int = 0
    active_sources: int = 0
    
    # إحصائيات المستندات
    total_documents_fetched: int = 0
    total_duplicates: int = 0
    total_unique: int = 0
    
    # إحصائيات الوقت
    total_duration: float = 0.0  # بالثواني
    
    # مقاييس المصادر
    source_metrics: Dict[str, SourceMetrics] = field(default_factory=dict)
    
    def get_overall_duplicate_rate(self) -> float:
        """حساب نسبة التكرار الإجمالية"""
        if self.total_documents_fetched == 0:
            return 0.0
        return (self.total_duplicates / self.total_documents_fetched) * 100
    
    def get_source_metrics(self, source_id: str) -> Optional[SourceMetrics]:
        """الحصول على مقاييس مصدر محدد"""
        return self.source_metrics.get(source_id)
    
    def add_source_metrics(self, metrics: SourceMetrics):
        """إضافة مقاييس مصدر"""
        self.source_metrics[metrics.source_id] = metrics
    
    def finish(self):
        """إنهاء جمع المقاييس"""
        self.end_time = datetime.now()
        if self.start_time:
            self.total_duration = (self.end_time - self.start_time).total_seconds()
    
    def to_dict(self) -> Dict:
        """تحويل إلى dictionary"""
        return {
            'start_time': self.start_time.isoformat() if self.start_time else None,
            'end_time': self.end_time.isoformat() if self.end_time else None,
            'total_sources': self.total_sources,
            'active_sources': self.active_sources,
            'total_documents_fetched': self.total_documents_fetched,
            'total_duplicates': self.total_duplicates,
            'total_unique': self.total_unique,
            'overall_duplicate_rate': self.get_overall_duplicate_rate(),
            'total_duration_seconds': self.total_duration,
            'source_metrics': {
                source_id: {
                    'source_name': m.source_name,
                    'source_type': m.source_type,
                    'fetch_count': m.fetch_count,
                    'success_count': m.success_count,
                    'error_count': m.error_count,
                    'success_rate': m.calculate_success_rate(),
                    'error_rate': m.calculate_error_rate(),
                    'total_documents': m.total_documents,
                    'duplicate_count': m.duplicate_count,
                    'unique_count': m.unique_count,
                    'duplicate_rate': m.calculate_duplicate_rate(),
                    'avg_fetch_time': m.avg_fetch_time,
                    'min_fetch_time': m.min_fetch_time if m.min_fetch_time != float('inf') else 0.0,
                    'max_fetch_time': m.max_fetch_time,
                    'timeout_count': m.timeout_count,
                    'parse_error_count': m.parse_error_count,
                    'network_error_count': m.network_error_count,
                    'other_error_count': m.other_error_count,
                    'last_fetch': m.last_fetch.isoformat() if m.last_fetch else None,
                    'last_success': m.last_success.isoformat() if m.last_success else None,
                    'last_error': m.last_error.isoformat() if m.last_error else None,
                }
                for source_id, m in self.source_metrics.items()
            }
        }


class MetricsCollector:
    """جامع المقاييس"""
    
    def __init__(self):
        """تهيئة جامع المقاييس"""
        self.current_metrics: Optional[IngestionMetrics] = None
        self.historical_metrics: List[IngestionMetrics] = []
    
    def start_collection(self) -> IngestionMetrics:
        """بدء جمع المقاييس"""
        self.current_metrics = IngestionMetrics()
        return self.current_metrics
    
    def finish_collection(self) -> Optional[IngestionMetrics]:
        """إنهاء جمع المقاييس"""
        if self.current_metrics:
            self.current_metrics.finish()
            self.historical_metrics.append(self.current_metrics)
            finished = self.current_metrics
            self.current_metrics = None
            return finished
        return None
    
    def get_current_metrics(self) -> Optional[IngestionMetrics]:
        """الحصول على المقاييس الحالية"""
        return self.current_metrics
    
    def get_historical_metrics(self, limit: int = 10) -> List[IngestionMetrics]:
        """الحصول على المقاييس التاريخية"""
        return self.historical_metrics[-limit:]
    
    def get_summary(self) -> Dict:
        """الحصول على ملخص المقاييس"""
        if not self.current_metrics:
            return {}
        
        return self.current_metrics.to_dict()


# Singleton
_metrics_collector = None


def get_metrics_collector() -> MetricsCollector:
    """الحصول على جامع المقاييس (Singleton)"""
    global _metrics_collector
    if _metrics_collector is None:
        _metrics_collector = MetricsCollector()
    return _metrics_collector
