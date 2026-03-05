"""
Data Quality Gate
بوابة جودة البيانات - منع الوثائق السيئة من دخول Pipeline
"""

import logging
import re
from typing import Dict, List, Optional
from dataclasses import dataclass
from enum import Enum

logger = logging.getLogger(__name__)

# محاولة استيراد langdetect للكشف التلقائي عن اللغة
try:
    from langdetect import detect, DetectorFactory
    DetectorFactory.seed = 0  # للحصول على نتائج متسقة
    LANGDETECT_AVAILABLE = True
except ImportError:
    LANGDETECT_AVAILABLE = False
    logger.info("langdetect غير متوفر - سيتم استخدام كشف اللغة اليدوي")


class QualityFlag(Enum):
    """أعلام جودة البيانات"""
    VALID = "valid"
    TOO_SHORT = "too_short"
    ARCHIVE_PAGE = "archive_page"
    UNSUPPORTED_LANGUAGE = "unsupported_language"
    SPAM = "spam"
    ADS = "ads"
    LOW_CONTENT_QUALITY = "low_content_quality"
    EXCLUDED_CATEGORY = "excluded_category"  # فني/رياضي
    HIGH_PRIORITY = "high_priority"  # محتوى مهم (keywords إيجابية)
    BREAKING_NEWS = "breaking_news"  # أخبار عاجلة


@dataclass
class QualityResult:
    """نتيجة فحص الجودة"""
    is_valid: bool
    flags: List[QualityFlag]
    quality_score: float  # 0.0 - 1.0
    reasons: List[str]


def _classify_quality_ai(title: str, content: str) -> str:
    """AI classification for borderline docs. Returns: valid | spam | ads | low_quality | breaking_news."""
    try:
        from pydantic import BaseModel, Field
        from core.ai import get_ai_cfg
        from core.ai.client import AIClient, AIError
        from configs.settings import settings

        class QualityLabel(BaseModel):
            label: str = Field(..., description="valid|spam|ads|low_quality|breaking_news")

        snippet = (title or "") + "\n" + (content or "")[:1200]
        cfg = get_ai_cfg(settings)
        client = AIClient(cfg)
        system = (
            "صنّف جودة النص الصحفي. أعد JSON فقط: {\"label\": \"valid\" أو \"spam\" أو \"ads\" أو \"low_quality\" أو \"breaking_news\"}.\n"
            "valid=خبر عادي مقبول، spam=محتوى مزعج، ads=إعلان، low_quality=محتوى ضعيف، breaking_news=خبر عاجل مهم."
        )
        user = f"النص:\n{snippet}\n\nأعد label واحد فقط."
        out = client.generate_json(system=system, user=user, out_model=QualityLabel)
        label = (getattr(out, "label", None) or "valid").strip().lower()
        for allowed in ("valid", "spam", "ads", "low_quality", "breaking_news"):
            if allowed in label or label == allowed:
                return allowed
        return "valid"
    except Exception as e:
        logger.debug("_classify_quality_ai failed: %s", e)
        return "valid"


