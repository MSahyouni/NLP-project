"""
Relation Extraction
استخراج العلاقات (شخص ↔ تنظيم ↔ مكان)
"""

import logging
import re
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class Relation:
    """علاقة بين كيانين"""
    entity1: str  # الكيان الأول
    entity1_type: str  # نوع الكيان الأول (PERSON, ORGANIZATION, LOCATION)
    entity2: str  # الكيان الثاني
    entity2_type: str  # نوع الكيان الثاني
    relation_type: str  # نوع العلاقة
    confidence: float = 0.0
    source_text: str = ""
    metadata: Dict = None
    
    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}


class RelationExtractor:
    """مستخرج العلاقات"""
    
    def __init__(self):
        """تهيئة مستخرج العلاقات"""
        # أنماط العلاقات (محسّنة)
        self.relation_patterns = {
            'works_for': [
                r'([^،.]+?)\s+(?:يعمل|يعملون|يعملن)\s+(?:في|ل|مع)\s+([^،.]+?)(?:\s+،|\s+\.|$)',
                r'([^،.]+?)\s+(?:موظف|موظفة|موظفون)\s+(?:في|ب|لدى)\s+([^،.]+?)(?:\s+،|\s+\.|$)',
                r'([^،.]+?)\s+(?:رئيس|مدير|وزير|مسؤول)\s+(?:في|ب|لدى)\s+([^،.]+?)(?:\s+،|\s+\.|$)',
            ],
            'located_in': [
                r'([^،.]+?)\s+(?:يقع|تقع|يوجد|موجود)\s+(?:في|ب)\s+([^،.]+?)(?:\s+،|\s+\.|$)',
                r'([^،.]+?)\s+(?:مدينة|قرية|بلدة)\s+([^،.]+?)(?:\s+،|\s+\.|$)',
            ],
            'member_of': [
                r'([^،.]+?)\s+(?:عضو|عضوة|أعضاء)\s+(?:في|ب|من)\s+([^،.]+?)(?:\s+،|\s+\.|$)',
                r'([^،.]+?)\s+(?:ينتمي|تنتمي|ينتمون)\s+(?:إلى|ل)\s+([^،.]+?)(?:\s+،|\s+\.|$)',
            ],
            'visits': [
                r'([^،.]+?)\s+(?:زار|زارت|زاروا|يزور|تزور)\s+([^،.]+?)(?:\s+،|\s+\.|$)',
                r'([^،.]+?)\s+(?:زيارة|زيارة إلى)\s+([^،.]+?)(?:\s+،|\s+\.|$)',
            ],
            'meets': [
                r'([^،.]+?)\s+(?:التقى|التقت|التقوا|يلتقي|تلتقي)\s+(?:مع|ب)\s+([^،.]+?)(?:\s+،|\s+\.|$)',
                r'([^،.]+?)\s+(?:لقاء|مقابلة)\s+(?:مع|ب)\s+([^،.]+?)(?:\s+،|\s+\.|$)',
            ],
        }
        
        # أنماط أنواع الكيانات
        self.entity_type_patterns = {
            'PERSON': [
                r'([^،.]+?)\s+(?:قال|أكد|صرح|أعلن|نفى)',
                r'(?:قال|أكد|صرح|أعلن)\s+([^،.]+?)\s+(?:أن|عن)',
                r'([^،.]+?)\s+(?:رئيس|وزير|مدير|مسؤول|مواطن|شخص)',
            ],
            'ORGANIZATION': [
                r'([^،.]+?)\s+(?:وزارة|هيئة|مؤسسة|شركة|منظمة|حزب|حركة)',
                r'(?:وزارة|هيئة|مؤسسة|شركة|منظمة|حزب|حركة)\s+([^،.]+)',
            ],
            'LOCATION': [
                r'([^،.]+?)\s+(?:مدينة|قرية|بلدة|منطقة|دولة|عاصمة)',
                r'(?:في|ب|من|إلى)\s+([^،.]+?)(?:\s+،|\s+\.|$)',
            ],
        }
        
        logger.info("تم تهيئة Relation Extractor")
    
    def extract_relations(self, text: str, entities: List[Dict]) -> List[Relation]:
        """
        استخراج العلاقات من النص
        
        Args:
            text: النص المراد استخراج العلاقات منه
            entities: قائمة الكيانات المستخرجة مسبقاً
            
        Returns:
            قائمة العلاقات المستخرجة
        """
        relations = []
        
        # تقسيم النص إلى جمل
        sentences = self._split_into_sentences(text)
        
        for sentence in sentences:
            # استخراج العلاقات من الجملة
            sentence_relations = self._extract_relations_from_sentence(sentence, entities)
            relations.extend(sentence_relations)
        
        logger.debug(f"تم استخراج {len(relations)} علاقة من النص")
        return relations
    
    def _split_into_sentences(self, text: str) -> List[str]:
        """تقسيم النص إلى جمل"""
        sentences = re.split(r'[.!?؟]\s+', text)
        return [s.strip() for s in sentences if s.strip()]
    
    def _extract_relations_from_sentence(self, sentence: str, entities: List[Dict]) -> List[Relation]:
        """استخراج العلاقات من جملة واحدة"""
        relations = []
        
        # البحث عن أنماط العلاقات
        for relation_type, patterns in self.relation_patterns.items():
            for pattern in patterns:
                matches = re.finditer(pattern, sentence, re.IGNORECASE)
                for match in matches:
                    entity1_text = match.group(1).strip()
                    entity2_text = match.group(2).strip()
                    
                    # تحديد أنواع الكيانات
                    entity1_type = self._detect_entity_type(entity1_text, entities)
                    entity2_type = self._detect_entity_type(entity2_text, entities)
                    
                    # إنشاء العلاقة
                    relation = Relation(
                        entity1=entity1_text[:50],
                        entity1_type=entity1_type,
                        entity2=entity2_text[:50],
                        entity2_type=entity2_type,
                        relation_type=relation_type,
                        confidence=self._calculate_relation_confidence(relation_type, entity1_type, entity2_type),
                        source_text=sentence,
                        metadata={
                            'pattern': pattern,
                            'match_text': match.group(0),
                        }
                    )
                    
                    relations.append(relation)
        
        return relations
    
    def _detect_entity_type(self, entity_text: str, entities: List[Dict]) -> str:
        """
        تحديد نوع الكيان
        
        Args:
            entity_text: نص الكيان
            entities: قائمة الكيانات المستخرجة مسبقاً
            
        Returns:
            نوع الكيان (PERSON, ORGANIZATION, LOCATION, UNKNOWN)
        """
        # البحث في قائمة الكيانات المستخرجة مسبقاً
        for entity in entities:
            if entity.get('text', '').lower() in entity_text.lower():
                return entity.get('label', 'UNKNOWN')
        
        # استخدام الأنماط للكشف
        for entity_type, patterns in self.entity_type_patterns.items():
            for pattern in patterns:
                if re.search(pattern, entity_text, re.IGNORECASE):
                    return entity_type
        
        return 'UNKNOWN'
    
    def _calculate_relation_confidence(self, relation_type: str, entity1_type: str, entity2_type: str) -> float:
        """حساب ثقة العلاقة"""
        confidence = 0.5  # أساسي
        
        # زيادة الثقة بناءً على نوع العلاقة والكيانات
        type_compatibility = {
            'works_for': (('PERSON', 'ORGANIZATION'), 0.3),
            'located_in': (('ORGANIZATION', 'LOCATION'), 0.3),
            'member_of': (('PERSON', 'ORGANIZATION'), 0.3),
            'visits': (('PERSON', 'LOCATION'), 0.3),
            'meets': (('PERSON', 'PERSON'), 0.3),
        }
        
        if relation_type in type_compatibility:
            expected_types, bonus = type_compatibility[relation_type]
            if (entity1_type, entity2_type) == expected_types:
                confidence += bonus
            elif (entity2_type, entity1_type) == expected_types and relation_type in ['located_in']:
                # بعض العلاقات ثنائية الاتجاه
                confidence += bonus * 0.5
        
        return min(confidence, 1.0)


# Singleton
_relation_extractor_instance = None


def get_relation_extractor() -> RelationExtractor:
    """الحصول على مثيل Relation Extractor (Singleton)"""
    global _relation_extractor_instance
    if _relation_extractor_instance is None:
        _relation_extractor_instance = RelationExtractor()
    return _relation_extractor_instance
