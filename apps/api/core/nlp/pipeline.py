# """
# NLP Pipeline
# خط معالجة اللغة الطبيعية الكامل
# """

# import logging
# from typing import Dict, List, Optional
# from datetime import datetime
# from core.storage.models import Document, Entity, Classification
# from core.nlp.labels import CLASSIFICATION_CATEGORIES
# from core.storage.session import SessionLocal
# from core.storage.database import Category, Classification as DBClassification


# logger = logging.getLogger(__name__)


# class NLPPipeline:
#     """خط معالجة NLP كامل"""
    
#     def __init__(self):
#         """تهيئة Pipeline"""
#         # Lazy import لتجنب تحميل torch عند الاستيراد
#         from core.nlp.classifiers.text_classifier import get_classifier
#         self.classifier = get_classifier()
#         logger.info("تم تهيئة NLP Pipeline")
    
#     def process_document(self, document: Document) -> Dict:
#         """
#         معالجة مستند كامل
        
#         Args:
#             document: المستند المراد معالجه
            
#         Returns:
#             dict يحتوي على:
#                 - classification: نتائج التصنيف
#                 - entities: الكيانات المستخرجة (لاحقاً)
#                 - summary: ملخص (لاحقاً)
#         """
#         try:
#             # دمج العنوان والمحتوى للتصنيف
#             full_text = f"{document.title}\n{document.content}"
            
#             # التصنيف
#             classification_result = self.classifier.classify(full_text, return_all=True)
            
#             # إنشاء نموذج Classification
#             classification = Classification(
#                 document_id=document.id or "",
#                 primary_category=classification_result["primary_category"],
#                 secondary_categories=classification_result.get("secondary_categories", []),
#                 confidence=classification_result["confidence"],
#                 metadata={
#                     "all_scores": classification_result.get("all_scores", []),
#                     "processed_at": datetime.utcnow().isoformat()
#                 }
#             )
            
#             # استخراج الكيانات (NER)
#             entities = []
#             try:
#                 from core.nlp.ner.arabic_ner import get_ner
#                 ner = get_ner()
#                 ner_entities = ner.extract_entities(full_text)
                
#                 # تحويل إلى نماذج Entity
#                 for ner_entity in ner_entities:
#                     entity = Entity(
#                         text=ner_entity["text"],
#                         label=ner_entity["label"],
#                         confidence=ner_entity.get("confidence", 0.0),
#                         document_id=document.id or "",
#                         start_pos=ner_entity.get("start_pos", 0),
#                         end_pos=ner_entity.get("end_pos", 0),
#                         metadata={}
#                     )
#                     entities.append(entity)
#             except ImportError:
#                 logger.warning("NER غير متاح - تخطي استخراج الكيانات")
#             except Exception as e:
#                 logger.error(f"خطأ في استخراج الكيانات: {e}")
            
#             # استخراج العلاقات (لاحقاً)
            
#             result = {
#                 "document_id": document.id,
#                 "classification": classification,
#                 "entities": entities,
#                 "status": "success"
#             }
            
#             logger.info(f"✅ تمت معالجة المستند: {document.id}")
#             return result
            
#         except Exception as e:
#             logger.error(f"❌ خطأ في معالجة المستند: {e}")
#             return {
#                 "document_id": document.id,
#                 "status": "error",
#                 "error": str(e)
#             }
    
#     def process_batch(self, documents: List[Document]) -> List[Dict]:
#         """
#         معالجة مجموعة مستندات
        
#         Args:
#             documents: قائمة المستندات
            
#         Returns:
#             قائمة نتائج المعالجة
#         """
#         results = []
#         for doc in documents:
#             result = self.process_document(doc)
#             results.append(result)
        
#         return results


# # Singleton instance
# _pipeline_instance = None


# def get_pipeline() -> NLPPipeline:
#     """الحصول على مثيل Pipeline (Singleton)"""
#     global _pipeline_instance
#     if _pipeline_instance is None:
#         _pipeline_instance = NLPPipeline()
#     return _pipeline_instance
"""
NLP Pipeline
خط معالجة اللغة الطبيعية الكامل
"""

import logging
from typing import Dict, List
from datetime import datetime

