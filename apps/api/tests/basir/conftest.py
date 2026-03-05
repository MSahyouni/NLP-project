"""
Pytest Configuration
إعدادات pytest للاختبارات
"""

import os
import pytest
from configs.settings import settings


@pytest.fixture(scope="session", autouse=True)
def setup_test_environment():
    """
    إعداد بيئة الاختبار تلقائياً
    يضمن أن الاختبارات تعمل في بيئة development/test
    """
    # تعيين ENVIRONMENT=test إذا لم يتم تعيينه
    if not os.getenv("ENVIRONMENT"):
        os.environ["ENVIRONMENT"] = "test"
    
    # إعادة تحميل settings بعد تعيين ENVIRONMENT
    from configs.settings import Settings
    global settings
    settings = Settings()
    
    yield
    
    # تنظيف بعد الاختبارات (إن لزم)


@pytest.fixture(scope="function")
def test_settings():
    """
    إعدادات اختبار نظيفة
    """
    # التأكد من أن ENVIRONMENT ليس production
    original_env = os.getenv("ENVIRONMENT", "development")
    os.environ["ENVIRONMENT"] = "test"
    
    # إعادة تحميل settings
    from configs.settings import Settings
    test_settings = Settings()
    
    yield test_settings
    
    # استعادة ENVIRONMENT الأصلي
    if original_env:
        os.environ["ENVIRONMENT"] = original_env
    else:
        os.environ.pop("ENVIRONMENT", None)
