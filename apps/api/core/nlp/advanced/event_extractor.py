"""
Advanced Event Extraction
استخراج الأحداث المتقدم (من؟ ماذا؟ أين؟ متى؟)
"""

import logging
import re
from typing import List, Dict, Optional
from datetime import datetime
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class ExtractedEvent:
    """حدث مستخرج"""
    what: str  # ماذا حدث؟
    who: Optional[str] = None  # من؟
    where: Optional[str] = None  # أين؟
    when: Optional[datetime] = None  # متى؟
    confidence: float = 0.0
    source_text: str = ""
    metadata: Dict = None
    
    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}


class EventExtractor:
    """مستخرج الأحداث المتقدم"""
    
    def __init__(self):
        """تهيئة مستخرج الأحداث"""
        # أنماط الأحداث الشائعة
        self.event_patterns = {
            'meeting': [
                r'(اجتماع|لقاء|مقابلة|زيارة|استقبال)\s+(?:مع|ل|في|بين)\s+([^،.]+)',
                r'([^،.]+)\s+(?:عقد|نظم|أقام)\s+(?:اجتماع|لقاء|مؤتمر)',
            ],
            'announcement': [
                r'(أعلن|أكد|صرح|نفى)\s+([^،.]+)\s+(?:أن|عن|بأن)',
                r'([^،.]+)\s+(?:أعلن|أكد|صرح)\s+(?:أن|عن)',
            ],
            'action': [
                r'([^،.]+)\s+(?:قام|نفذ|أجرى|بدأ|أنهى)\s+([^،.]+)',
                r'(تم|جرى|سيتم)\s+([^،.]+)',
            ],
            'movement': [
                r'([^،.]+)\s+(?:غادر|وصل|سافر|انتقل)\s+(?:إلى|من|في)\s+([^،.]+)',
                r'(انتقال|وصول|مغادرة)\s+([^،.]+)\s+(?:إلى|من|في)\s+([^،.]+)',
            ],
        }
        
        # أنماط الأماكن
        self.location_patterns = [
            r'في\s+([^،.]+?)(?:\s+،|\s+\.|$)',
            r'ب([^،.]+?)(?:\s+،|\s+\.|$)',
            r'من\s+([^،.]+?)(?:\s+،|\s+\.|$)',
            r'إلى\s+([^،.]+?)(?:\s+،|\s+\.|$)',
        ]
        
        # أنماط الأشخاص/المنظمات
        self.actor_patterns = [
            r'([^،.]+?)\s+(?:قال|أكد|صرح|أعلن|نفى)',
            r'(?:قال|أكد|صرح|أعلن)\s+([^،.]+?)\s+(?:أن|عن)',
            r'([^،.]+?)\s+(?:رئيس|وزير|مدير|مسؤول)',
        ]
        
        logger.info("تم تهيئة Event Extractor")
    
    def extract_events(self, text: str, reference_date: Optional[datetime] = None) -> List[ExtractedEvent]:
        """
        استخراج الأحداث من النص
        
        Args:
            text: النص المراد استخراج الأحداث منه
            reference_date: التاريخ المرجعي (للتطبيع الزمني)
            
        Returns:
            قائمة الأحداث المستخرجة
        """
        events = []
        
        # تقسيم النص إلى جمل
        sentences = self._split_into_sentences(text)
        
        for sentence in sentences:
            event = self._extract_event_from_sentence(sentence, reference_date)
            if event:
                events.append(event)
        
        logger.debug(f"تم استخراج {len(events)} حدث من النص")
        return events
    
    def _split_into_sentences(self, text: str) -> List[str]:
        """تقسيم النص إلى جمل"""
        # تقسيم على علامات الترقيم العربية
        sentences = re.split(r'[.!?؟]\s+', text)
        return [s.strip() for s in sentences if s.strip()]
    
    def _extract_event_from_sentence(self, sentence: str, reference_date: Optional[datetime] = None) -> Optional[ExtractedEvent]:
        """استخراج حدث من جملة واحدة"""
        # استخراج "ماذا" (الحدث)
        what = self._extract_what(sentence)
        if not what:
            return None
        
        # استخراج "من" (الفاعل)
        who = self._extract_who(sentence)
        
        # استخراج "أين" (المكان)
        where = self._extract_where(sentence)
        
        # استخراج "متى" (الزمان)
        when = self._extract_when(sentence, reference_date)
        
        # حساب الثقة
        confidence = self._calculate_confidence(what, who, where, when)
        
        return ExtractedEvent(
            what=what,
            who=who,
            where=where,
            when=when,
            confidence=confidence,
            source_text=sentence,
            metadata={
                'sentence_length': len(sentence),
                'has_actor': who is not None,
                'has_location': where is not None,
                'has_time': when is not None,
            }
        )
    
    def _extract_what(self, sentence: str) -> Optional[str]:
        """استخراج "ماذا" (الحدث)"""
        # البحث عن أنماط الأحداث
        for event_type, patterns in self.event_patterns.items():
            for pattern in patterns:
                match = re.search(pattern, sentence, re.IGNORECASE)
                if match:
                    # استخراج الفعل أو الحدث
                    event_text = match.group(0)
                    # تنظيف النص
                    event_text = re.sub(r'\s+', ' ', event_text).strip()
                    return event_text[:100]  # حد أقصى 100 حرف
        
        # إذا لم نجد نمط محدد، نأخذ أول فعل
        verbs = re.findall(r'\b(?:قام|أعلن|قال|أكد|نفذ|بدأ|أنهى|عقد|نظم|أقام)\b', sentence)
        if verbs:
            # أخذ الجملة حول الفعل
            verb_pos = sentence.find(verbs[0])
            start = max(0, verb_pos - 20)
            end = min(len(sentence), verb_pos + 50)
            return sentence[start:end].strip()
        
        return None
    
    def _extract_who(self, sentence: str) -> Optional[str]:
        """استخراج "من" (الفاعل)"""
        # البحث عن أنماط الفاعلين
        for pattern in self.actor_patterns:
            match = re.search(pattern, sentence, re.IGNORECASE)
            if match:
                actor = match.group(1).strip()
                # تنظيف النص
                actor = re.sub(r'\s+', ' ', actor)
                # إزالة كلمات زائدة
                actor = re.sub(r'^(?:أن|عن|بأن|في|من|إلى)\s+', '', actor)
                if len(actor) > 3:  # على الأقل 3 أحرف
                    return actor[:50]  # حد أقصى 50 حرف
        
        return None
    
    def _extract_where(self, sentence: str) -> Optional[str]:
        """استخراج "أين" (المكان)"""
        # البحث عن أنماط الأماكن
        for pattern in self.location_patterns:
            match = re.search(pattern, sentence, re.IGNORECASE)
            if match:
                location = match.group(1).strip()
                # تنظيف النص
                location = re.sub(r'\s+', ' ', location)
                # إزالة كلمات زائدة
                location = re.sub(r'\s+(?:،|\.|$)', '', location)
                if len(location) > 2:  # على الأقل حرفين
                    return location[:50]  # حد أقصى 50 حرف
        
        return None
    
    def _extract_when(self, sentence: str, reference_date: Optional[datetime] = None) -> Optional[datetime]:
        """استخراج "متى" (الزمان)"""
        # سيتم استخدام Temporal Normalizer
        from core.nlp.advanced.temporal_normalizer import TemporalNormalizer
        
        normalizer = TemporalNormalizer()
        return normalizer.normalize(sentence, reference_date)
    
    def _calculate_confidence(self, what: Optional[str], who: Optional[str], 
                             where: Optional[str], when: Optional[datetime]) -> float:
        """حساب ثقة الحدث"""
        confidence = 0.3  # أساسي
        
        if what:
            confidence += 0.4  # الحدث موجود
        
        if who:
            confidence += 0.15  # الفاعل موجود
        
        if where:
            confidence += 0.1  # المكان موجود
        
        if when:
            confidence += 0.05  # الزمان موجود
        
        return min(confidence, 1.0)


# Singleton
_event_extractor_instance = None


def get_event_extractor() -> EventExtractor:
    """الحصول على مثيل Event Extractor (Singleton)"""
    global _event_extractor_instance
    if _event_extractor_instance is None:
        _event_extractor_instance = EventExtractor()
    return _event_extractor_instance
