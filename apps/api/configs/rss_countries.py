"""
RSS Sources with Country/Region Mapping
خريطة مصادر RSS مع تحديد الدول والمناطق
"""

# قائمة شاملة للمصادر مع البلدان والأقاليم المرتبطة بها
RSS_SOURCES_WITH_COUNTRIES = {
    # ====== مصادر عربية (14 مصدر) ======
    "https://feeds.bbci.co.uk/arabic/rss.xml": {
        "name": "BBC Arabic",
        "language": "ar",
        "countries": ["SA", "AE", "EG", "IQ", "SY", "LB", "JO", "KW", "QA", "BH", "OM"],
        "region": "Middle East & North Africa",
        "category": "International"
    },
    "https://www.skynewsarabia.com/rss": {
        "name": "Sky News Arabia",
        "language": "ar",
        "countries": ["AE", "SA", "EG", "KW"],
        "region": "Middle East",
        "category": "International"
    },
    "https://arabic.cnn.com/rss": {
        "name": "CNN Arabic",
        "language": "ar",
        "countries": ["AE", "SA", "EG", "IQ"],
        "region": "Middle East & North Africa",
        "category": "International"
    },
    "https://www.france24.com/ar/rss": {
        "name": "France 24 Arabic",
        "language": "ar",
        "countries": ["FR", "SA", "AE", "EG"],
        "region": "Europe & Middle East",
        "category": "International"
    },
    "https://www.rtarabic.com/rss": {
        "name": "RT Arabic",
        "language": "ar",
        "countries": ["RU", "SA", "AE", "EG"],
        "region": "Russia & Middle East",
        "category": "International"
    },
    "https://www.aljazeera.com/xml/rss/all.xml": {
        "name": "Al Jazeera",
        "language": "ar",
        "countries": ["QA", "SA", "AE", "EG", "IQ"],
        "region": "Middle East",
        "category": "International"
    },
    "https://rss.dw.com/rdf/rss-ar-all": {
        "name": "Deutsche Welle Arabic",
        "language": "ar",
        "countries": ["DE", "SA", "AE", "EG"],
        "region": "Europe & Middle East",
        "category": "International"
    },
    "https://rss.dw.com/rdf/rss-ar-top": {
        "name": "Deutsche Welle Arabic Top",
        "language": "ar",
        "countries": ["DE", "SA", "AE", "EG"],
        "region": "Europe & Middle East",
        "category": "International"
    },
    "https://www.alquds.co.uk/feed/": {
        "name": "Al Quds Al Arabi",
        "language": "ar",
        "countries": ["GB", "SA", "PS", "LB"],
        "region": "UK & Middle East",
        "category": "Arab Press"
    },
    "https://www.alaraby.co.uk/rss": {
        "name": "Al Araby Al Jadeed",
        "language": "ar",
        "countries": ["GB", "SA", "EG", "LB"],
        "region": "UK & Middle East",
        "category": "Arab Press"
    },
    "https://www.albawaba.com/rss.xml": {
        "name": "Al Bawaba News",
        "language": "ar",
        "countries": ["SA", "AE", "EG", "IQ"],
        "region": "Middle East",
        "category": "Arab Press"
    },
    "https://arabic.euronews.com/rss?format=xml": {
        "name": "Euronews Arabic",
        "language": "ar",
        "countries": ["EU", "SA", "AE"],
        "region": "Europe & Middle East",
        "category": "International"
    },
    "https://arabic.sputniknews.com/export/rss2/index.xml": {
        "name": "Sputnik Arabic",
        "language": "ar",
        "countries": ["RU", "SA", "AE", "EG"],
        "region": "Russia & Middle East",
        "category": "International"
    },
    "https://www.youm7.com/rss/SectionRss?SectionID=65": {
        "name": "Youm7",
        "language": "ar",
        "countries": ["EG"],
        "region": "Egypt",
        "category": "Local"
    },

    # ====== مصادر إنجليزية (6 مصادر) ======
    "https://feeds.bbci.co.uk/news/rss.xml": {
        "name": "BBC News",
        "language": "en",
        "countries": ["GB", "US", "CA", "AU"],
        "region": "Anglo-sphere",
        "category": "International"
    },
    # Reuters معطّل (رسمياً + DNS): "https://feeds.reuters.com/reuters/topNews"
    "http://rss.cnn.com/rss/cnn_world.rss": {
        "name": "CNN World",
        "language": "en",
        "countries": ["US", "GB"],
        "region": "International",
        "category": "International"
    },
    "https://feeds.bloomberg.com/markets/news.rss": {
        "name": "Bloomberg",
        "language": "en",
        "countries": ["US"],
        "region": "North America",
        "category": "Financial"
    },
    "https://feeds.theguardian.com/theguardian/world/rss": {
        "name": "The Guardian",
        "language": "en",
        "countries": ["GB", "US", "CA", "AU"],
        "region": "Anglo-sphere",
        "category": "International"
    },
    "https://feeds.nbcnews.com/nbcnews/public/world": {
        "name": "NBC News",
        "language": "en",
        "countries": ["US"],
        "region": "North America",
        "category": "International"
    },
    "https://feeds.npr.org/1001": {
        "name": "NPR World",
        "language": "en",
        "countries": ["US", "GB", "CN", "RU"],
        "region": "International",
        "category": "International"
    },
    "https://api.axios.com/feed/top/": {
        "name": "Axios",
        "language": "en",
        "countries": ["US"],
        "region": "North America",
        "category": "International"
    },
    "https://www.middleeasteye.net/rss": {
        "name": "Middle East Eye",
        "language": "en",
        "countries": ["GB", "PS", "LB", "SY", "IQ", "YE", "SA", "AE"],
        "region": "Middle East",
        "category": "International"
    },
    "https://www.timesofisrael.com/feed/": {
        "name": "Times of Israel",
        "language": "en",
        "countries": ["IL", "PS"],
        "region": "Middle East",
        "category": "International"
    },
    "https://www.jpost.com/rss/rssfeedsfrontpage.aspx": {
        "name": "Jerusalem Post",
        "language": "en",
        "countries": ["IL", "PS"],
        "region": "Middle East",
        "category": "International"
    },

    # ====== مصادر فرنسية (3 مصادر) ======
    "https://www.rfi.fr/fr/rss": {
        "name": "RFI Français",
        "language": "fr",
        "countries": ["FR", "CD", "SN", "CI"],
        "region": "Francophone",
        "category": "International"
    },
    "https://www.bfmtv.com/feeds/rss/info/": {
        "name": "BFM TV",
        "language": "fr",
        "countries": ["FR"],
        "region": "France",
        "category": "Local"
    },
    "https://www.france24.com/fr/rss": {
        "name": "France 24 Français",
        "language": "fr",
        "countries": ["FR"],
        "region": "France",
        "category": "International"
    },

    # ====== مصادر إسبانية (1 مصدر) ======
    "https://elpais.com/rss/elpais/portada.xml": {
        "name": "El País",
        "language": "es",
        "countries": ["ES", "MX", "AR"],
        "region": "Hispanophone",
        "category": "International"
    },
    # ====== مصادر صينية (2 مصدر) ======
    "http://www.xinhuanet.com/english/rss/worldrss.xml": {
        "name": "Xinhua News",
        "language": "en",
        "countries": ["CN"],
        "region": "Asia",
        "category": "International"
    },
    "https://www.cgtn.com/subscribe/rss/section/world.xml": {
        "name": "CGTN",
        "language": "en",
        "countries": ["CN"],
        "region": "Asia",
        "category": "International"
    },

    # ====== مصادر روسية (2 مصدر) ======
    "https://tass.com/rss/v2.xml": {
        "name": "TASS News",
        "language": "en",
        "countries": ["RU"],
        "region": "Russia & Central Asia",
        "category": "International"
    },
    "https://www.themoscowtimes.com/rss/news": {
        "name": "Moscow Times",
        "language": "en",
        "countries": ["RU"],
        "region": "Russia",
        "category": "International"
    },

    # ====== مصادر تركية (1 مصدر) ======
    "https://www.aa.com.tr/en/rss/homepage": {
        "name": "Anadolu Agency",
        "language": "en",
        "countries": ["TR", "SA", "AE"],
        "region": "Turkey & Middle East",
        "category": "International"
    },
    "https://www.trtworld.com/rss": {
        "name": "TRT World",
        "language": "en",
        "countries": ["TR", "SA", "AE", "SY", "IQ"],
        "region": "Turkey & Middle East",
        "category": "International"
    },

    # ====== مصادر آسيوية / DW إنجليزي ======
    "https://www.asianews.it/en.xml": {  # بديل لـ feeds.asianews.it (DNS)
        "name": "Asia News",
        "language": "en",
        "countries": ["IN", "JP", "KR", "TH"],
        "region": "Asia",
        "category": "International"
    },
    "https://rss.dw.com/rdf/rss-en-top": {
        "name": "Deutsche Welle English",
        "language": "en",
        "countries": ["DE", "US", "GB", "RU"],
        "region": "Europe & International",
        "category": "International"
    },

    # ====== مصادر شرق أوسطية إنجليزية (2 مصدر) ======
    "http://www.arabnews.com/rss.xml": {
        "name": "Arab News",
        "language": "en",
        "countries": ["SA", "AE", "EG", "IQ"],
        "region": "Middle East",
        "category": "Arab Press"
    },
    "https://www.thenational.ae/feed": {
        "name": "The National",
        "language": "en",
        "countries": ["AE", "SA"],
        "region": "Middle East",
        "category": "Arab Press"
    },

    # ====== مصادر مؤسسية موثوقة (OSINT رسمي) ======
    "https://news.un.org/feed/subscribe/en/news/all/rss.xml": {
        "name": "UN News",
        "language": "en",
        "countries": ["UN", "US", "GB", "CH"],
        "region": "Global",
        "category": "International Organization"
    },
    "https://www.state.gov/feed/": {
        "name": "U.S. State Department",
        "language": "en",
        "countries": ["US"],
        "region": "North America",
        "category": "Government"
    },
    "https://www.ecb.europa.eu/rss/press.html": {
        "name": "European Central Bank",
        "language": "en",
        "countries": ["EU", "DE", "FR", "IT", "ES"],
        "region": "Europe",
        "category": "Central Bank"
    },
    "https://www.federalreserve.gov/feeds/press_all.xml": {
        "name": "Federal Reserve",
        "language": "en",
        "countries": ["US"],
        "region": "North America",
        "category": "Central Bank"
    },
    "https://www.europol.europa.eu/rss.xml": {
        "name": "Europol",
        "language": "en",
        "countries": ["EU", "NL", "DE", "FR", "BE"],
        "region": "Europe",
        "category": "Law Enforcement"
    },

    # ====== مصادر أفريقية: AllAfrica معطّل (فشل DNS) ======
    # "https://feeds.allafrica.com/headlines.rss": { ... },
}


