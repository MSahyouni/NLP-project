"""
Enhanced Arabic NER
NER عربي محسّن - أسماء مركبة، ألقاب، كنى، لهجات
"""

import logging
import re
from typing import List, Dict, Optional, Set
from collections import defaultdict

logger = logging.getLogger(__name__)


class EnhancedArabicNER:
    """NER عربي محسّن مع دعم اللهجات والعربية الصحفية"""
    
    def __init__(self):
        """تهيئة Enhanced NER"""
        # ألقاب شائعة
        self.titles = {
            'religious': ['الشيخ', 'المفتي', 'الإمام', 'العلامة', 'الحاج', 'الحاجة'],
            'political': ['الرئيس', 'الوزير', 'المدير', 'المسؤول', 'النائب', 'السفير'],
            'military': ['الجنرال', 'العقيد', 'المقدم', 'الرائد', 'القائد'],
            'academic': ['الدكتور', 'الأستاذ', 'البروفيسور', 'المهندس'],
            'honorific': ['السيد', 'السيدة', 'الأستاذ', 'الأستاذة'],
        }
        
        # كنى شائعة
        self.kunyas = [
            'أبو', 'أم', 'ابن', 'بنت', 'أخت', 'أخ',
            'أبو محمد', 'أبو أحمد', 'أبو علي', 'أبو خالد',
            'أم محمد', 'أم أحمد', 'أم علي',
        ]
        
        # أنماط الأسماء المركبة
        self.compound_name_patterns = [
            r'([أ-ي]+\s+بن\s+[أ-ي]+)',  # محمد بن أحمد
            r'([أ-ي]+\s+[أ-ي]+\s+[أ-ي]+)',  # محمد أحمد علي
            r'(أبو\s+[أ-ي]+\s+[أ-ي]+)',  # أبو محمد أحمد
        ]
        
        # لهجات شائعة → فصحى
        self.dialect_normalization = {
            # لهجة شامية
            'شو': 'ما', 'وين': 'أين', 'كيف': 'كيف', 'ليش': 'لماذا',
            'هون': 'هنا', 'هناك': 'هناك', 'شلون': 'كيف',
            
            # لهجة مصرية
            'ازاي': 'كيف', 'فين': 'أين', 'ليه': 'لماذا',
            'عشان': 'لأن', 'على فكرة': 'بالمناسبة',
            
            # لهجة خليجية
            'شلونك': 'كيف حالك', 'وينك': 'أين أنت',
            'شلون': 'كيف', 'وين': 'أين',
            
            # لهجة مغربية
            'فين': 'أين', 'كيفاش': 'كيف', 'علاش': 'لماذا',
        }
        
        # أنماط العربية الصحفية
        self.journalistic_patterns = {
            'quotes': [
                r'"[^"]+"',  # اقتباس بين علامات تنصيص
                r'«[^»]+»',  # اقتباس عربي
            ],
            'sources': [
                r'مصدر\s+(?:مطلع|مقرب|مسؤول)',
                r'وفق\s+(?:ل|لمصادر|لمعلومات)',
            ],
        }
        
        logger.info("تم تهيئة Enhanced Arabic NER")
    
    def extract_entities(self, text: str) -> List[Dict]:
        """
        استخراج الكيانات المحسّن
        
        Args:
            text: النص المراد استخراج الكيانات منه
            
        Returns:
            قائمة الكيانات المستخرجة
        """
        # تطبيع اللهجات
        normalized_text = self._normalize_dialects(text)
        
        entities = []
        
        # 1. استخراج الأشخاص (مع ألقاب وكنى)
        persons = self._extract_persons(normalized_text)
        entities.extend(persons)
        
        # 2. استخراج المنظمات
        organizations = self._extract_organizations(normalized_text)
        entities.extend(organizations)
        
        # 3. استخراج الأماكن
        locations = self._extract_locations(normalized_text)
        entities.extend(locations)
        
        # 4. إزالة التكرار
        entities = self._deduplicate_entities(entities)
        
        logger.debug(f"تم استخراج {len(entities)} كيان محسّن")
        return entities
    
    def _normalize_dialects(self, text: str) -> str:
        """تطبيع اللهجات إلى فصحى"""
        normalized = text
        
        for dialect, fusha in self.dialect_normalization.items():
            # استبدال كامل للكلمة (مع حدود الكلمات)
            pattern = r'\b' + re.escape(dialect) + r'\b'
            normalized = re.sub(pattern, fusha, normalized, flags=re.IGNORECASE)
        
        return normalized
    
    def _extract_persons(self, text: str) -> List[Dict]:
        """استخراج الأشخاص مع ألقاب وكنى"""
        persons = []
        
        # البحث عن أسماء مع ألقاب
        for title_type, titles in self.titles.items():
            for title in titles:
                # نمط: لقب + اسم
                pattern = rf'{re.escape(title)}\s+([أ-ي]+(?:\s+[أ-ي]+)?)'
                matches = re.finditer(pattern, text, re.IGNORECASE)
                
                for match in matches:
                    name = match.group(1).strip()
                    full_name = f"{title} {name}"
                    
                    persons.append({
                        'text': full_name,
                        'label': 'PERSON',
                        'start_pos': match.start(),
                        'end_pos': match.end(),
                        'confidence': 0.85,
                        'metadata': {
                            'title': title,
                            'title_type': title_type,
                            'name': name,
                        }
                    })
        
        # البحث عن كنى
        for kunya in self.kunyas:
            pattern = rf'{re.escape(kunya)}\s+([أ-ي]+)'
            matches = re.finditer(pattern, text, re.IGNORECASE)
            
            for match in matches:
                name = match.group(1).strip()
                full_name = f"{kunya} {name}"
                
                persons.append({
                    'text': full_name,
                    'label': 'PERSON',
                    'start_pos': match.start(),
                    'end_pos': match.end(),
                    'confidence': 0.8,
                    'metadata': {
                        'kunya': kunya,
                        'name': name,
                    }
                })
        
        # البحث عن أسماء مركبة (محسّن)
        # نمط: اسم + بن + اسم
        pattern1 = r'\b([أ-ي]+\s+بن\s+[أ-ي]+(?:\s+[أ-ي]+)?)\b'
        matches = re.finditer(pattern1, text, re.IGNORECASE)
        for match in matches:
            full_name = match.group(1).strip()
            if not any(p['text'] == full_name for p in persons):
                persons.append({
                    'text': full_name,
                    'label': 'PERSON',
                    'start_pos': match.start(),
                    'end_pos': match.end(),
                    'confidence': 0.8,
                    'metadata': {'compound': True, 'type': 'ibn'},
                })
        
        # نمط: اسم + اسم + اسم (ثلاثة أسماء)
        pattern2 = r'\b([أ-ي]+\s+[أ-ي]+\s+[أ-ي]+)\b'
        matches = re.finditer(pattern2, text, re.IGNORECASE)
        for match in matches:
            full_name = match.group(1).strip()
            # تجنب الكلمات الشائعة
            if not any(word in ['قال أن', 'أعلن أن', 'أكد أن'] for word in full_name.split()):
                if not any(p['text'] == full_name for p in persons):
                    persons.append({
                        'text': full_name,
                        'label': 'PERSON',
                        'start_pos': match.start(),
                        'end_pos': match.end(),
                        'confidence': 0.7,
                        'metadata': {'compound': True, 'type': 'triple'},
                    })
        
        return persons
    
    def _extract_organizations(self, text: str) -> List[Dict]:
        """استخراج المنظمات"""
        organizations = []
        
        # أنماط المنظمات
        org_patterns = [
            r'(وزارة\s+[أ-ي]+)',
            r'(هيئة\s+[أ-ي]+)',
            r'(مؤسسة\s+[أ-ي]+)',
            r'(شركة\s+[أ-ي]+)',
            r'(منظمة\s+[أ-ي]+)',
            r'(حزب\s+[أ-ي]+)',
            r'(حركة\s+[أ-ي]+)',
            r'(جيش\s+[أ-ي]+)',
            r'(قوات\s+[أ-ي]+)',
        ]
        
        for pattern in org_patterns:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            
            for match in matches:
                org_name = match.group(1).strip()
                
                organizations.append({
                    'text': org_name,
                    'label': 'ORGANIZATION',
                    'start_pos': match.start(),
                    'end_pos': match.end(),
                    'confidence': 0.8,
                    'metadata': {
                        'pattern': pattern,
                    }
                })
        
        return organizations
    
    def _extract_locations(self, text: str) -> List[Dict]:
        """استخراج الأماكن"""
        locations = []
        
        # أنماط الأماكن
        location_patterns = [
            r'(مدينة\s+[أ-ي]+)',
            r'(قرية\s+[أ-ي]+)',
            r'(بلدة\s+[أ-ي]+)',
            r'(منطقة\s+[أ-ي]+)',
            r'(دولة\s+[أ-ي]+)',
            r'(عاصمة\s+[أ-ي]+)',
        ]
        
        # مدن شائعة
        common_cities = [
            'دمشق', 'بغداد', 'القاهرة', 'بيروت', 'عمان', 'الرياض',
            'الدار البيضاء', 'تونس', 'الجزائر', 'الخرطوم', 'صنعاء',
            'طرابلس', 'بنغازي', 'غزة', 'رام الله', 'نابلس',
        ]
        
        for pattern in location_patterns:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            
            for match in matches:
                loc_name = match.group(1).strip()
                
                locations.append({
                    'text': loc_name,
                    'label': 'LOCATION',
                    'start_pos': match.start(),
                    'end_pos': match.end(),
                    'confidence': 0.85,
                })
        
        # البحث عن المدن الشائعة
        for city in common_cities:
            if city in text:
                idx = text.find(city)
                locations.append({
                    'text': city,
                    'label': 'LOCATION',
                    'start_pos': idx,
                    'end_pos': idx + len(city),
                    'confidence': 0.9,
                    'metadata': {
                        'common_city': True,
                    }
                })
        
        return locations
    
    def _deduplicate_entities(self, entities: List[Dict]) -> List[Dict]:
        """إزالة التكرار من الكيانات"""
        seen = set()
        unique_entities = []
        
        for entity in entities:
            # استخدام النص والموضع كمفتاح
            key = (entity['text'].lower(), entity['start_pos'], entity['end_pos'])
            
            if key not in seen:
                seen.add(key)
                unique_entities.append(entity)
        
        return unique_entities


# Singleton
_enhanced_ner_instance = None


def get_enhanced_ner() -> EnhancedArabicNER:
    """الحصول على مثيل Enhanced NER (Singleton)"""
    global _enhanced_ner_instance
    if _enhanced_ner_instance is None:
        _enhanced_ner_instance = EnhancedArabicNER()
    return _enhanced_ner_instance
