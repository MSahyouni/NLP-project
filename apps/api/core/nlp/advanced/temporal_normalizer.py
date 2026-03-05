"""
Temporal Normalization
تطبيع التواريخ والزمن (اليوم، أمس، قبل أسبوع)
"""

import logging
import re
from typing import Optional
from datetime import datetime, timedelta
from dateutil.relativedelta import relativedelta

logger = logging.getLogger(__name__)


class TemporalNormalizer:
    """مطبع التواريخ والزمن"""
    
    def __init__(self):
        """تهيئة Temporal Normalizer"""
        # أنماط الزمن النسبي
        self.relative_patterns = {
            'today': [
                r'اليوم',
                r'هذا اليوم',
                r'في يومنا هذا',
            ],
            'yesterday': [
                r'أمس',
                r'الأمس',
                r'يوم أمس',
            ],
            'tomorrow': [
                r'غداً',
                r'غدا',
                r'الغد',
                r'يوم غد',
            ],
            'this_week': [
                r'هذا الأسبوع',
                r'خلال الأسبوع',
                r'خلال هذا الأسبوع',
            ],
            'last_week': [
                r'الأسبوع الماضي',
                r'الأسبوع المنصرم',
                r'قبل أسبوع',
                r'خلال الأسبوع الماضي',
            ],
            'next_week': [
                r'الأسبوع القادم',
                r'الأسبوع المقبل',
                r'الأسبوع القابل',
            ],
            'this_month': [
                r'هذا الشهر',
                r'خلال الشهر',
                r'خلال هذا الشهر',
            ],
            'last_month': [
                r'الشهر الماضي',
                r'الشهر المنصرم',
                r'قبل شهر',
                r'خلال الشهر الماضي',
            ],
            'next_month': [
                r'الشهر القادم',
                r'الشهر المقبل',
            ],
            'this_year': [
                r'هذا العام',
                r'خلال العام',
                r'خلال هذا العام',
            ],
            'last_year': [
                r'العام الماضي',
                r'السنة الماضية',
                r'قبل عام',
                r'قبل سنة',
            ],
        }
        
        # أنماط الفترات
        self.duration_patterns = [
            (r'قبل\s+(\d+)\s+ساعة', 'hours'),
            (r'قبل\s+(\d+)\s+يوم', 'days'),
            (r'قبل\s+(\d+)\s+أسبوع', 'weeks'),
            (r'قبل\s+(\d+)\s+شهر', 'months'),
            (r'قبل\s+(\d+)\s+عام', 'years'),
            (r'قبل\s+(\d+)\s+سنة', 'years'),
            (r'منذ\s+(\d+)\s+ساعة', 'hours'),
            (r'منذ\s+(\d+)\s+يوم', 'days'),
            (r'منذ\s+(\d+)\s+أسبوع', 'weeks'),
            (r'منذ\s+(\d+)\s+شهر', 'months'),
            (r'منذ\s+(\d+)\s+عام', 'years'),
            (r'منذ\s+(\d+)\s+سنة', 'years'),
        ]
        
        # أنماط التواريخ المطلقة
        self.absolute_patterns = [
            r'(\d{1,2})[/-](\d{1,2})[/-](\d{4})',  # DD/MM/YYYY
            r'(\d{4})[/-](\d{1,2})[/-](\d{1,2})',  # YYYY/MM/DD
        ]
        
        logger.info("تم تهيئة Temporal Normalizer")
    
    def normalize(self, text: str, reference_date: Optional[datetime] = None) -> Optional[datetime]:
        """
        تطبيع التواريخ في النص
        
        Args:
            text: النص المراد تطبيع التواريخ فيه
            reference_date: التاريخ المرجعي (افتراضي: الآن)
            
        Returns:
            datetime مطبع أو None
        """
        if reference_date is None:
            reference_date = datetime.now()
        
        # 1. البحث عن زمن نسبي (اليوم، أمس، إلخ)
        relative_date = self._extract_relative_time(text, reference_date)
        if relative_date:
            return relative_date
        
        # 2. البحث عن فترة (قبل أسبوع، منذ يومين، إلخ)
        duration_date = self._extract_duration(text, reference_date)
        if duration_date:
            return duration_date
        
        # 3. البحث عن تاريخ مطلق
        absolute_date = self._extract_absolute_date(text)
        if absolute_date:
            return absolute_date
        
        return None
    
    def _extract_relative_time(self, text: str, reference_date: datetime) -> Optional[datetime]:
        """استخراج زمن نسبي"""
        for time_type, patterns in self.relative_patterns.items():
            for pattern in patterns:
                if re.search(pattern, text, re.IGNORECASE):
                    return self._apply_relative_time(time_type, reference_date)
        
        return None
    
    def _apply_relative_time(self, time_type: str, reference_date: datetime) -> datetime:
        """تطبيق زمن نسبي على التاريخ المرجعي"""
        if time_type == 'today':
            return reference_date.replace(hour=0, minute=0, second=0, microsecond=0)
        elif time_type == 'yesterday':
            return (reference_date - timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
        elif time_type == 'tomorrow':
            return (reference_date + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
        elif time_type == 'this_week':
            # بداية الأسبوع (السبت)
            days_since_saturday = (reference_date.weekday() + 2) % 7
            return (reference_date - timedelta(days=days_since_saturday)).replace(hour=0, minute=0, second=0, microsecond=0)
        elif time_type == 'last_week':
            days_since_saturday = (reference_date.weekday() + 2) % 7
            week_start = reference_date - timedelta(days=days_since_saturday)
            return (week_start - timedelta(days=7)).replace(hour=0, minute=0, second=0, microsecond=0)
        elif time_type == 'next_week':
            days_since_saturday = (reference_date.weekday() + 2) % 7
            week_start = reference_date - timedelta(days=days_since_saturday)
            return (week_start + timedelta(days=7)).replace(hour=0, minute=0, second=0, microsecond=0)
        elif time_type == 'this_month':
            return reference_date.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        elif time_type == 'last_month':
            return (reference_date - relativedelta(months=1)).replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        elif time_type == 'next_month':
            return (reference_date + relativedelta(months=1)).replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        elif time_type == 'this_year':
            return reference_date.replace(month=1, day=1, hour=0, minute=0, second=0, microsecond=0)
        elif time_type == 'last_year':
            return (reference_date - relativedelta(years=1)).replace(month=1, day=1, hour=0, minute=0, second=0, microsecond=0)
        
        return reference_date
    
    def _extract_duration(self, text: str, reference_date: datetime) -> Optional[datetime]:
        """استخراج فترة زمنية"""
        for pattern, unit in self.duration_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                value = int(match.group(1))
                
                # تحديد الاتجاه (قبل = ناقص، منذ = ناقص)
                if 'قبل' in match.group(0) or 'منذ' in match.group(0):
                    delta = self._create_delta(value, unit, negative=True)
                    return reference_date + delta
        
        return None
    
    def _create_delta(self, value: int, unit: str, negative: bool = False) -> timedelta:
        """إنشاء timedelta"""
        multiplier = -1 if negative else 1
        
        if unit == 'hours':
            return timedelta(hours=value * multiplier)
        elif unit == 'days':
            return timedelta(days=value * multiplier)
        elif unit == 'weeks':
            return timedelta(weeks=value * multiplier)
        elif unit == 'months':
            return relativedelta(months=value * multiplier)
        elif unit == 'years':
            return relativedelta(years=value * multiplier)
        
        return timedelta(0)
    
    def _extract_absolute_date(self, text: str) -> Optional[datetime]:
        """استخراج تاريخ مطلق"""
        for pattern in self.absolute_patterns:
            match = re.search(pattern, text)
            if match:
                try:
                    groups = match.groups()
                    if len(groups[0]) == 4:  # YYYY/MM/DD
                        year, month, day = int(groups[0]), int(groups[1]), int(groups[2])
                    else:  # DD/MM/YYYY
                        day, month, year = int(groups[0]), int(groups[1]), int(groups[2])
                    
                    return datetime(year, month, day)
                except (ValueError, IndexError):
                    continue
        
        return None


# Singleton
_temporal_normalizer_instance = None


def get_temporal_normalizer() -> TemporalNormalizer:
    """الحصول على مثيل Temporal Normalizer (Singleton)"""
    global _temporal_normalizer_instance
    if _temporal_normalizer_instance is None:
        _temporal_normalizer_instance = TemporalNormalizer()
    return _temporal_normalizer_instance
