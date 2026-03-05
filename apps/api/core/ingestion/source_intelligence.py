"""
Source Intelligence Layer
طبقة ذكاء المصادر - تصنيف وسياسات مختلفة لكل Tier

سيناريو 3: ضخامة إعلامية (50k+ خبر/يوم)
"""

import logging
from enum import Enum
from typing import Dict, Optional, List, Set
from dataclasses import dataclass
from core.ingestion.url_utils import extract_domain

logger = logging.getLogger(__name__)


class SourceTier(Enum):
    """تصنيف المصادر"""
    TIER_1 = "tier_1"  # وكالات (Reuters, AFP, AP, DW, BBC)
    TIER_2 = "tier_2"  # قنوات إخبارية
    TIER_3 = "tier_3"  # مواقع محلية / مدونات


@dataclass
class TierPolicy:
    """سياسة لكل Tier"""
    always_fetch_html: bool  # جلب HTML دائماً أم حسب الطول
    fetch_interval_minutes: int  # الفترة بين الجلبات
    use_playwright: bool  # استخدام Playwright (للمستقبل)
    priority: int  # الأولوية (10 = عالي، 1 = منخفض)
    sampling_rate: int = 1  # 1 = كل شيء، 10 = 1 من كل 10


class SourceIntelligence:
    """
    طبقة ذكاء المصادر
    
    - تصنيف المصادر حسب Tier
    - تطبيق سياسات مختلفة لكل Tier
    - Sampling ذكي
    """
    
    def __init__(self, tier_config: Optional[Dict[str, Dict]] = None):
        """
        تهيئة Source Intelligence
        
        Args:
            tier_config: إعدادات مخصصة لكل Tier (اختياري)
        """
        # تصنيف المصادر (domain -> tier)
        self.domain_tiers: Dict[str, SourceTier] = self._build_domain_tiers()
        # cache لنتائج تصنيف AI للمجالات غير المعروفة
        self._ai_tier_cache: Dict[str, SourceTier] = {}
        
        # سياسات افتراضية
        self.tier_policies = self._build_default_policies()
        
        # تطبيق إعدادات مخصصة إن وجدت
        if tier_config:
            self._apply_custom_config(tier_config)
    
    def _build_domain_tiers(self) -> Dict[str, SourceTier]:
        """بناء تصنيف المصادر حسب domain"""
        tiers = {}
        
        # Tier 1: وكالات
        tier_1_domains = [
            "reuters.com", "reuters.com.ar",
            "afp.com", "afp.fr",
            "ap.org", "apnews.com",
            "dw.com", "dw.de",
            "bbc.com", "bbc.co.uk", "bbci.co.uk",
            "france24.com",
            "un.org", "news.un.org",
            "state.gov",
            "ecb.europa.eu",
            "federalreserve.gov",
            "europol.europa.eu",
        ]
        for domain in tier_1_domains:
            tiers[domain] = SourceTier.TIER_1
        
        # Tier 2: قنوات إخبارية
        tier_2_domains = [
            "aljazeera.com", "aljazeera.net",
            "cnn.com", "cnn.com.ar",
            "skynewsarabia.com",
            "rt.com", "rtarabic.com",
            "alarabiya.net", "alarabiya.com",
            "alhadath.net",
            "alhurra.com",
        ]
        for domain in tier_2_domains:
            tiers[domain] = SourceTier.TIER_2
        
        # Tier 3: افتراضي (كل ما تبقى)
        # سيتم تصنيفه تلقائياً كـ Tier 3
        
        return tiers
    
    def _build_default_policies(self) -> Dict[SourceTier, TierPolicy]:
        """بناء السياسات الافتراضية"""
        return {
            SourceTier.TIER_1: TierPolicy(
                always_fetch_html=True,
                fetch_interval_minutes=5,
                use_playwright=False,
                priority=10,
                sampling_rate=1  # كل شيء
            ),
            SourceTier.TIER_2: TierPolicy(
                always_fetch_html=False,  # فقط إذا RSS < 250
                fetch_interval_minutes=15,
                use_playwright=False,
                priority=5,
                sampling_rate=1  # كل شيء (يمكن تعديله لاحقاً)
            ),
            SourceTier.TIER_3: TierPolicy(
                always_fetch_html=False,
                fetch_interval_minutes=60,
                use_playwright=False,
                priority=1,
                sampling_rate=10  # 1 من كل 10
            ),
        }
    
    def _apply_custom_config(self, tier_config: Dict[str, Dict]):
        """تطبيق إعدادات مخصصة"""
        for tier_name, config in tier_config.items():
            try:
                tier = SourceTier[tier_name.upper()]
                if tier in self.tier_policies:
                    policy = self.tier_policies[tier]
                    if "always_fetch_html" in config:
                        policy.always_fetch_html = config["always_fetch_html"]
                    if "fetch_interval_minutes" in config:
                        policy.fetch_interval_minutes = config["fetch_interval_minutes"]
                    if "use_playwright" in config:
                        policy.use_playwright = config["use_playwright"]
                    if "priority" in config:
                        policy.priority = config["priority"]
                    if "sampling_rate" in config:
                        policy.sampling_rate = config["sampling_rate"]
            except (KeyError, ValueError) as e:
                logger.warning(f"⚠️  إعدادات Tier غير صحيحة: {tier_name} - {e}")
    
    def _classify_tier_ai(self, domain: str, url: str) -> Optional[SourceTier]:
        """
        تصنيف مصدر غير معروف عبر AI (وكالة، قناة إخبارية، مدونة/محلي).
        النتيجة تُخزّن في _ai_tier_cache.
        """
        if domain in self._ai_tier_cache:
            return self._ai_tier_cache[domain]
        try:
            from pydantic import BaseModel, Field
            from core.ai import get_ai_cfg
            from core.ai.client import AIClient, AIError
            from configs.settings import settings

            class TierOutput(BaseModel):
                tier: str = Field(description="tier_1 or tier_2 or tier_3")

            cfg = get_ai_cfg(settings)
            client = AIClient(cfg)
            system = (
                "أنت مساعد لتصنيف مصادر الأخبار. أعد JSON فقط.\n"
                "البنية: {\"tier\": \"tier_1\" أو \"tier_2\" أو \"tier_3\"}\n"
                "tier_1=وكالة أنباء عالمية، tier_2=قناة/موقع إخباري، tier_3=مدونة أو موقع محلي."
            )
            user = f"المصدر (نطاق/رابط): {domain} | {url[:200]}\n\nصنّف الـ tier."
            out = client.generate_json(system=system, user=user, out_model=TierOutput)
            if out and getattr(out, "tier", None):
                t = (getattr(out, "tier") or "").strip().lower()
                if t == "tier_1":
                    tier = SourceTier.TIER_1
                elif t == "tier_2":
                    tier = SourceTier.TIER_2
                else:
                    tier = SourceTier.TIER_3
                self._ai_tier_cache[domain] = tier
                return tier
        except (AIError, Exception) as e:
            logger.debug("Source tier AI classification failed: %s", e)
        return None

    def get_tier(self, url: str) -> SourceTier:
        """
        الحصول على Tier لمصدر معين.
        إن لم يكن المجال في القائمة الثابتة وُفعّل AI_SOURCE_INTELLIGENCE_USE_AI يُستدعى تصنيف AI (مع cache).
        """
        domain = extract_domain(url)
        if not domain:
            return SourceTier.TIER_3  # افتراضي
        
        # البحث المباشر
        if domain in self.domain_tiers:
            return self.domain_tiers[domain]
        
        # البحث الجزئي (subdomain)
        for known_domain, tier in self.domain_tiers.items():
            if domain.endswith(f".{known_domain}") or known_domain.endswith(f".{domain}"):
                return tier
        
        # مصدر غير معروف: تصنيف AI اختيارياً
        try:
            from core.ai.feature_flags import get_ai_feature_enabled
            if get_ai_feature_enabled("source_intelligence"):
                ai_tier = self._classify_tier_ai(domain, url)
                if ai_tier is not None:
                    return ai_tier
        except Exception:
            pass
        
        return SourceTier.TIER_3
    
    def get_policy(self, url: str) -> TierPolicy:
        """الحصول على سياسة لمصدر معين"""
        tier = self.get_tier(url)
        return self.tier_policies[tier]
    
    def should_fetch_html(
        self,
        article_url: str,
        rss_content_length: int,
        min_rss_length: int = 250
    ) -> bool:
        """
        تحديد ما إذا كان يجب جلب HTML
        
        Args:
            article_url: URL المقال (بعد canonicalization)
            rss_content_length: طول محتوى RSS
            min_rss_length: الحد الأدنى لمحتوى RSS
            
        Returns:
            True إذا كان يجب جلب HTML
        """
        # التصنيف بناءً على domain المقال (وليس feed URL)
        policy = self.get_policy(article_url)
        
        if policy.always_fetch_html:
            return True
        
        # فقط إذا كان RSS قصير
        if rss_content_length < min_rss_length:
            return True
        
        return False
    
    def should_sample_article(self, article_url: str, keywords: Optional[List[str]] = None) -> bool:
        """
        تحديد ما إذا كان يجب جلب مقال معين (Sampling)
        
        Sampling deterministic باستخدام hash(canonical_url) لضمان الثبات.
        
        Args:
            article_url: رابط المقال (بعد canonicalization)
            keywords: كلمات مفتاحية مهمة (اختياري)
            
        Returns:
            True إذا كان يجب جلب المقال
        """
        # التصنيف بناءً على domain المقال
        policy = self.get_policy(article_url)
        
        # Tier 1: كل شيء
        if policy.sampling_rate == 1:
            return True
        
        # Tier 2: كل شيء (لكن يمكن تعديله لاحقاً)
        if policy.sampling_rate == 1:
            return True
        
        # Tier 3: Sampling deterministic
        # خذ 1 من كل N باستخدام hash (deterministic)
        import hashlib
        # استخدام canonical URL لضمان الثبات
        hash_value = int(hashlib.md5(article_url.encode()).hexdigest(), 16)
        if hash_value % policy.sampling_rate != 0:
            return False
        
        # إذا كان يحتوي على keywords مهمة، خذه دائماً
        if keywords:
            # هنا يمكن إضافة منطق فحص keywords
            # (يحتاج محتوى RSS للفحص)
            pass
        
        return True
    
    def get_fetch_interval(self, url: str) -> int:
        """الحصول على الفترة بين الجلبات (بالدقائق)"""
        policy = self.get_policy(url)
        return policy.fetch_interval_minutes
    
    def get_priority(self, url: str) -> int:
        """الحصول على الأولوية"""
        policy = self.get_policy(url)
        return policy.priority


# Singleton instance
_source_intelligence: Optional[SourceIntelligence] = None


def get_source_intelligence(tier_config: Optional[Dict[str, Dict]] = None) -> SourceIntelligence:
    """
    الحصول على مثيل SourceIntelligence (Singleton)
    
    Args:
        tier_config: إعدادات مخصصة (اختياري)
        
    Returns:
        SourceIntelligence instance
    """
    global _source_intelligence
    
    if _source_intelligence is None:
        _source_intelligence = SourceIntelligence(tier_config)
    
    return _source_intelligence
