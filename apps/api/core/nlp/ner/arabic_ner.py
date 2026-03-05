"""
Arabic NER
استخراج الكيانات المسماة من النصوص العربية
"""

try:
    from transformers import pipeline, AutoTokenizer, AutoModelForTokenClassification
    import torch
    TRANSFORMERS_AVAILABLE = True
except ImportError:
    TRANSFORMERS_AVAILABLE = False
    pipeline = None
    AutoTokenizer = None
    AutoModelForTokenClassification = None
    torch = None

# دعم spaCy (موصى به للـ MVP)
# ملاحظة: النموذج العربي قد لا يكون متوفراً، سنستخدم lazy loading
try:
    import spacy
    SPACY_LIBRARY_AVAILABLE = True
except ImportError:
    SPACY_LIBRARY_AVAILABLE = False
    spacy = None

# لا نحمل النموذج عند الاستيراد (lazy loading)
SPACY_MODEL_AVAILABLE = False
_spacy_nlp = None

import logging
from typing import List, Dict, Optional
from configs.settings import settings

logger = logging.getLogger(__name__)


class ArabicNER:
    """مستخرج الكيانات المسماة العربية"""
    
    def __init__(self, model_name: str = None, use_spacy: bool = True):
        """
        تهيئة NER
        
        Args:
            model_name: اسم النموذج من Hugging Face
            use_spacy: استخدام spaCy إذا كان متاحاً (موصى به)
        """
        self.model_name = model_name or settings.NER_MODEL_NAME
        self.use_spacy = use_spacy and SPACY_LIBRARY_AVAILABLE
        self.nlp = None
        self.ner_pipeline = None
        
        # محاولة تحميل spaCy (lazy loading)
        if self.use_spacy and SPACY_LIBRARY_AVAILABLE:
            self._load_spacy_model()
        
        # إذا لم يعمل spaCy، استخدم Transformers
        if not self.nlp and TRANSFORMERS_AVAILABLE:
            self.use_spacy = False
            if torch:
                self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
            logger.info(f"استخدام Transformers لـ NER: {self.model_name}")
        elif not self.nlp:
            self.use_spacy = False
            logger.warning("لا توجد مكتبات NER متاحة، سيتم استخدام القواعد البسيطة")
        
        if torch:
            self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        else:
            self.device = None
    
    def _load_spacy_model(self):
        """محاولة تحميل نموذج spaCy العربي"""
        global _spacy_nlp, SPACY_MODEL_AVAILABLE
        
        if not SPACY_LIBRARY_AVAILABLE:
            return
        
        if _spacy_nlp is not None:
            self.nlp = _spacy_nlp
            SPACY_MODEL_AVAILABLE = True
            logger.info("✅ تم تحميل نموذج spaCy العربي")
            return
        
        # محاولة تحميل النماذج المتاحة
        models_to_try = [
            "ar_core_web_sm",      # النموذج القياسي
            "ar_core_web_md",       # النموذج المتوسط
            "ar_core_web_lg",       # النموذج الكبير
        ]
        
        for model_name in models_to_try:
            try:
                logger.info(f"محاولة تحميل {model_name}...")
                _spacy_nlp = spacy.load(model_name)
                self.nlp = _spacy_nlp
                SPACY_MODEL_AVAILABLE = True
                logger.info(f"✅ تم تحميل {model_name} بنجاح")
                return
            except (OSError, IOError) as e:
                logger.debug(f"❌ {model_name} غير متوفر: {e}")
                continue
        
        # إذا لم يعمل أي نموذج، استخدم spaCy بدون نموذج (للمعالجة الأساسية)
        try:
            logger.warning("⚠️  النماذج العربية غير متوفرة، استخدام spaCy بدون نموذج")
            _spacy_nlp = spacy.blank("ar")  # نموذج فارغ للعربية
            self.nlp = _spacy_nlp
            SPACY_MODEL_AVAILABLE = False  # لكن spaCy متاح
            logger.info("✅ تم تهيئة spaCy بدون نموذج (سيعتمد على القواعد البسيطة)")
        except Exception as e:
            logger.error(f"❌ فشل في تهيئة spaCy: {e}")
            self.nlp = None
            SPACY_MODEL_AVAILABLE = False
    
    def load_model(self):
        """تحميل النموذج"""
        try:
            logger.info("جارٍ تحميل نموذج NER...")
            
            # استخدام pipeline بسيط (يمكن استبداله بنموذج مخصص)
            # ملاحظة: قد لا يكون هناك نموذج NER عربي جاهز، سنستخدم نموذج عام
            self.ner_pipeline = pipeline(
                "ner",
                model=self.model_name,
                device=0 if torch.cuda.is_available() else -1,
                aggregation_strategy="simple"
            )
            
            logger.info("✅ تم تحميل نموذج NER بنجاح")
        except Exception as e:
            logger.error(f"❌ خطأ في تحميل النموذج: {e}")
            # استخدام نموذج بديل أو قاعدة بسيطة
            logger.warning("استخدام قواعد بسيطة لاستخراج الكيانات")
            self.ner_pipeline = None
    
    def extract_entities(self, text: str) -> List[Dict]:
        """
        استخراج الكيانات من النص
        
        Args:
            text: النص المراد استخراج الكيانات منه
            
        Returns:
            قائمة الكيانات المستخرجة
        """
        # استخدام spaCy (الأفضل) - فقط إذا كان النموذج محملاً
        if self.use_spacy and self.nlp and SPACY_MODEL_AVAILABLE:
            try:
                doc = self.nlp(text)
                entities = []
                for ent in doc.ents:
                    entities.append({
                        "text": ent.text,
                        "label": self._map_spacy_label(ent.label_),
                        "start_pos": ent.start_char,
                        "end_pos": ent.end_char,
                        "confidence": 0.8  # spaCy لا يعطي confidence مباشرة
                    })
                if entities:
                    logger.debug(f"استخراج {len(entities)} كيان باستخدام spaCy")
                return entities
            except Exception as e:
                logger.error(f"خطأ في spaCy NER: {e}")
                return self._extract_entities_simple(text)
        
        # استخدام Transformers
        if not self.use_spacy and TRANSFORMERS_AVAILABLE:
            if self.ner_pipeline is None:
                self.load_model()
            
            if self.ner_pipeline:
                try:
                    results = self.ner_pipeline(text)
                    entities = []
                    for result in results:
                        entities.append({
                            "text": result.get("word", ""),
                            "label": result.get("entity_group", result.get("label", "UNKNOWN")),
                            "start_pos": result.get("start", 0),
                            "end_pos": result.get("end", 0),
                            "confidence": result.get("score", 0.0)
                        })
                    return entities
                except Exception as e:
                    logger.error(f"خطأ في Transformers NER: {e}")
        
        # استخدام قواعد بسيطة كبديل
        return self._extract_entities_simple(text)
    
    def _map_spacy_label(self, label: str) -> str:
        """
        تحويل labels من spaCy إلى تنسيق موحد
        
        Args:
            label: label من spaCy
            
        Returns:
            label موحد
        """
        mapping = {
            "PERSON": "PERSON",
            "ORG": "ORGANIZATION",
            "GPE": "LOCATION",  # Geopolitical entity
            "LOC": "LOCATION",
            "DATE": "DATE",
            "EVENT": "EVENT"
        }
        return mapping.get(label, label)
    
    def _extract_entities_simple(self, text: str) -> List[Dict]:
        """
        استخراج بسيط باستخدام قواعد (بديل عند عدم توفر النموذج)
        
        Args:
            text: النص
            
        Returns:
            قائمة كيانات بسيطة
        """
        entities = []
        
        # قواعد بسيطة للأماكن (يمكن تحسينها)
        location_keywords = ["دمشق", "بغداد", "القاهرة", "بيروت", "عمان", "الرياض"]
        for keyword in location_keywords:
            if keyword in text:
                idx = text.find(keyword)
                entities.append({
                    "text": keyword,
                    "label": "LOCATION",
                    "start_pos": idx,
                    "end_pos": idx + len(keyword),
                    "confidence": 0.7
                })
        
        # قواعد بسيطة للمنظمات
        org_keywords = ["تنظيم", "جماعة", "حزب", "جيش", "قوات"]
        for keyword in org_keywords:
            if keyword in text:
                idx = text.find(keyword)
                # محاولة استخراج الاسم الكامل
                words = text[idx:idx+50].split()
                if len(words) > 1:
                    org_name = " ".join(words[:3])
                    entities.append({
                        "text": org_name,
                        "label": "ORGANIZATION",
                        "start_pos": idx,
                        "end_pos": idx + len(org_name),
                        "confidence": 0.6
                    })
        
        return entities


# Singleton instance
_ner_instance = None


def get_ner() -> ArabicNER:
    """الحصول على مثيل NER (Singleton)"""
    global _ner_instance
    if _ner_instance is None:
        _ner_instance = ArabicNER()
    return _ner_instance

