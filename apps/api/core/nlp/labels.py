"""
Classification Labels
فئات التصنيف للنظام
"""

# الفئات الأساسية الثمانية
CLASSIFICATION_CATEGORIES = {
    "SECURITY": {
        "code": "SECURITY",
        "name": "أمني",
        "description": "حوادث أمنية، اشتباكات، تهديدات مباشرة، نشاطات مسلحة",
        "is_primary": True,
        "color": "#dc3545"  # أحمر
    },
    "MILITARY": {
        "code": "MILITARY",
        "name": "عسكري",
        "description": "تحركات قوات، تدريبات، تسليح، مناورات، عمليات عسكرية",
        "is_primary": True,
        "color": "#6c757d"  # رمادي
    },
    "TERRORISM": {
        "code": "TERRORISM",
        "name": "إرهاب وتطرف",
        "description": "جماعات متطرفة، تحريض، بيانات تبنّي عمليات، خطاب تكفيري",
        "is_primary": True,
        "color": "#8b0000"  # أحمر داكن
    },
    "DISINFORMATION": {
        "code": "DISINFORMATION",
        "name": "شائعات وحرب نفسية",
        "description": "أخبار مضللة، تضخيم، تشويه معنويات، حملات تأثير إعلامي",
        "is_primary": True,
        "color": "#ffc107"  # أصفر
    },
    "POLITICAL": {
        "code": "POLITICAL",
        "name": "سياسي – استراتيجي",
        "description": "مواقف رسمية، قرارات سيادية، تحالفات، تصعيد أو تهدئة",
        "is_primary": True,
        "color": "#007bff"  # أزرق
    },
    "PROTEST": {
        "code": "PROTEST",
        "name": "احتجاجات واضطرابات داخلية",
        "description": "مظاهرات، عصيان، توترات اجتماعية ذات بعد أمني",
        "is_primary": True,
        "color": "#fd7e14"  # برتقالي
    },
    "ECONOMIC": {
        "code": "ECONOMIC",
        "name": "اقتصادي ذو أثر أمني",
        "description": "عقوبات، أزمات وقود/غذاء، تهريب، تأثير اقتصادي على الاستقرار",
        "is_primary": True,
        "color": "#28a745"  # أخضر
    },
    "CRISIS": {
        "code": "CRISIS",
        "name": "كوارث وأزمات",
        "description": "كوارث طبيعية، أوبئة، أزمات إنسانية تؤثر على الأمن الوطني",
        "is_primary": True,
        "color": "#17a2b8"  # سماوي
    }
}

# فئات متقدمة (للتطوير لاحقاً)
ADVANCED_CATEGORIES = {
    "CYBER": {
        "code": "CYBER",
        "name": "سيبراني / معلوماتي",
        "description": "هجمات سيبرانية، تسريبات، حملات اختراق معلوماتي",
        "is_primary": True,
        "color": "#6f42c1"  # بنفسجي
    },
    "REGIONAL": {
        "code": "REGIONAL",
        "name": "إقليمي ودولي",
        "description": "تطورات خارجية ذات انعكاس مباشر على الأمن الوطني",
        "is_primary": True,
        "color": "#20c997"  # أخضر فاتح
    }
}

# قائمة رموز الفئات للتدريب
CATEGORY_LABELS = list(CLASSIFICATION_CATEGORIES.keys())

# عدد الفئات
NUM_CATEGORIES = len(CATEGORY_LABELS)

# خريطة من الاسم العربي إلى الرمز
ARABIC_TO_CODE = {
    cat["name"]: code for code, cat in CLASSIFICATION_CATEGORIES.items()
}

# خريطة من الرمز إلى الاسم العربي
CODE_TO_ARABIC = {
    code: cat["name"] for code, cat in CLASSIFICATION_CATEGORIES.items()
}


def get_category_info(code: str) -> dict:
    """الحصول على معلومات فئة محددة"""
    return CLASSIFICATION_CATEGORIES.get(code, {})


def get_all_categories() -> dict:
    """الحصول على جميع الفئات"""
    return CLASSIFICATION_CATEGORIES


def is_valid_category(code: str) -> bool:
    """التحقق من صحة رمز الفئة"""
    return code in CLASSIFICATION_CATEGORIES

