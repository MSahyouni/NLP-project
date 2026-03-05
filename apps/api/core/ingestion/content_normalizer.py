"""
Content Normalizer
تطبيع المحتوى قبل Hash
"""

import re
import unicodedata
from typing import Optional


class ContentNormalizer:
    """تطبيع المحتوى للكشف عن التكرار"""
    
    def __init__(self):
        """تهيئة Content Normalizer"""
        # قائمة الكلمات الوظيفية (stop words) العربية الشائعة (موسّعة)
        self.arabic_stop_words = {
            # حروف الجر والربط
            'في', 'من', 'على', 'إلى', 'عن', 'أن', 'إن', 'هذا', 'هذه',
            'ذلك', 'التي', 'الذي', 'كان', 'كانت', 'و', 'أو', 'لكن',
            'إذا', 'إذ', 'حيث', 'كيف', 'متى', 'أين', 'لماذا', 'ما',
            'ال', 'أ', 'ب', 'ت', 'ث', 'ج', 'ح', 'خ', 'د', 'ذ', 'ر',
            'ز', 'س', 'ش', 'ص', 'ض', 'ط', 'ظ', 'ع', 'غ', 'ف', 'ق',
            'ك', 'ل', 'م', 'ن', 'ه', 'و', 'ي',
            # كلمات وظيفية إضافية
            'هو', 'هي', 'هم', 'هن', 'أنت', 'أنتم', 'أنتن', 'أنا', 'نحن',
            'لي', 'له', 'لها', 'لهم', 'لهن', 'لي', 'لك', 'لكم', 'لكن',
            'بها', 'به', 'بهم', 'بهن', 'بي', 'بك', 'بكم', 'بكن',
            'عنه', 'عنها', 'عنهم', 'عنهن', 'عني', 'عنك', 'عنكم', 'عنكن',
            'فيه', 'فيها', 'فيهم', 'فيهن', 'في', 'فيك', 'فيكم', 'فيكن',
            'منه', 'منها', 'منهم', 'منهن', 'مني', 'منك', 'منكم', 'منكن',
            'إليه', 'إليها', 'إليهم', 'إليهن', 'إلي', 'إليك', 'إليكم', 'إليكن',
            # كلمات ربط إضافية
            'ثم', 'بعد', 'قبل', 'حين', 'عند', 'مع', 'ضد', 'خلال', 'بين',
            'أيضا', 'كذلك', 'أيضا', 'بالإضافة', 'علاوة', 'فضلا',
            # أرقام شائعة (ككلمات)
            'واحد', 'اثنان', 'ثلاثة', 'أربعة', 'خمسة', 'ستة', 'سبعة', 'ثمانية', 'تسعة', 'عشرة',
            'أول', 'ثاني', 'ثالث', 'رابع', 'خامس', 'سادس', 'سابع', 'ثامن', 'تاسع', 'عاشر',
        }
        
        # كلمات وظيفية إنجليزية (للمحتوى المختلط)
        self.english_stop_words = {
            'the', 'a', 'an', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for', 'of', 'with', 'by',
            'from', 'up', 'about', 'into', 'through', 'during', 'including', 'until', 'against',
            'among', 'throughout', 'despite', 'towards', 'upon', 'concerning', 'to', 'of', 'in',
            'for', 'on', 'with', 'at', 'by', 'from', 'up', 'about', 'into', 'through', 'during',
            'this', 'that', 'these', 'those', 'is', 'are', 'was', 'were', 'be', 'been', 'being',
            'have', 'has', 'had', 'having', 'do', 'does', 'did', 'doing', 'will', 'would', 'should',
            'could', 'may', 'might', 'must', 'can', 'cannot', 'shall', 'ought'
        }
    
    def normalize_unicode(self, text: str) -> str:
        """
        تطبيع Unicode (إزالة الاختلافات في الترميز)
        
        Args:
            text: النص الأصلي
            
        Returns:
            نص مطبيع
        """
        if not text:
            return ""
        
        # تطبيع Unicode (NFKD ثم إزالة علامات التشكيل)
        normalized = unicodedata.normalize('NFKD', text)
        
        # إزالة علامات التشكيل (diacritics)
        text_without_diacritics = ''.join(
            char for char in normalized
            if unicodedata.category(char) != 'Mn'
        )
        
        return text_without_diacritics
    
    def normalize_whitespace(self, text: str) -> str:
        """
        تطبيع المسافات البيضاء
        
        Args:
            text: النص الأصلي
            
        Returns:
            نص مطبيع
        """
        if not text:
            return ""
        
        # استبدال جميع أنواع المسافات البيضاء بمسافة واحدة
        text = re.sub(r'\s+', ' ', text)
        
        # إزالة المسافات من البداية والنهاية
        text = text.strip()
        
        return text
    
    def normalize_punctuation(self, text: str) -> str:
        """
        تطبيع علامات الترقيم
        
        Args:
            text: النص الأصلي
            
        Returns:
            نص مطبيع
        """
        if not text:
            return ""
        
        # استبدال علامات الترقيم المتعددة بمسافة واحدة
        text = re.sub(r'[^\w\s\u0600-\u06FF]+', ' ', text)
        
        return text
    
    def normalize_case(self, text: str) -> str:
        """
        تطبيع حالة الأحرف (lowercase)
        
        Args:
            text: النص الأصلي
            
        Returns:
            نص مطبيع
        """
        if not text:
            return ""
        
        return text.lower()
    
    def remove_stop_words(self, text: str, language: str = 'ar') -> str:
        """
        إزالة الكلمات الوظيفية (اختياري - للكشف عن التكرار الدلالي)

        Args:
            text: النص الأصلي
            language: لغة النص ('ar', 'en', 'mixed')

        Returns:
            نص بدون كلمات وظيفية
        """
        if not text:
            return ""

        words = text.split()

        if language == 'en':
            stop_words = self.english_stop_words
        elif language == 'mixed':
            stop_words = self.arabic_stop_words.union(self.english_stop_words)
        else:
            stop_words = self.arabic_stop_words

        filtered_words = [word for word in words if word not in stop_words]

        return ' '.join(filtered_words)
    
    def normalize(self, text: str, remove_stop_words: bool = False, language: str = 'ar') -> str:
        """
        تطبيع كامل للنص (محسّن)
        
        Args:
            text: النص الأصلي
            remove_stop_words: إزالة الكلمات الوظيفية (اختياري)
            language: اللغة ('ar', 'en', 'mixed')
            
        Returns:
            نص مطبيع بالكامل
        """
        if not text:
            return ""
        
        # 1. تطبيع Unicode
        normalized = self.normalize_unicode(text)
        
        # 2. تطبيع علامات الترقيم
        normalized = self.normalize_punctuation(normalized)
        
        # 3. تطبيع المسافات البيضاء
        normalized = self.normalize_whitespace(normalized)
        
        # 4. تطبيع حالة الأحرف
        normalized = self.normalize_case(normalized)
        
        # 5. إزالة الكلمات الوظيفية (اختياري - محسّن)
        if remove_stop_words:
            normalized = self.remove_stop_words(normalized, language=language)
        
        return normalized
    
    def normalize_for_hash(self, title: str, content: str) -> str:
        """
        تطبيع العنوان والمحتوى للـ Hash
        
        Args:
            title: العنوان
            content: المحتوى
            
        Returns:
            نص مطبيع للـ Hash
        """
        # دمج العنوان والمحتوى
        full_text = f"{title}\n{content}"
        
        # تطبيع كامل
        normalized = self.normalize(full_text, remove_stop_words=False)
        
        return normalized
    
    def normalize_for_similarity(self, text: str, language: str = 'ar') -> str:
        """
        تطبيع النص للكشف عن التشابه (مع إزالة الكلمات الوظيفية) - محسّن
        
        Args:
            text: النص الأصلي
            language: اللغة ('ar', 'en', 'mixed')
            
        Returns:
            نص مطبيع للكشف عن التشابه
        """
        return self.normalize(text, remove_stop_words=True, language=language)