from core.storage.models import Document, Entity
from core.storage.session import SessionLocal
from core.storage.database import (
    Category,
    Classification as DBClassification,
    Document as DBDocument
)

logger = logging.getLogger(__name__)


class NLPPipeline:
    """خط معالجة NLP كامل"""

    def __init__(self):
        """تهيئة Pipeline"""
        from core.nlp.classifiers.text_classifier import get_classifier
        self.classifier = get_classifier()
        logger.info("تم تهيئة NLP Pipeline")

    def process_document(self, document: Document) -> Dict:
        """
        معالجة مستند كامل
        """
        db = SessionLocal()
        try:
            # =====================================================
            # 0️⃣ حفظ المستند إذا لم يكن محفوظًا
            # =====================================================
            if not document.id:
                db_document = DBDocument(
                    title=document.title,
                    content=document.content,
                    source=document.source,
                    source_url=document.source_url,
                    published_at=document.published_at,
                    collected_at=document.collected_at,
                    language=document.language,
                    meta_data=document.metadata
                )
                db.add(db_document)
                db.commit()
                db.refresh(db_document)

                document.id = db_document.id
                logger.info(f"📄 تم حفظ المستند: {document.id}")

            # =====================================================
            # 1️⃣ التصنيف
            # =====================================================
            full_text = f"{document.title}\n{document.content}"
            classification_result = self.classifier.classify(
                full_text, return_all=True
            )

            # =====================================================
            # 2️⃣ حفظ التصنيف
            # =====================================================
            category = db.query(Category).filter(
                Category.code == classification_result["primary_category"]
            ).first()

            if not category:
                category = Category(
                    code=classification_result["primary_category"],
                    name=classification_result["primary_category"],
                    description="Auto-created by NLP"
                )
                db.add(category)
                db.commit()
                db.refresh(category)

            db_classification = DBClassification(
                document_id=document.id,
                primary_category_id=category.id,
                confidence=classification_result["confidence"],
                meta_data={
                    "all_scores": classification_result.get("all_scores", []),
                    "processed_at": datetime.utcnow().isoformat()
                }
            )

            db.add(db_classification)
            db.commit()
            db.refresh(db_classification)

            # =====================================================
            # 3️⃣ استخراج الكيانات المحسّن (مع دعم اللهجات)
            # =====================================================
            entities = []
            try:
                from core.nlp.advanced.enhanced_arabic_ner import get_enhanced_ner
                enhanced_ner = get_enhanced_ner()
                ner_entities = enhanced_ner.extract_entities(full_text)

                for ner_entity in ner_entities:
                    entity = Entity(
                        text=ner_entity["text"],
                        label=ner_entity["label"],
                        confidence=ner_entity.get("confidence", 0.0),
                        document_id=document.id,
                        start_pos=ner_entity.get("start_pos", 0),
                        end_pos=ner_entity.get("end_pos", 0),
                        metadata=ner_entity.get("metadata", {})
                    )
                    entities.append(entity)

            except ImportError:
                # Fallback إلى NER العادي
                try:
                    from core.nlp.ner.arabic_ner import get_ner
                    ner = get_ner()
                    ner_entities = ner.extract_entities(full_text)

                    for ner_entity in ner_entities:
                        entity = Entity(
                            text=ner_entity["text"],
                            label=ner_entity["label"],
                            confidence=ner_entity.get("confidence", 0.0),
                            document_id=document.id,
                            start_pos=ner_entity.get("start_pos", 0),
                            end_pos=ner_entity.get("end_pos", 0),
                            metadata={}
                        )
                        entities.append(entity)
                except Exception as e:
                    logger.warning(f"NER غير متاح - تخطي استخراج الكيانات: {e}")
            except Exception as e:
                logger.error(f"خطأ في استخراج الكيانات: {e}")
            
            # =====================================================
            # 4️⃣ استخراج الأحداث (Event Extraction)
            # =====================================================
            events = []
            try:
                from core.nlp.advanced.event_extractor import get_event_extractor
                event_extractor = get_event_extractor()
                extracted_events = event_extractor.extract_events(
                    full_text,
                    reference_date=document.published_at
                )
                
                # حفظ الأحداث في metadata
                events_data = []
                for evt in extracted_events:
                    events_data.append({
                        'what': evt.what,
                        'who': evt.who,
                        'where': evt.where,
                        'when': evt.when.isoformat() if evt.when else None,
                        'confidence': evt.confidence,
                    })
                
                if events_data:
                    logger.debug(f"تم استخراج {len(events_data)} حدث")
                    
            except Exception as e:
                logger.error(f"خطأ في استخراج الأحداث: {e}")
                events_data = []
            
            # =====================================================
            # 5️⃣ استخراج العلاقات (Relation Extraction)
            # =====================================================
            relations = []
            try:
                from core.nlp.advanced.relation_extractor import get_relation_extractor
                relation_extractor = get_relation_extractor()
                extracted_relations = relation_extractor.extract_relations(
                    full_text,
                    entities=ner_entities if 'ner_entities' in locals() else []
                )
                
                # حفظ العلاقات في metadata
                relations_data = []
                for rel in extracted_relations:
                    relations_data.append({
                        'entity1': rel.entity1,
                        'entity1_type': rel.entity1_type,
                        'entity2': rel.entity2,
                        'entity2_type': rel.entity2_type,
                        'relation_type': rel.relation_type,
                        'confidence': rel.confidence,
                    })
                
                if relations_data:
                    logger.debug(f"تم استخراج {len(relations_data)} علاقة")
                    
            except Exception as e:
                logger.error(f"خطأ في استخراج العلاقات: {e}")
                relations_data = []

            # =====================================================
            # 4️⃣ استخراج الأحداث (Event Extraction)
            # =====================================================
            events_data = []
            try:
                from core.nlp.advanced.event_extractor import get_event_extractor
                event_extractor = get_event_extractor()
                extracted_events = event_extractor.extract_events(
                    full_text,
                    reference_date=document.published_at
                )
                
                # حفظ الأحداث في metadata
                for evt in extracted_events:
                    events_data.append({
                        'what': evt.what,
                        'who': evt.who,
                        'where': evt.where,
                        'when': evt.when.isoformat() if evt.when else None,
                        'confidence': evt.confidence,
                    })
                
                if events_data:
                    logger.debug(f"تم استخراج {len(events_data)} حدث")
                    
            except Exception as e:
                logger.error(f"خطأ في استخراج الأحداث: {e}")
                events_data = []
            
            # =====================================================
            # 5️⃣ استخراج العلاقات (Relation Extraction)
            # =====================================================
            relations_data = []
            try:
                from core.nlp.advanced.relation_extractor import get_relation_extractor
                relation_extractor = get_relation_extractor()
                
                # تحويل entities إلى format مناسب
                ner_entities_for_relations = [
                    {'text': e.text, 'label': e.label}
                    for e in entities
                ]
                
                extracted_relations = relation_extractor.extract_relations(
                    full_text,
                    entities=ner_entities_for_relations
                )
                
                # حفظ العلاقات في metadata
                for rel in extracted_relations:
                    relations_data.append({
                        'entity1': rel.entity1,
                        'entity1_type': rel.entity1_type,
                        'entity2': rel.entity2,
                        'entity2_type': rel.entity2_type,
                        'relation_type': rel.relation_type,
                        'confidence': rel.confidence,
                    })
                
                if relations_data:
                    logger.debug(f"تم استخراج {len(relations_data)} علاقة")
                    
            except Exception as e:
                logger.error(f"خطأ في استخراج العلاقات: {e}")
                relations_data = []
            
            logger.info(f"✅ تمت معالجة المستند بالكامل: {document.id}")

            return {
                "document_id": document.id,
                "classification": classification_result,
                "entities": entities,
                "events": events_data,
                "relations": relations_data,
                "status": "success"
            }

        except Exception as e:
            logger.error(f"❌ خطأ في معالجة المستند: {e}")
            db.rollback()
            return {
                "document_id": document.id if document else None,
                "status": "error",
                "error": str(e)
            }

        finally:
            db.close()

    def process_batch(self, documents: List[Document]) -> List[Dict]:
        """معالجة مجموعة مستندات"""
        return [self.process_document(doc) for doc in documents]


# Singleton
_pipeline_instance = None


def get_pipeline() -> NLPPipeline:
    global _pipeline_instance
    if _pipeline_instance is None:
        _pipeline_instance = NLPPipeline()
    return _pipeline_instance