class DataQualityGate:
    """بوابة جودة البيانات"""
    
    def __init__(
        self,
        min_content_length: int = 100,
        min_title_length: int = 10,
        supported_languages: List[str] = None
    ):
        """
        تهيئة بوابة الجودة
        
        Args:
            min_content_length: الحد الأدنى لطول المحتوى
            min_title_length: الحد الأدنى لطول العنوان
            supported_languages: قائمة اللغات المدعومة
        """
        self.min_content_length = min_content_length
        self.min_title_length = min_title_length
        self.supported_languages = supported_languages or ['ar', 'en', 'tr']
        
        # أنماط للكشف عن صفحات الأرشيف/التصنيفات
        self.archive_patterns = [
            r'أرشيف',
            r'archive',
            r'تصنيف',
            r'category',
            r'قائمة',
            r'list',
            r'فهرس',
            r'index'
        ]
        
        # أنماط للكشف عن Spam/Ads
        self.spam_patterns = [
            r'اضغط هنا',
            r'click here',
            r'اشترك الآن',
            r'subscribe now',
            r'خصم.*%',
            r'discount.*%',
            r'عرض خاص',
            r'special offer'
        ]
        
        # كلمات توقف للكشف عن محتوى ضعيف
        self.low_quality_indicators = [
            r'^[^\u0600-\u06FF\w\s]+$',  # فقط علامات ترقيم
            r'^\d+$',  # فقط أرقام
            r'^.{1,5}$'  # نص قصير جداً
        ]
        
        # كلمات مفتاحية لاستبعاد الأخبار الفنية والرياضية
        # ملاحظة: يتم البحث في العنوان أولاً (أكثر أهمية)
        self.excluded_keywords = [
            # فنية
            r'\bتكنولوجيا\b', r'\bتقنية\b', r'\btechnology\b', r'\btech\b',
            r'\bهاتف\b', r'\bموبايل\b', r'\bsmartphone\b', r'\bmobile\b',
            r'\bكمبيوتر\b', r'\bحاسوب\b', r'\bcomputer\b', r'\blaptop\b',
            r'\bبرمجة\b', r'\bprogramming\b', r'\bsoftware\b', r'\bبرنامج\b',
            r'\bألعاب\b', r'\bgames\b', r'\bgaming\b', r'\bلعبة\b',
            r'\bإنترنت\b', r'\binternet\b', r'\bweb\b', r'\bموقع\b',
            r'\bتطبيق\b', r'\bapp\b', r'\bapplication\b',
            r'\bذكاء اصطناعي\b', r'\bai\b', r'\bartificial intelligence\b',
            r'\bبلوك تشين\b', r'\bblockchain\b', r'\bبيتكوين\b', r'\bbitcoin\b',
            # رياضية
            r'\bرياضة\b', r'\bsport\b', r'\bsports\b', r'\bرياضي\b',
            r'\bكرة قدم\b', r'\bfootball\b', r'\bsoccer\b', r'\bكأس\b',
            r'\bمباراة\b', r'\bmatch\b', r'\bgame\b', r'\bفريق\b',
            r'\bدوري\b', r'\bleague\b', r'\bchampionship\b', r'\bبطولة\b',
            r'\bلاعب\b', r'\bplayer\b', r'\bcoach\b', r'\bمدرب\b',
            r'\bملعب\b', r'\bstadium\b', r'\bfield\b',
            r'\bأولمبياد\b', r'\bolympics\b', r'\bolympic\b',
            r'\bكأس العالم\b', r'\bworld cup\b',
            r'\bكرة سلة\b', r'\bbasketball\b', r'\bكرة طائرة\b', r'\bvolleyball\b',
        ]
        
        # كلمات مفتاحية للمحتوى المهم (keywords إيجابية) - تحسين الجودة
        self.priority_keywords = [
            # سياسية/أمنية
            r'\bأمن\b', r'\bsecurity\b', r'\bمخابرات\b', r'\bintelligence\b',
            r'\bسياسة\b', r'\bpolitics\b', r'\bسياسي\b', r'\bpolitical\b',
            r'\bجيش\b', r'\bmilitary\b', r'\bعسكري\b', r'\barmy\b',
            r'\bمفاوضات\b', r'\bnegotiations\b', r'\bاتفاق\b', r'\bagreement\b',
            r'\bصراع\b', r'\bconflict\b', r'\bحرب\b', r'\bwar\b',
            r'\bإرهاب\b', r'\bterrorism\b', r'\bإرهابي\b', r'\bterrorist\b',
            r'\bاستخبارات\b', r'\bintelligence\b', r'\bمخابرات\b',
            # اقتصادية مهمة
            r'\bاقتصاد\b', r'\beconomy\b', r'\bاقتصادي\b', r'\beconomic\b',
            r'\bنفط\b', r'\boil\b', r'\bبترول\b', r'\bpetroleum\b',
            r'\bغاز\b', r'\bgas\b', r'\bطاقة\b', r'\benergy\b',
            r'\bأزمة\b', r'\bcrisis\b', r'\bأزمات\b', r'\bcrises\b',
            # أحداث مهمة
            r'\bحدث\b', r'\bevent\b', r'\bأحداث\b', r'\bevents\b',
            r'\bحادث\b', r'\baccident\b', r'\bحادثة\b', r'\bincident\b',
            r'\bانفجار\b', r'\bexplosion\b', r'\bتفجير\b', r'\bblast\b',
            r'\bهجوم\b', r'\battack\b', r'\bاعتداء\b', r'\bassault\b',
            r'\bاغتيال\b', r'\bassassination\b', r'\bقتل\b', r'\bmurder\b',
        ]
        
        # كلمات مفتاحية للأخبار العاجلة
        self.breaking_news_keywords = [
            r'\bعاجل\b', r'\bbreaking\b', r'\bفوري\b', r'\burgent\b',
            r'\bطارئ\b', r'\bemergency\b', r'\bأخبار عاجلة\b', r'\bbreaking news\b',
            r'\bحدث الآن\b', r'\bhappening now\b', r'\bمباشر\b', r'\blive\b',
        ]
        
        # أنماط للكشف عن اللغة (عربي/إنجليزي/تركي)
        self.arabic_pattern = re.compile(r'[\u0600-\u06FF]', re.UNICODE)
        self.english_pattern = re.compile(r'[a-zA-Z]', re.UNICODE)
        self.turkish_pattern = re.compile(r'[çğıöşüÇĞIİÖŞÜ]', re.UNICODE)
    
    def check_quality(
        self,
        title: str,
        content: str,
        language: str = 'ar',
        source_url: str = None,
        metadata: Dict = None
    ) -> QualityResult:
        """
        فحص جودة المستند
        
        Args:
            title: العنوان
            content: المحتوى
            language: اللغة
            source_url: رابط المصدر (اختياري)
            
        Returns:
            QualityResult
        """
        flags = []
        reasons = []
        quality_score = 1.0
        
        # 1. فحص طول العنوان
        if len(title.strip()) < self.min_title_length:
            flags.append(QualityFlag.TOO_SHORT)
            reasons.append(f"العنوان قصير جداً ({len(title)} < {self.min_title_length})")
            quality_score -= 0.2
        
        # 2. فحص طول المحتوى
        if len(content.strip()) < self.min_content_length:
            flags.append(QualityFlag.TOO_SHORT)
            reasons.append(f"المحتوى قصير جداً ({len(content)} < {self.min_content_length})")
            quality_score -= 0.3
        
        # 3. فحص اللغة (محسّن)
        detected_language = self._detect_language(title, content, language)
        if detected_language not in self.supported_languages:
            flags.append(QualityFlag.UNSUPPORTED_LANGUAGE)
            reasons.append(f"لغة غير مدعومة: {detected_language} (المفترضة: {language})")
            quality_score -= 0.2
        elif detected_language != language:
            # تحذير: اللغة المكتشفة مختلفة عن المعلنة
            reasons.append(f"تحذير: اللغة المكتشفة ({detected_language}) مختلفة عن المعلنة ({language})")
            quality_score -= 0.05
        
        # 4. فحص صفحات الأرشيف/التصنيفات
        combined_text = f"{title} {content}".lower()
        for pattern in self.archive_patterns:
            if re.search(pattern, combined_text, re.IGNORECASE):
                flags.append(QualityFlag.ARCHIVE_PAGE)
                reasons.append(f"صفحة أرشيف/تصنيف: {pattern}")
                quality_score -= 0.3
                break
        
        # 5. فحص Spam/Ads
        spam_count = 0
        for pattern in self.spam_patterns:
            if re.search(pattern, combined_text, re.IGNORECASE):
                spam_count += 1
        
        if spam_count >= 2:  # 2+ أنماط spam
            flags.append(QualityFlag.SPAM)
            reasons.append(f"محتوى spam ({spam_count} أنماط)")
            quality_score -= 0.4
        
        if spam_count == 1:
            flags.append(QualityFlag.ADS)
            reasons.append("محتوى إعلاني")
            quality_score -= 0.2
        
        # 6. فحص جودة المحتوى
        content_ratio = len(re.sub(r'[^\u0600-\u06FF\w\s]', '', content)) / max(len(content), 1)
        if content_ratio < 0.3:  # أكثر من 70% علامات ترقيم/رموز
            flags.append(QualityFlag.LOW_CONTENT_QUALITY)
            reasons.append("محتوى منخفض الجودة (كثير من الرموز)")
            quality_score -= 0.2
        
        # 7. فحص تكرار الكلمات (مؤشر spam)
        words = content.split()
        if len(words) > 0:
            unique_words = set(words)
            repetition_ratio = 1 - (len(unique_words) / len(words))
            if repetition_ratio > 0.5:  # أكثر من 50% تكرار
                flags.append(QualityFlag.LOW_CONTENT_QUALITY)
                reasons.append(f"تكرار عالي في الكلمات ({repetition_ratio:.1%})")
                quality_score -= 0.15
        
        # 8. فحص استبعاد الأخبار الفنية والرياضية
        excluded_found = False
        matched_keyword = None
        
        # فحص في العنوان أولاً (أكثر أهمية)
        title_lower = title.lower()
        for pattern in self.excluded_keywords:
            if re.search(pattern, title_lower, re.IGNORECASE):
                excluded_found = True
                matched_keyword = pattern
                break
        
        # إذا لم نجد في العنوان، نفحص المحتوى
        if not excluded_found:
            for pattern in self.excluded_keywords:
                if re.search(pattern, combined_text, re.IGNORECASE):
                    excluded_found = True
                    matched_keyword = pattern
                    break
        
        # فحص في metadata/tags أيضاً
        if not excluded_found and metadata:
            tags = metadata.get('tags', [])
            if tags:
                tags_text = ' '.join(str(tag) for tag in tags).lower()
                for pattern in self.excluded_keywords:
                    if re.search(pattern, tags_text, re.IGNORECASE):
                        excluded_found = True
                        matched_keyword = pattern
                        break
        
        if excluded_found:
            quality_score = 0.0  # رفض مباشر
            flags.append(QualityFlag.EXCLUDED_CATEGORY)
            reasons.append(f"محتوى مستبعد (فني/رياضي): {matched_keyword}")
        
        # 9. فحص المحتوى المهم (keywords إيجابية) - تحسين الجودة
        priority_count = 0
        for pattern in self.priority_keywords:
            if re.search(pattern, combined_text, re.IGNORECASE):
                priority_count += 1
        
        if priority_count >= 2:  # 2+ keywords مهمة
            flags.append(QualityFlag.HIGH_PRIORITY)
            reasons.append(f"محتوى مهم ({priority_count} keywords)")
            quality_score += 0.1  # زيادة الجودة
        elif priority_count == 1:
            quality_score += 0.05  # زيادة طفيفة
        
        # 10. فحص الأخبار العاجلة
        breaking_count = 0
        for pattern in self.breaking_news_keywords:
            if re.search(pattern, combined_text, re.IGNORECASE):
                breaking_count += 1
        
        if breaking_count >= 1:
            flags.append(QualityFlag.BREAKING_NEWS)
            reasons.append("أخبار عاجلة")
            quality_score += 0.15  # زيادة كبيرة للجودة
        
        # 11. فحص نسبة المحتوى العربي (للمحتوى العربي)
        if detected_language == 'ar':
            arabic_chars = len(self.arabic_pattern.findall(content))
            total_chars = len(re.sub(r'\s', '', content))
            if total_chars > 0:
                arabic_ratio = arabic_chars / total_chars
                if arabic_ratio < 0.3:  # أقل من 30% عربي
                    flags.append(QualityFlag.LOW_CONTENT_QUALITY)
                    reasons.append(f"نسبة عربية منخفضة ({arabic_ratio:.1%})")
                    quality_score -= 0.1
        
        # ضمان أن quality_score في النطاق [0.0, 1.0]
        quality_score = max(0.0, min(1.0, quality_score))
        is_valid = quality_score >= 0.5 and QualityFlag.UNSUPPORTED_LANGUAGE not in flags and not excluded_found

        # Optional: AI classification for borderline documents (0.35–0.65)
        try:
            from configs.settings import settings
            if getattr(settings, "AI_QUALITY_GATE_USE_AI", False) and 0.35 <= quality_score <= 0.65:
                ai_label = _classify_quality_ai(title, content)
                if ai_label == "spam":
                    flags.append(QualityFlag.SPAM)
                    reasons.append("تصنيف AI: spam")
                    quality_score = min(quality_score, 0.4)
                elif ai_label == "ads":
                    flags.append(QualityFlag.ADS)
                    reasons.append("تصنيف AI: إعلان")
                    quality_score = min(quality_score, 0.45)
                elif ai_label == "low_quality":
                    flags.append(QualityFlag.LOW_CONTENT_QUALITY)
                    reasons.append("تصنيف AI: جودة منخفضة")
                    quality_score = min(quality_score, 0.45)
                elif ai_label == "valid":
                    quality_score = max(quality_score, 0.55)
                elif ai_label == "breaking_news":
                    flags.append(QualityFlag.BREAKING_NEWS)
                    reasons.append("تصنيف AI: أخبار عاجلة")
                    quality_score = min(1.0, quality_score + 0.1)
        except Exception as e:
            logger.debug("Quality gate AI skip: %s", e)

        quality_score = max(0.0, min(1.0, quality_score))
        is_valid = quality_score >= 0.5 and QualityFlag.UNSUPPORTED_LANGUAGE not in flags and not excluded_found

        return QualityResult(
            is_valid=is_valid,
            flags=flags,
            quality_score=quality_score,
            reasons=reasons
        )
    
    def should_reject(self, quality_result: QualityResult) -> bool:
        """
        تحديد إذا كان يجب رفض المستند
        
        Args:
            quality_result: نتيجة فحص الجودة
            
        Returns:
            True إذا كان يجب الرفض
        """
        # رفض إذا كان غير صالح أو يحتوي على flags خطيرة
        critical_flags = {
            QualityFlag.UNSUPPORTED_LANGUAGE,
            QualityFlag.SPAM,
            QualityFlag.ARCHIVE_PAGE,
            QualityFlag.EXCLUDED_CATEGORY  # فني/رياضي
        }
        
        if not quality_result.is_valid:
            return True
        
        if any(flag in quality_result.flags for flag in critical_flags):
            return True
        
        return False
    
    def add_quality_flags_to_metadata(
        self,
        metadata: Dict,
        quality_result: QualityResult
    ) -> Dict:
        """
        إضافة أعلام الجودة إلى metadata
        
        Args:
            metadata: metadata المستند
            quality_result: نتيجة فحص الجودة
            
        Returns:
            metadata محدث
        """
        if not metadata:
            metadata = {}
        
        metadata['quality_flags'] = [flag.value for flag in quality_result.flags]
        metadata['quality_score'] = quality_result.quality_score
        metadata['quality_reasons'] = quality_result.reasons
        metadata['quality_valid'] = quality_result.is_valid
        
        return metadata
    
    def save_quality_metrics(
        self,
        document_id: str,
        quality_result: QualityResult,
        extraction_method: str = None,
        detected_language: str = None,
        language_confidence: float = None,
        source_trust_score: float = None,
        source_category: str = None,
        session=None
    ) -> bool:
        """
        حفظ نتائج فحص الجودة في قاعدة البيانات
        
        Args:
            document_id: معرف المستند
            quality_result: نتيجة فحص الجودة
            extraction_method: طريقة الاستخراج (rss, web_scraper, etc.)
            detected_language: اللغة المكتشفة
            language_confidence: ثقة كشف اللغة
            source_trust_score: موثوقية المصدر
            source_category: فئة المصدر
            session: DB session (اختياري - إذا لم يتم توفيره، سيتم إنشاء session جديد)
        
        Returns:
            True إذا نجح الحفظ
        """
        try:
            from core.storage.database import DocumentQualityMetrics, Document, get_database_engine, get_session_factory
            from configs.settings import settings
            from datetime import datetime
            
            # إنشاء session إذا لم يتم توفيره
            if session is None:
                engine = get_database_engine(settings.DATABASE_URL)
                session_factory = get_session_factory(engine)
                session = session_factory()
                should_close = True
            else:
                should_close = False
            
            try:
                # تحديث جدول documents
                doc = session.query(Document).filter(Document.id == document_id).first()
                if doc:
                    doc.quality_score = quality_result.quality_score
                    doc.last_quality_check = datetime.now()
                    doc.quality_flags = [flag.value for flag in quality_result.flags]
                    
                    if source_trust_score is not None:
                        doc.source_reliability_score = source_trust_score
                    
                    # حساب extraction_confidence بناءً على النتائج
                    extraction_confidence = quality_result.quality_score
                    if detected_language and language_confidence:
                        extraction_confidence = (extraction_confidence + language_confidence) / 2.0
                    doc.extraction_confidence = extraction_confidence
                
                # حفظ في جدول DocumentQualityMetrics
                metrics = DocumentQualityMetrics(
                    document_id=document_id,
                    quality_score=quality_result.quality_score,
                    quality_flags=[flag.value for flag in quality_result.flags],
                    quality_reasons=quality_result.reasons,
                    extraction_method=extraction_method,
                    extraction_success=quality_result.is_valid,
                    content_length=len(doc.content) if doc else None,
                    title_length=len(doc.title) if doc else None,
                    detected_language=detected_language,
                    language_confidence=language_confidence,
                    source_trust_score=source_trust_score,
                    source_category=source_category,
                    rejected_reason="; ".join(quality_result.reasons) if not quality_result.is_valid else None,
                    checked_at=datetime.now(),
                    checked_by="system"
                )
                session.add(metrics)
                
                if should_close:
                    session.commit()
                    session.close()
                else:
                    # إذا كان session من الخارج، لا نعمل commit (يترك للمستدعي)
                    pass
                
                logger.debug(f"✅ تم حفظ quality metrics للمستند {document_id}")
                return True
                
            except Exception as e:
                if should_close:
                    session.rollback()
                    session.close()
                logger.error(f"❌ خطأ في حفظ quality metrics: {e}")
                return False
                
        except ImportError:
            logger.warning("⚠️  DocumentQualityMetrics غير متوفر - سيتم تخطي حفظ metrics")
            return False
        except Exception as e:
            logger.error(f"❌ خطأ في save_quality_metrics: {e}")
            return False
    
    def _detect_language(self, title: str, content: str, default_language: str = 'ar') -> str:
        """
        كشف اللغة تلقائياً (محسّن)
        
        Args:
            title: العنوان
            content: المحتوى
            default_language: اللغة الافتراضية
            
        Returns:
            كود اللغة المكتشفة ('ar', 'en', 'tr', إلخ)
        """
        # استخدام langdetect إذا متوفر
        if LANGDETECT_AVAILABLE:
            try:
                # دمج العنوان والمحتوى للكشف
                text = f"{title} {content[:500]}"  # أول 500 حرف من المحتوى
                if len(text.strip()) < 10:
                    return default_language
                
                detected = detect(text)
                # تحويل بعض الرموز إلى رموز قياسية
                lang_map = {
                    'ar': 'ar',  # العربية
                    'en': 'en',  # الإنجليزية
                    'tr': 'tr',  # التركية
                }
                return lang_map.get(detected, detected)
            except Exception as e:
                logger.debug(f"خطأ في langdetect: {e}")
                # السقوط إلى الكشف اليدوي
        
        # الكشف اليدوي (fallback)
        combined = f"{title} {content[:500]}".lower()
        
        # عد الأحرف العربية والإنجليزية والتركية
        arabic_count = len(self.arabic_pattern.findall(combined))
        english_count = len(self.english_pattern.findall(combined))
        turkish_count = len(self.turkish_pattern.findall(combined))
        total_chars = len(re.sub(r'\s', '', combined))
        
        if total_chars == 0:
            return default_language
        
        # حساب النسب
        arabic_ratio = arabic_count / total_chars if total_chars > 0 else 0
        english_ratio = english_count / total_chars if total_chars > 0 else 0
        turkish_ratio = turkish_count / total_chars if total_chars > 0 else 0
        
        # تحديد اللغة بناءً على النسبة الأكبر
        if arabic_ratio > 0.3:
            return 'ar'
        elif turkish_ratio > 0.1:
            return 'tr'
        elif english_ratio > 0.3:
            return 'en'
        else:
            return default_language


# Singleton
_quality_gate_instance = None


def get_quality_gate(settings=None) -> DataQualityGate:
    """
    الحصول على Data Quality Gate (Singleton)
    
    Args:
        settings: إعدادات النظام (اختياري) - إذا تم توفيرها، سيتم استخدامها لتكوين Quality Gate
    """
    global _quality_gate_instance
    if _quality_gate_instance is None:
        if settings:
            # استخدام الإعدادات من settings
            min_content_length = getattr(settings, 'QUALITY_MIN_CONTENT_LENGTH', 100)
            min_title_length = getattr(settings, 'QUALITY_MIN_TITLE_LENGTH', 10)
            _quality_gate_instance = DataQualityGate(
                min_content_length=min_content_length,
                min_title_length=min_title_length
            )
        else:
            _quality_gate_instance = DataQualityGate()
    return _quality_gate_instance
