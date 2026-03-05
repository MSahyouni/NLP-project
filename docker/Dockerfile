# Basir-OSINT Dockerfile
# Multi-stage build for production optimization
# Python 3.10 optimized build

# Stage 1: Build dependencies
FROM python:3.10-slim AS builder

WORKDIR /app

# تثبيت أدوات البناء فقط
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    g++ \
    && rm -rf /var/lib/apt/lists/* \
    && apt-get clean

# نسخ ملف المتطلبات فقط (لتحسين layer caching)
COPY requirements.txt ./

# تثبيت المتطلبات في مجلد منفصل مع تحسينات
# ملاحظة: يتم تثبيت gunicorn صراحةً لضمان توفره لتشغيل الإنتاج
# Memory optimizations: --no-cache-dir, compile with optimization level
RUN pip install --no-cache-dir --upgrade pip setuptools wheel && \
    pip install --user --no-cache-dir -r requirements.txt && \
    pip install --user --no-cache-dir gunicorn

# Stage 2: Runtime (صورة نهائية خفيفة)
FROM python:3.10-slim

WORKDIR /app

# تثبيت المتطلبات النظامية الأساسية فقط
RUN apt-get update && apt-get install -y --no-install-recommends \
    postgresql-client \
    curl \
    && rm -rf /var/lib/apt/lists/* \
    && apt-get clean \
    && apt-get autoremove -y

# إنشاء user غير root للأمان
RUN groupadd -r basir && useradd -r -g basir -m basir && \
    mkdir -p /home/basir/.local \
    /home/basir/.cache/huggingface \
    /app/logs && \
    chown -R basir:basir /home/basir /app

# نسخ Python packages من builder
COPY --from=builder --chown=basir:basir /root/.local /home/basir/.local

# نسخ الكود (بعد تثبيت dependencies لتحسين caching)
COPY --chown=basir:basir . .

# Healthcheck toggle (ARG قبل ENV)
ARG ENABLE_HEALTHCHECK=true

# تعيين متغيرات البيئة مع تحسينات الذاكرة
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONOPTIMIZE=2 \
    PYTHONHASHSEED=random \
    MALLOC_TRIM_THRESHOLD=256000 \
    PATH=/home/basir/.local/bin:$PATH \
    PYTHONPATH=/app \
    HOME=/home/basir \
    PYTHONIOENCODING=utf-8 \
    ENABLE_HEALTHCHECK=${ENABLE_HEALTHCHECK} \
    WEB_CONCURRENCY=2 \
    WORKER_CLASS=uvicorn.workers.UvicornWorker \
    MAX_REQUESTS=1000 \
    MAX_REQUESTS_JITTER=50 \
    GUNICORN_TIMEOUT=120 \
    GUNICORN_GRACEFUL_TIMEOUT=30 \
    GUNICORN_KEEP_ALIVE=5

# التبديل إلى user غير root
USER basir

# Health check محسّن (اختياري)
HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
  CMD /bin/sh -c 'if [ "$ENABLE_HEALTHCHECK" = "true" ]; then curl -fsS http://localhost:8000/health || exit 1; else exit 0; fi'

# نسخ وتشغيل entrypoint لإعداد العمال ديناميكياً
COPY --chown=basir:basir docker/entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

ENTRYPOINT ["/entrypoint.sh"]