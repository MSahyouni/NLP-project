"""
Text Classifier
مصنف النصوص العربية باستخدام Transformers
"""

try:
    import torch
    from transformers import AutoTokenizer, AutoModelForSequenceClassification
    NLP_AVAILABLE = True
except ImportError:
    NLP_AVAILABLE = False
    torch = None
    AutoTokenizer = None
    AutoModelForSequenceClassification = None

from typing import List, Dict, Tuple
import logging
import os
from configs.settings import settings
from core.nlp.labels import CLASSIFICATION_CATEGORIES, CATEGORY_LABELS, CODE_TO_ARABIC

logger = logging.getLogger(__name__)


class ArabicTextClassifier:
    """مصنف النصوص العربية"""
    
    def __init__(self, model_name: str = None, model_path: str = None):
        """
        تهيئة المصنف
        
        Args:
            model_name: اسم النموذج من Hugging Face
            model_path: مسار النموذج المدرب محلياً (أولوية على model_name)
        """
        if not NLP_AVAILABLE:
            raise ImportError(
                "متطلبات NLP غير مثبتة. قم بتثبيتها: "
                "python -m pip install torch transformers sentencepiece"
            )
        
        # إذا تم تحديد model_path، استخدم النموذج المدرب محلياً
        if model_path and os.path.exists(model_path):
            self.model_path = model_path
            self.model_name = None
            logger.info(f"استخدام النموذج المدرب من: {model_path}")
        else:
            self.model_path = None
            self.model_name = model_name or settings.CLASSIFIER_MODEL_NAME
            logger.info(f"استخدام النموذج الأساسي: {self.model_name}")
        
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.tokenizer = None
        self.model = None
        self.category_labels = CATEGORY_LABELS
        self.num_labels = len(self.category_labels)
        
        logger.info(f"الجهاز: {self.device}")
        
    def load_model(self):
        """تحميل النموذج والـ Tokenizer"""
        try:
            if self.model_path:
                # تحميل النموذج المدرب محلياً
                logger.info(f"جارٍ تحميل النموذج المدرب من: {self.model_path}")
                self.tokenizer = AutoTokenizer.from_pretrained(self.model_path)
                self.model = AutoModelForSequenceClassification.from_pretrained(
                    self.model_path
                )
            else:
                # تحميل النموذج الأساسي من Hugging Face
                logger.info(f"جارٍ تحميل النموذج: {self.model_name}")
                self.tokenizer = AutoTokenizer.from_pretrained(self.model_name)
                self.model = AutoModelForSequenceClassification.from_pretrained(
                    self.model_name,
                    num_labels=self.num_labels
                )
            
            self.model.to(self.device)
            self.model.eval()
            
            logger.info("✅ تم تحميل النموذج بنجاح")
        except Exception as e:
            logger.error(f"❌ خطأ في تحميل النموذج: {e}")
            raise
    
    def preprocess_text(self, text: str) -> str:
        """
        تنظيف وتطبيع النص العربي
        
        Args:
            text: النص المدخل
            
        Returns:
            نص منظم
        """
        # إزالة المسافات الزائدة
        text = " ".join(text.split())
        
        # تقليل طول النص إذا كان طويلاً
        max_length = settings.MAX_TEXT_LENGTH
        if len(text) > max_length:
            text = text[:max_length]
        
        return text
    
    def classify(self, text: str, return_all: bool = False) -> Dict:
        """
        تصنيف نص واحد
        
        Args:
            text: النص المراد تصنيفه
            return_all: إرجاع جميع الاحتمالات
            
        Returns:
            dict يحتوي على:
                - primary_category: الفئة الرئيسية
                - confidence: مستوى الثقة
                - secondary_categories: فئات ثانوية (إذا return_all=True)
                - all_scores: جميع النتائج (إذا return_all=True)
        """
        if self.model is None or self.tokenizer is None:
            self.load_model()
        
        # تنظيف النص
        processed_text = self.preprocess_text(text)
        
        # Tokenization
        inputs = self.tokenizer(
            processed_text,
            return_tensors="pt",
            truncation=True,
            padding=True,
            max_length=settings.MAX_TEXT_LENGTH
        ).to(self.device)
        
        # التصنيف
        with torch.no_grad():
            outputs = self.model(**inputs)
            logits = outputs.logits
            probabilities = torch.softmax(logits, dim=-1)
        
        # استخراج النتائج
        scores = probabilities[0].cpu().numpy()
        
        # الفئة الرئيسية (أعلى درجة)
        primary_idx = scores.argmax()
        primary_category = self.category_labels[primary_idx]
        primary_confidence = float(scores[primary_idx])
        
        result = {
            "primary_category": primary_category,
            "primary_category_ar": CODE_TO_ARABIC.get(primary_category, primary_category),
            "confidence": primary_confidence
        }
        
        if return_all:
            # جميع الفئات مرتبة حسب الثقة
            sorted_indices = scores.argsort()[::-1]
            all_scores = [
                {
                    "category": self.category_labels[idx],
                    "category_ar": CODE_TO_ARABIC.get(self.category_labels[idx], self.category_labels[idx]),
                    "confidence": float(scores[idx])
                }
                for idx in sorted_indices
            ]
            
            # الفئات الثانوية (أعلى 3 بعد الرئيسية)
            secondary = all_scores[1:4] if len(all_scores) > 1 else []
            
            result.update({
                "secondary_categories": [s["category"] for s in secondary],
                "all_scores": all_scores
            })
        
        return result
    
    def classify_batch(self, texts: List[str], return_all: bool = False) -> List[Dict]:
        """
        تصنيف مجموعة نصوص
        
        Args:
            texts: قائمة النصوص
            return_all: إرجاع جميع الاحتمالات
            
        Returns:
            قائمة نتائج التصنيف
        """
        results = []
        for text in texts:
            try:
                result = self.classify(text, return_all=return_all)
                results.append(result)
            except Exception as e:
                logger.error(f"خطأ في تصنيف النص: {e}")
                results.append({
                    "primary_category": "UNKNOWN",
                    "confidence": 0.0,
                    "error": str(e)
                })
        
        return results


# Singleton instance
_classifier_instance = None


def get_classifier(model_path: str = None) -> ArabicTextClassifier:
    """
    الحصول على مثيل المصنف (Singleton)
    
    Args:
        model_path: مسار النموذج المدرب (اختياري)
    """
    global _classifier_instance
    # استخدام النموذج المدرب من الإعدادات أو من المعامل
    trained_path = model_path or settings.TRAINED_CLASSIFIER_PATH
    if trained_path and os.path.exists(trained_path):
        # إذا تم تحديد نموذج مدرب وكان موجوداً، أنشئ مثيل جديد
        _classifier_instance = ArabicTextClassifier(model_path=trained_path)
    elif _classifier_instance is None:
        _classifier_instance = ArabicTextClassifier()
    return _classifier_instance

