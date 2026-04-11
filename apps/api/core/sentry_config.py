"""
Sentry Configuration
إعدادات Sentry لتتبع الأخطاء
"""

import os
import logging
from typing import Optional

logger = logging.getLogger(__name__)


def init_sentry(dsn: Optional[str] = None, environment: Optional[str] = None) -> bool:
    """
    تهيئة Sentry لتتبع الأخطاء
    
    Args:
        dsn: Sentry DSN (من متغير البيئة SENTRY_DSN)
        environment: بيئة التطبيق (development, production, etc.)
    
    Returns:
        True إذا تم التهيئة بنجاح، False خلاف ذلك
    """
    # الحصول على DSN من متغير البيئة أو المعامل
    sentry_dsn = dsn or os.getenv("SENTRY_DSN")
    
    # إذا لم يكن هناك DSN، لا نفعّل Sentry
    if not sentry_dsn:
        logger.info("ℹ️ Sentry DSN not provided, skipping Sentry initialization")
        return False
    
    try:
        import sentry_sdk
        from sentry_sdk.integrations.fastapi import FastApiIntegration
        from sentry_sdk.integrations.sqlalchemy import SqlalchemyIntegration
        from sentry_sdk.integrations.redis import RedisIntegration
        from sentry_sdk.integrations.logging import LoggingIntegration
        
        # تحديد البيئة
        env = environment or os.getenv("SENTRY_ENVIRONMENT", "production")
        
        # إعدادات Logging Integration
        logging_integration = LoggingIntegration(
            level=logging.INFO,        # Capture info and above
            event_level=logging.ERROR  # Send errors as events
        )
        
        # تهيئة Sentry
        sentry_sdk.init(
            dsn=sentry_dsn,
            environment=env,
            integrations=[
                FastApiIntegration(transaction_style="endpoint"),
                SqlalchemyIntegration(),
                RedisIntegration(),
                logging_integration,
            ],
            # إعدادات الأداء
            traces_sample_rate=0.1,  # 10% من الطلبات
            profiles_sample_rate=0.1,  # 10% من الطلبات للـ profiling
            
            # إعدادات الأمان
            send_default_pii=False,  # لا ترسل معلومات شخصية
            
            # إعدادات أخرى
            attach_stacktrace=True,
            max_breadcrumbs=50,
        )
        
        logger.info(f"✅ Sentry initialized successfully - Environment: {env}")
        return True
        
    except ImportError:
        logger.warning("⚠️ sentry-sdk not installed. Install it in your venv with: python -m pip install sentry-sdk[fastapi]")
        return False
    except Exception as e:
        logger.error(f"❌ Failed to initialize Sentry: {str(e)}")
        return False
