"""
Application Settings
إعدادات التطبيق
"""

import os
from typing import List, Optional, Dict
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import model_validator


class Settings(BaseSettings):
    """إعدادات النظام"""

    _repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
    model_config = SettingsConfigDict(
        env_file=os.path.join(_repo_root, ".env"),
        case_sensitive=True,
        extra="ignore",
    )
    
    # Application
    APP_NAME: str = "Basir-OSINT"
    APP_VERSION: str = "0.1.0"
    
    # Environment: development, test, production
    ENVIRONMENT: str = "development"
    
    # DEBUG: يتم تعيينه تلقائياً بناءً على ENVIRONMENT
    # يمكن تجاوزه عبر متغير البيئة DEBUG
    DEBUG: bool = False
    
    # Database
    # يمكن استخدام SQLite للاختبار: "sqlite:///./basir.db"
    # أو PostgreSQL للإنتاج: "postgresql://user:password@localhost/basir_db"
    DATABASE_URL: str = "sqlite:///./basir.db"  # SQLite للاختبار السريع
    # DATABASE_URL: str = "postgresql://user:password@localhost/basir_db"  # PostgreSQL

    # =========================
    # JWT Security
    # =========================
    # If True: disable authentication (no login screen, anonymous access).
    # WARNING: Do NOT enable in production environments.
    AUTH_DISABLED: bool = True
    JWT_SECRET_KEY: str = "CHANGE_THIS_SECRET_KEY"  # يجب تغييره في الإنتاج!
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    # CORS: في الإنتاج يجب تعيين نطاقات معروفة (مفصولة بفاصلة)، وليس *
    # مثال: https://app.example.com,https://dashboard.example.com
    CORS_ORIGINS: str = ""
    
    # Redis (للمهام الخلفية)
    REDIS_URL: str = "redis://localhost:6379/0"
    
    # NLP Models
    NER_MODEL_NAME: str = "aubmindlab/bert-base-arabertv2"
    # نموذج تصنيف عربي: استخدام AraBERT (أصغر وأسرع)
    CLASSIFIER_MODEL_NAME: str = "aubmindlab/bert-base-arabertv2"
    # بديل أكبر: "CAMeL-Lab/bert-base-arabic-camelbert-msa" (أدق لكن أكبر)
    
    # Trained Model Path - مسار النموذج المدرب (إن وجد)
    # إذا تم تحديده، سيستخدم النموذج المدرب بدلاً من النموذج الأساسي
    TRAINED_CLASSIFIER_PATH: Optional[str] = None  # تعطيل مؤقت - استخدام النموذج الأساسي
    # TRAINED_CLASSIFIER_PATH: Optional[str] = "./models/classifier"  # النموذج المدرب
    # TRAINED_CLASSIFIER_PATH: str = "./models/classifier"

    
    # RSS Sources - مصادر RSS متعددة اللغات (سياسة، اقتصاد، أمن)
    # ملاحظة: تم استبعاد المصادر الفنية والرياضية تلقائياً عبر Quality Gate
    # مصارد مُستبعَدة أو مُستبدَلة بسبب فشل DNS/SSL أو إرجاع HTML بدل XML:
    #   - Reuters: معطّل رسمياً (2020) + فشل DNS
    #   - CNN World: استبدال بـ HTTP لتجنب SSL EOF
    #   - France 24 FR: استبدال feeds.france24.com بـ www.france24.com
    #   - CGTN: استبدال feeds.cgtn.com بـ www.cgtn.com
    #   - Asia News: استبدال feeds.asianews.it بـ www.asianews.it
    #   - AllAfrica: فشل DNS (feeds.allafrica.com)
    RSS_SOURCES: List[str] = [
        # ====== مصادر عربية (14 مصدر) ======
        "https://feeds.bbci.co.uk/arabic/rss.xml",  # BBC Arabic
        "https://www.skynewsarabia.com/rss",  # سكاي نيوز عربية
        "https://arabic.cnn.com/rss",  # CNN Arabic
        "https://www.france24.com/ar/rss",  # فرانس 24 عربي
        "https://www.rtarabic.com/rss",  # RT Arabic
        "https://www.aljazeera.com/xml/rss/all.xml",  # الجزيرة (عربي/إنجليزي)
        "https://rss.dw.com/rdf/rss-ar-all",  # دويتشه فيله عربي
        "https://rss.dw.com/rdf/rss-ar-top",  # دويتشه فيله عربي - أهم
        "https://www.alquds.co.uk/feed/",  # القدس العربي
        "https://www.alaraby.co.uk/rss",  # العربي الجديد
        "https://www.albawaba.com/rss.xml",  # البوابة
        "https://arabic.euronews.com/rss?format=xml",  # يورونيوز عربي
        "https://arabic.sputniknews.com/export/rss2/index.xml",  # سبوتنيك عربي
        "https://www.youm7.com/rss/SectionRss?SectionID=65",  # اليوم السابع

        # ====== مصادر إنجليزية عالمية (7 مصادر؛ Reuters معطّل) ======
        "https://feeds.bbci.co.uk/news/rss.xml",  # BBC News
        # "https://feeds.reuters.com/reuters/topNews",  # Reuters - معطّل رسمياً + DNS fail
        "https://feeds.bloomberg.com/markets/news.rss",  # Bloomberg
        "https://feeds.theguardian.com/theguardian/world/rss",  # The Guardian
        "https://feeds.nbcnews.com/nbcnews/public/world",  # NBC News World
        "https://feeds.npr.org/1001",  # NPR World
        "http://rss.cnn.com/rss/cnn_world.rss",  # CNN World (HTTP لتجنب SSL EOF)
        "https://api.axios.com/feed/top/",  # Axios Top

        # ====== مصادر إنجليزية شرق أوسط / تحليل (3 مصادر) ======
        "https://www.middleeasteye.net/rss",  # Middle East Eye
        "https://www.timesofisrael.com/feed/",  # Times of Israel
        "https://www.jpost.com/rss/rssfeedsfrontpage.aspx",  # Jerusalem Post

        # ====== مصادر فرنسية (3 مصادر) ======
        "https://www.rfi.fr/fr/rss",  # RFI (بديل لـ flux-rss... الذي كان يُرجع HTML)
        "https://www.bfmtv.com/feeds/rss/info/",  # BFM TV
        "https://www.france24.com/fr/rss",  # France 24 Français (بديل لـ feeds.france24.com)

        # ====== مصادر إسبانية (1 مصدر) ======
        "https://elpais.com/rss/elpais/portada.xml",  # El País (بديل لـ feeds.elpais.com الذي كان يُرجع HTML)

        # ====== مصادر صينية (2 مصدر) ======
        "http://www.xinhuanet.com/english/rss/worldrss.xml",  # Xinhua World (بديل لـ index.rss الذي كان يُرجع HTML)
        "https://www.cgtn.com/subscribe/rss/section/world.xml",  # CGTN World (بديل لـ feeds.cgtn.com)

        # ====== مصادر روسية (2 مصدر) ======
        "https://tass.com/rss/v2.xml",  # TASS (بديل لـ v2.0/world_news.xml الذي كان يُرجع HTML)
        "https://www.themoscowtimes.com/rss/news",  # Moscow Times (بديل لـ all.xml الذي كان يُرجع HTML)

        # ====== مصادر تركية (2 مصدر) ======
        "https://www.aa.com.tr/en/rss/homepage",  # Anadolu Agency
        "https://www.trtworld.com/rss",  # TRT World

        # ====== مصادر آسيوية (2 مصدر) ======
        "https://www.asianews.it/en.xml",  # Asia News (بديل لـ feeds.asianews.it)
        "https://rss.dw.com/rdf/rss-en-top",  # DW English Top

        # ====== مصادر شرق أوسطية إنجليزية (2 مصدر) ======
        "http://www.arabnews.com/rss.xml",  # Arab News (بديل لـ /feed الذي كان يُرجع HTML)
        "https://www.thenational.ae/feed",  # The National

        # ====== مصادر مؤسسية موثوقة (OSINT رسمي) ======
        "https://news.un.org/feed/subscribe/en/news/all/rss.xml",  # UN News
        "https://www.state.gov/feed/",  # U.S. State Department
        "https://www.ecb.europa.eu/rss/press.html",  # European Central Bank
        "https://www.federalreserve.gov/feeds/press_all.xml",  # U.S. Federal Reserve
        "https://www.europol.europa.eu/rss.xml",  # Europol Newsroom

        # ====== مصادر أفريقية: AllAfrica معطّل (فشل DNS) ======
        # "https://feeds.allafrica.com/headlines.rss",  # AllAfrica - DNS fail
    ]

    # عدد الأخبار التي نحاول سحبها من كل مصدر في refresh
    RSS_LIMIT_PER_SOURCE: int = 50  # 50 خبر من كل مصدر
    # نافذة زمنية أوسع لجلب المزيد (بالساعات) - 7 أيام
    RSS_HOURS_BACK: int = 168  # 7 أيام (24 ساعة × 7)
    
    # =========================
    # RSS Article Fetching (Full-text)
    # =========================
    # RSS غالباً يعطي عنوان/مقتطف فقط؛ عند التفعيل سيتم جلب صفحة الخبر واستخراج النص الكامل.
    RSS_FETCH_ARTICLE_CONTENT: bool = True
    RSS_MIN_RSS_TEXT_LEN: int = 250  # إذا كان محتوى RSS أقل من هذا، حاول جلب الصفحة
    RSS_FETCH_TIMEOUT_SECONDS: int = 20
    RSS_MAX_HTML_BYTES: int = 2_000_000  # حماية من صفحات ضخمة
    # Allow using Playwright for fetching pages when other requests fail
    # This can be enabled globally, but we also support a per-domain allow-list
    RSS_ALLOW_PLAYWRIGHT: bool = True
    # Domains for which Playwright is allowed as a fallback (substring match)
    RSS_PLAYWRIGHT_DOMAINS: List[str] = ["bloomberg.com", "reuters.com", "france24.com", "bbc.com", "cnn.com"]

    # =========================
    # OSINT Pro Ingestion Profile
    # =========================
    # وضع احترافي: يفعّل اختيار المصادر بالأولوية والجودة
    OSINT_PRO_MODE: bool = False
    # الحد الأدنى للأولوية (1-10) لقبول المصدر أثناء refresh
    OSINT_MIN_SOURCE_PRIORITY: int = 1
    # التيارات المسموحة: tier_1,tier_2,tier_3
    OSINT_ALLOWED_TIERS: str = "tier_1,tier_2,tier_3"
    # سقف عدد مصادر RSS لكل refresh (0 = بدون سقف)
    RSS_MAX_FEEDS_PER_REFRESH: int = 0
    # عدد العمال المتوازيين لجلب feeds
    RSS_FEED_FETCH_MAX_WORKERS: int = 8

    # Processing
    BATCH_SIZE: int = 32
    MAX_TEXT_LENGTH: int = 512
    
    # Alerting
    ANOMALY_THRESHOLD: float = 0.7
    TREND_WINDOW_HOURS: int = 24
    
    # =========================
    # Data Quality & Filtering Settings
    # إعدادات جودة البيانات والترشيح
    # =========================
    # Quality Gate Thresholds
    QUALITY_MIN_CONTENT_LENGTH: int = 100  # الحد الأدنى لطول المحتوى
    QUALITY_MIN_TITLE_LENGTH: int = 10  # الحد الأدنى لطول العنوان
    QUALITY_SCORE_THRESHOLD: float = 0.5  # عتبة قبول الجودة (0.0 - 1.0)
    
    # Deduplication Settings
    DEDUP_SIMILARITY_THRESHOLD: float = 0.85  # عتبة التشابه للكشف عن التكرار (0.0 - 1.0)
    DEDUP_TIME_WINDOW_HOURS: int = 24  # نافذة زمنية للبحث عن التكرار (ساعات)
    DEDUP_MAX_CANDIDATES: int = 50  # الحد الأقصى للمرشحين في Candidate Retrieval
    DEDUP_MAX_SIMILARITY_COMPUTE: int = 100  # الحد الأقصى لحسابات Similarity الثقيلة
    DEDUP_USE_WEIGHTED_SIMILARITY: bool = True  # استخدام weighted similarity (أدق)
    
    # Content Normalization
    NORMALIZE_REMOVE_STOP_WORDS: bool = True  # إزالة stop words في التطبيع
    NORMALIZE_DEFAULT_LANGUAGE: str = "ar"  # اللغة الافتراضية ('ar', 'en', 'mixed')
    
    # =========================
    # AI Gateway Settings (Ollama Cloud أولاً — لا حاجة لتنزيل نماذج محلية)
    # =========================
    # AI Provider: ollama | openai
    AI_PROVIDER: str = "ollama"
    
    # AI Model (على Ollama Cloud: مثلاً gpt-oss:120b أو llama3.2 — لا تنزيل محلي)
    AI_MODEL: str = "gpt-oss:120b"
    
    # Ollama Cloud: https://ollama.com — استخدم مفتاح API من متغير البيئة OLLAMA_API_KEY
    # (للعمل المحلي فقط: http://localhost:11434)
    AI_BASE_URL: str = "https://ollama.com"
    
    # AI Timeout (seconds) — Cloud قد يحتاج وقتاً أطول
    AI_TIMEOUT: int = 60
    
    # AI Max Retries
    AI_MAX_RETRIES: int = 2

    # Summary Output Language (regardless of input language)
    # مثال: "ar" لجعل جميع الملخصات عربية حتى لو كان النص إنجليزي/فرنسي...
    AI_SUMMARY_OUTPUT_LANGUAGE: str = "ar"
    # If True: force summary output language to AI_SUMMARY_OUTPUT_LANGUAGE for all summarize endpoints
    AI_SUMMARY_FORCE_OUTPUT_LANGUAGE: bool = True

    # Used to invalidate cached summaries when prompt/policy changes
    AI_SUMMARY_POLICY_VERSION: str = "v8"

    # Ollama Cloud: sometimes returns empty visible output with done_reason=length.
    # These settings control a fast retry strategy in the client.
    AI_EMPTY_RESPONSE_RETRIES: int = 2
    AI_EMPTY_RESPONSE_RETRY_DELAY: float = 0.6

    # Thinking-capable models (e.g. gpt-oss) may consume output budget in "thinking"
    # and return empty visible content. Force a low thinking level for gpt-oss by default.
    # - For most models: boolean true/false
    # - For GPT-OSS: "low" | "medium" | "high"
    AI_THINK: Optional[bool] = False
    AI_GPT_OSS_THINK_LEVEL: str = "low"
    
    # OpenAI API Key (only if provider=openai)
    OPENAI_API_KEY: Optional[str] = None

    # =========================
    # AI Expansion (Embeddings, NER, Linking, etc.) — يعمل مع Ollama Cloud
    # =========================
    # نموذج التضمينات: None = استخدام نفس AI_MODEL على Cloud (لا تنزيل nomic-embed-text محلياً)
    AI_EMBEDDING_MODEL: Optional[str] = None
    # ميزات التضمينات: إن لم يدعم Cloud /api/embeddings تُعطّل تلقائياً والمسار البديل يعمل
    AI_USE_EMBEDDINGS: bool = True
    AI_ENTITY_EXTRACTION_USE_AI: bool = True
    AI_EVENT_LINKING_USE_AI: bool = True
    AI_QUALITY_GATE_USE_AI: bool = True
    AI_DEDUP_USE_EMBEDDINGS: bool = True
    AI_CLUSTERING_USE_EMBEDDINGS: bool = True
    AI_SEARCH_QUERY_EXPANSION: bool = True
    AI_SEARCH_SEMANTIC: bool = False  # requires doc embeddings storage when True
    AI_NARRATIVES_SEMANTIC_SCORE: bool = True
    # عند استخدام Fallback الإرشادي: استدعاء AI خفيف لتحسين rationale للاقتراحات
    AI_AUTOPILOT_REFINE_FALLBACK: bool = False
    # صلة الدليل بالحدث: استدعاء AI لتقدير relevance ثم دمجها مع الحساب الإرشادي
    AI_EVIDENCE_RELEVANCE_USE_AI: bool = False
    # أوزان دمج صلة الدليل: AI_weight + rule_weight يُفضّل أن يساويا 1.0
    AI_EVIDENCE_RELEVANCE_AI_WEIGHT: float = 0.6
    AI_EVIDENCE_RELEVANCE_RULE_WEIGHT: float = 0.4
    # تصنيف المصادر غير المعروفة (Tier) عبر AI مع cache
    AI_SOURCE_INTELLIGENCE_USE_AI: bool = False
    # اقتراح عنوان/وصف حدث من المستند عند الإنشاء (من API أو عند title=None)
    AI_EVENT_SUGGEST_TITLE: bool = False
    # أولوية التنبيهات (عاجل/عادي/منخفض) عبر AI
    AI_ALERT_URGENCY_USE_AI: bool = False
    # تصنيف نغمة/اتجاه المستند (محايد/سلبي/إيجابي/تحذيري)
    AI_SENTIMENT_USE_AI: bool = False
    # تصنيف نوع المحتوى (عاجل/تحليل/رأي/إعلان/تقرير)
    AI_CONTENT_TYPE_USE_AI: bool = False

    # AI Rate Limiting
    AI_MAX_DAILY_REQUESTS: int = 500
    AI_MAX_REQUESTS_PER_HOUR: int = 100
    AI_MAX_REQUESTS_PER_DAY: int = 1000
    AI_RESET_HOUR: int = 0  # الساعة التي يتم فيها إعادة تعيين الحد اليومي (0 = منتصف الليل)
    AI_AUTO_DISABLE: bool = False  # تعطيل AI تلقائياً عند تجاوز الحد اليومي
    
    # =========================
    # Ollama Cloud (Legacy - يُفضّل استخدام AI_* أعلاه)
    # =========================
    # اعتماد كامل على Ollama Cloud — مفتاح API من OLLAMA_API_KEY، لا تنزيل نماذج محلية
    OLLAMA_API_URL: str = "https://ollama.com"
    OLLAMA_API_KEY: Optional[str] = None  # مطلوب للـ Cloud: تعيينه من متغير البيئة
    OLLAMA_MODEL: str = "gpt-oss:120b"
    OLLAMA_TIMEOUT: int = 120
    OLLAMA_ENABLED: bool = True
    
    # =========================
    # Twitter/X Sources
    # =========================
    # Twitter/X Bearer Token (من developer.twitter.com)
    TWITTER_BEARER_TOKEN: Optional[str] = None  # يجب تعيينه من متغير البيئة
    
    # Twitter Accounts - حسابات Twitter للأخبار العربية
    TWITTER_ACCOUNTS: List[str] = [
        # حسابات إخبارية رئيسية
        "AJArabic",      # الجزيرة نت
        "BBCArabic",     # بي بي سي عربي
        "SkyNewsArabia", # سكاي نيوز عربية
        "CNNarabic",     # CNN بالعربية
        "France24_ar",   # فرانس 24
        "ReutersArabic", # رويترز العربية
        "AlArabiya",     # العربية
        "AlHadath",      # الحدث
        "Alhurra",       # الحرة
        "dw_arabic",     # دويتشه فيله
    ]
    
    # =========================
    # Scalability Settings (سيناريو 2 & 3)
    # =========================
    
    # Parallel Fetching (سيناريو 2)
    PARALLEL_FETCH_MAX_CONCURRENT: int = 10  # الحد الأقصى للطلبات المتزامنة (إجمالي)
    PARALLEL_FETCH_PER_DOMAIN: int = 5  # الحد الأقصى للطلبات المتزامنة لكل domain
    PARALLEL_FETCH_TIMEOUT: int = 20  # timeout لكل طلب (ثواني)
    PARALLEL_FETCH_MAX_RETRIES: int = 3  # عدد المحاولات عند الفشل
    PARALLEL_FETCH_BACKOFF_BASE: float = 2.0  # قاعدة exponential backoff
    
    # Source Intelligence Layer (سيناريو 3)
    # سياسات مختلفة لكل Tier
    SOURCE_TIER_POLICIES: Dict[str, Dict] = {
        "tier_1": {
            "always_fetch_html": True,
            "fetch_interval_minutes": 5,
            "use_playwright": False,
            "priority": 10,
            "sampling_rate": 1  # كل شيء
        },
        "tier_2": {
            "always_fetch_html": False,  # فقط إذا RSS < 250
            "fetch_interval_minutes": 15,
            "use_playwright": False,
            "priority": 5,
            "sampling_rate": 1  # كل شيء
        },
        "tier_3": {
            "always_fetch_html": False,
            "fetch_interval_minutes": 60,
            "use_playwright": False,
            "priority": 1,
            "sampling_rate": 10  # 1 من كل 10
        }
    }
    
    @model_validator(mode='after')
    def validate_security(self):
        """التحقق من إعدادات الأمان في الإنتاج"""
        # تعيين DEBUG تلقائياً بناءً على ENVIRONMENT إذا لم يتم تعيينه صراحة
        if self.DEBUG is False and self.ENVIRONMENT != "production":
            # في development/test، DEBUG=True افتراضيًا
            self.DEBUG = True
        
        # التحقق من الأمان فقط في بيئة الإنتاج
        if self.ENVIRONMENT.lower() == "production":
            if not self.JWT_SECRET_KEY or self.JWT_SECRET_KEY == "CHANGE_THIS_SECRET_KEY":
                raise ValueError(
                    "⚠️ JWT_SECRET_KEY يجب تغييره في الإنتاج! "
                    "استخدم داخل البيئة الافتراضية: python -m scripts.generate_secret_key"
                )
            if len(self.JWT_SECRET_KEY) < 32:
                raise ValueError(
                    "⚠️ JWT_SECRET_KEY يجب أن يكون 32 حرف على الأقل للأمان!"
                )
            # تقييد CORS في الإنتاج: لا يسمح بـ * أو قائمة فارغة
            cors = (self.CORS_ORIGINS or "").strip()
            if not cors or "*" in cors:
                raise ValueError(
                    "⚠️ في الإنتاج يجب تعيين CORS_ORIGINS لنطاقات معروفة (مفصولة بفاصلة)، وليس * أو فارغاً. "
                    "مثال: CORS_ORIGINS=https://app.example.com,https://dashboard.example.com"
                )
        return self
    
# إنشاء مثيل الإعدادات
settings = Settings()


