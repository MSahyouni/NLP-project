"""
Logging Configuration
إعدادات نظام السجلات
"""

import asyncio
import json
import logging
import sys
from typing import Optional
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path


class SuppressCancelledErrorFilter(logging.Filter):
    """لا يسجّل سجلات ERROR الناتجة عن asyncio.CancelledError (متوقّع عند إيقاف الخادم)."""

    def filter(self, record: logging.LogRecord) -> bool:
        if record.exc_info:
            exc_type = record.exc_info[0]
            if exc_type is not None and issubclass(exc_type, asyncio.CancelledError):
                return False
        if record.getMessage() and "CancelledError" in record.getMessage():
            return False
        return True


class JsonFormatter(logging.Formatter):
    """
    Structured logging: one JSON object per line (timestamp, level, module, message).
    للتكامل مع Log Aggregators (ELK, Datadog, etc.).
    """
    def format(self, record: logging.LogRecord) -> str:
        log_obj = {
            "timestamp": self.formatTime(record, self.datefmt or "%Y-%m-%dT%H:%M:%S"),
            "level": record.levelname,
            "logger": record.name,
            "module": record.module,
            "message": record.getMessage(),
        }
        if record.exc_info:
            log_obj["exception"] = self.formatException(record.exc_info)
        if getattr(record, "request_id", None):
            log_obj["request_id"] = record.request_id
        if getattr(record, "user_id", None):
            log_obj["user_id"] = record.user_id
        return json.dumps(log_obj, ensure_ascii=False)


def setup_logging(
    log_level: str = "INFO",
    log_file: Optional[str] = None,
    log_format: Optional[str] = None,
    enable_file_logging: bool = True
) -> None:
    """
    إعداد نظام السجلات للتطبيق
    
    Args:
        log_level: مستوى السجلات (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        log_file: مسار ملف السجلات (اختياري)
        log_format: تنسيق السجلات (اختياري)
        enable_file_logging: تفعيل السجلات في ملف
    """
    # تحويل مستوى السجلات من نص إلى رقم
    numeric_level = getattr(logging, log_level.upper(), logging.INFO)
    
    # تنسيق السجلات: نص عادي أو JSON (سجلات هيكلية)
    use_json = os.getenv("LOG_FORMAT", "").strip().lower() == "json" or (log_format or "").strip().lower() == "json"
    if use_json:
        formatter = JsonFormatter()
    else:
        if log_format is None:
            log_format = (
                "%(asctime)s - %(name)s - %(levelname)s - "
                "%(filename)s:%(lineno)d - %(message)s"
            )
        formatter = logging.Formatter(log_format)
    
    # إعداد السجلات للـ console
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(numeric_level)
    console_handler.setFormatter(formatter)
    
    # إعداد السجلات للـ file (إذا كان مفعّل)
    handlers = [console_handler]
    
    if enable_file_logging:
        # إنشاء مجلد logs إذا لم يكن موجوداً
        log_dir = Path("logs")
        log_dir.mkdir(exist_ok=True)
        
        # تحديد ملف السجلات
        if log_file is None:
            log_file = log_dir / "basir-osint.log"
        
        # إعداد RotatingFileHandler (يدور الملفات تلقائياً)
        file_handler = RotatingFileHandler(
            log_file,
            maxBytes=10 * 1024 * 1024,  # 10 MB
            backupCount=5,  # يحتفظ بـ 5 ملفات احتياطية
            encoding='utf-8'
        )
        file_handler.setLevel(numeric_level)
        file_handler.setFormatter(formatter)
        handlers.append(file_handler)
    
    # فلتر لقمع CancelledError عند إيقاف الخادم (قبل basicConfig حتى يُطبّق على الـ handlers)
    _cancel_filter = SuppressCancelledErrorFilter()
    for h in handlers:
        h.addFilter(_cancel_filter)

    # إعداد الـ root logger
    logging.basicConfig(
        level=numeric_level,
        format=log_format,
        handlers=handlers,
        force=True  # إعادة تعيين الإعدادات إذا كانت موجودة
    )
    
    # تقليل مستوى السجلات للمكتبات الخارجية + قمع CancelledError في uvicorn
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
    uvicorn_error = logging.getLogger("uvicorn.error")
    uvicorn_error.setLevel(logging.INFO)
    uvicorn_error.addFilter(SuppressCancelledErrorFilter())
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    logging.getLogger("transformers").setLevel(logging.WARNING)
    logging.getLogger("torch").setLevel(logging.WARNING)
    
    # سجل رسالة نجاح
    logger = logging.getLogger(__name__)
    logger.info(f"✅ تم إعداد نظام السجلات بنجاح - المستوى: {log_level}")


def get_logger(name: str) -> logging.Logger:
    """
    الحصول على logger مخصص
    
    Args:
        name: اسم الـ logger (عادة __name__)
    
    Returns:
        Logger object
    """
    return logging.getLogger(name)