def get_countries_for_source(rss_url: str) -> list:
    """
    احصل على قائمة البلدان لمصدر RSS محدد
    
    Args:
        rss_url: رابط RSS
        
    Returns:
        قائمة رموز ISO للبلدان
    """
    source_info = RSS_SOURCES_WITH_COUNTRIES.get(rss_url, {})
    return source_info.get("countries", ["UNKNOWN"])


def get_source_info(rss_url: str) -> dict:
    """
    احصل على معلومات كاملة عن مصدر RSS
    
    Args:
        rss_url: رابط RSS
        
    Returns:
        قاموس بمعلومات المصدر
    """
    return RSS_SOURCES_WITH_COUNTRIES.get(rss_url, {
        "name": "Unknown Source",
        "language": "unknown",
        "countries": ["UNKNOWN"],
        "region": "Unknown",
        "category": "Unknown"
    })


# قائمة رموز ISO 3166-1 alpha-2
ISO_COUNTRIES = {
    "SA": "السعودية",
    "AE": "الإمارات",
    "EG": "مصر",
    "IQ": "العراق",
    "SY": "سوريا",
    "LB": "لبنان",
    "JO": "الأردن",
    "KW": "الكويت",
    "QA": "قطر",
    "BH": "البحرين",
    "OM": "عمان",
    "GB": "المملكة المتحدة",
    "US": "الولايات المتحدة",
    "FR": "فرنسا",
    "DE": "ألمانيا",
    "RU": "روسيا",
    "CN": "الصين",
    "JP": "اليابان",
    "IN": "الهند",
    "BR": "البرازيل",
    "CA": "كندا",
    "AU": "أستراليا",
    "ES": "إسبانيا",
    "MX": "المكسيك",
    "TR": "تركيا",
    "PK": "باكستان",
    "BD": "بنجلاديش",
    "TH": "تايلاند",
    "KR": "كوريا الجنوبية",
    "NG": "نيجيريا",
    "KE": "كينيا",
    "ZA": "جنوب أفريقيا",
    "ET": "إثيوبيا",
    "IL": "إسرائيل",
    "CD": "الكونغو الديمقراطية",
    "SN": "السنغال",
    "CI": "ساحل العاج",
    "PS": "فلسطين",
    "EU": "الاتحاد الأوروبي",
    "UNKNOWN": "غير محدد"
}
