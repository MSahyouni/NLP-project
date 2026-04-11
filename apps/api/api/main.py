"""
Basir-OSINT API
واجهة FastAPI الرئيسية للنظام
"""

from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse, Response
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
import asyncio
import os
import time
from slowapi import Limiter
from slowapi.util import get_remote_address

# -----------------------------
# Logging Configuration
# -----------------------------
from configs.settings import settings
from core.logging_config import setup_logging, get_logger

# إعداد نظام السجلات
log_level = os.getenv("LOG_LEVEL", "INFO")
setup_logging(log_level=log_level, enable_file_logging=not settings.DEBUG)
logger = get_logger(__name__)

# -----------------------------
# Sentry Error Tracking
# -----------------------------
from core.sentry_config import init_sentry

# تهيئة Sentry (إذا كان متوفراً)
sentry_dsn = os.getenv("SENTRY_DSN")
sentry_env = os.getenv("SENTRY_ENVIRONMENT", "production" if not settings.DEBUG else "development")
if sentry_dsn:
    init_sentry(dsn=sentry_dsn, environment=sentry_env)

# -----------------------------
# Rate Limiting (مهم)
# -----------------------------
from core.rate_limit import limiter

from api.auth.routes import router as auth_router

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan handlers (replaces deprecated on_event)."""
    logger.info("🚀 Basir-OSINT API starting up...")
    logger.info(f"📊 Environment: {'Development' if settings.DEBUG else 'Production'}")
    logger.info(f"🔧 Log Level: {log_level}")
    # Ensure SQLite schema exists (create missing tables) for local/dev usage.
    # For PostgreSQL: run migrations from migrations/ automatically.
    try:
        if str(settings.DATABASE_URL or "").startswith("postgresql"):
            from core.storage.database import get_database_engine, init_database
            from core.storage.run_migrations import run_migrations
            engine = get_database_engine(settings.DATABASE_URL)
            # Create base tables first
            init_database(engine)
            # Then apply migrations
            n = run_migrations(engine)
            if n > 0:
                logger.info("✅ Applied %d PostgreSQL migration(s)", n)
        if str(settings.DATABASE_URL or "").startswith("sqlite"):
            from core.storage.database import get_database_engine, ensure_sqlite_schema

            engine = get_database_engine(settings.DATABASE_URL)
            ensure_sqlite_schema(engine)
            logger.info("✅ SQLite schema ensured (create_all + add missing columns)")

            # Seed Sources table from settings (RSS_SOURCES) for better UX in UI.
            try:
                from core.ingestion.seed_sources import seed_rss_sources_from_settings

                seed_rss_sources_from_settings()
            except Exception as exc:
                logger.warning("⚠️ Failed to seed RSS sources: %s", exc)

            # Seed default indicators for training/demo UX.
            try:
                from core.indicators.seed_indicators import seed_default_indicators

                seed_default_indicators()
            except Exception as exc:
                logger.warning("⚠️ Failed to seed default indicators: %s", exc)

            # Seed early-warning thresholds + narrative rules + demo flags for training/demo UX.
            try:
                from core.events.seed_thresholds import seed_default_thresholds

                seed_default_thresholds()
            except Exception as exc:
                logger.warning("⚠️ Failed to seed default early-warning thresholds: %s", exc)

            try:
                from core.narratives.seed_narratives import seed_default_narrative_rules

                seed_default_narrative_rules()
            except Exception as exc:
                logger.warning("⚠️ Failed to seed default narrative rules: %s", exc)

            try:
                from core.flags.seed_flags import seed_demo_flags

                seed_demo_flags()
            except Exception as exc:
                logger.warning("⚠️ Failed to seed demo flags: %s", exc)
    except Exception as exc:
        logger.warning("⚠️ Failed to ensure SQLite schema: %s", exc)
    yield
    logger.info("🛑 Basir-OSINT API shutting down...")
    # إعطاء الطلبات الجارية لحظة للإكمال لتقليل CancelledError عند Ctrl+C
    await asyncio.sleep(0.3)

app = FastAPI(
    title="Basir-OSINT",
    description="Intelligent Open-Source Intelligence Platform",
    version="0.1.0",
    lifespan=lifespan,
)

# Middleware لتسجيل الطلبات + Security Headers
@app.middleware("http")
async def log_requests_and_security(request: Request, call_next):
    """تسجيل جميع الطلبات الواردة + إضافة Security Headers"""
    start_time = time.time()
    
    # تسجيل الطلب الوارد
    logger.info(
        f"📥 {request.method} {request.url.path} - "
        f"Client: {request.client.host if request.client else 'unknown'}"
    )
    
    try:
        response = await call_next(request)
        process_time = time.time() - start_time
        
        # Security Headers
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
        
        # Content-Security-Policy (أولي - يمكن تحسينه لاحقاً)
        if not settings.DEBUG:
            csp = (
                "default-src 'self'; "
                "script-src 'self' 'unsafe-inline' https://unpkg.com https://cdn.jsdelivr.net; "
                "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
                "font-src 'self' https://fonts.gstatic.com; "
                "img-src 'self' data: https:; "
                "connect-src 'self'; "
                "frame-ancestors 'none';"
            )
            response.headers["Content-Security-Policy"] = csp
        
        # تسجيل الاستجابة
        logger.info(
            f"📤 {request.method} {request.url.path} - "
            f"Status: {response.status_code} - "
            f"Time: {process_time:.3f}s"
        )
        
        return response
    except asyncio.CancelledError:
        # إعادة الرفع عند إيقاف الخادم (Ctrl+C) — سلوك متوقع
        raise
    except Exception as e:
        process_time = time.time() - start_time
        logger.error(
            f"❌ {request.method} {request.url.path} - "
            f"Error: {str(e)} - "
            f"Time: {process_time:.3f}s",
            exc_info=True
        )
        raise

# ربط limiter بالتطبيق (استخدام limiter من core.rate_limit)
app.state.limiter = limiter
app.add_middleware(SlowAPIMiddleware)

# Handler خاص بالـ rate limit
@app.exception_handler(RateLimitExceeded)
async def rate_limit_handler(request: Request, exc):
    logger.warning(
        f"⚠️ Rate limit exceeded - IP: {request.client.host if request.client else 'unknown'} - "
        f"Path: {request.url.path}"
    )
    return JSONResponse(
        status_code=429,
        content={"detail": "Rate limit exceeded"},
    )

# --------------------------------------------------
# Routers
# --------------------------------------------------
app.include_router(auth_router)

# إعداد CORS (مصدر واحد: configs.settings؛ في الإنتاج يُرفض * أو فارغ عبر validate_security)
cors_origins_str = (settings.CORS_ORIGINS or "").strip()
if cors_origins_str:
    allowed_origins = [o.strip() for o in cors_origins_str.split(",") if o.strip()]
else:
    allowed_origins = ["*"] if settings.DEBUG else []

# CORS configuration
allow_credentials = not settings.DEBUG and len(allowed_origins) > 0 and "*" not in allowed_origins

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)

# مسارات التصنيف (تحميل كسول)
try:
    from api.routes import classification
    app.include_router(classification.router)
except ImportError:
    pass

# مسارات AI Summaries
try:
    from api.routes import ai_summaries
    app.include_router(ai_summaries.router)
    app.include_router(ai_summaries.alert_router)
except ImportError as e:
    logger.warning("⚠️ AI Summaries routes not available: %s", e)

# مسارات AI Briefs
try:
    from api.routes import briefs
    app.include_router(briefs.router)
except ImportError as e:
    logger.warning("⚠️ AI Briefs routes not available: %s", e)

# مسارات المستندات
from api.routes import documents
app.include_router(documents.router)  # Legacy
app.include_router(documents.router_v1)  # v1

# مسارات الأحداث
from api.routes import events
app.include_router(events.router)
app.include_router(events.router_v1)

# مسارات المراجعة (Review Queue)
try:
    from api.routes import review
    app.include_router(review.router)
except ImportError:
    pass

# مسارات Stability Metrics
try:
    from api.routes import stability_metrics
    app.include_router(stability_metrics.router)
except ImportError:
    pass

# مسارات المصادر
try:
    from api.routes import sources
    app.include_router(sources.router)
except ImportError:
    pass

# مسارات المقاييس
try:
    from api.routes import metrics
    app.include_router(metrics.router)
except ImportError:
    pass

# مسارات الأحداث المتقدمة (تم دمجها في events.py)

# مسارات الذكاء الاصطناعي
try:
    from api.routes import ai
    app.include_router(ai.router)
except ImportError:
    pass

# AI Briefing (Q&A over documents)
try:
    from api.routes import ai_brief
    app.include_router(ai_brief.router)
except ImportError:
    pass

# مسارات AI Summaries (بما فيها Traceability)
try:
    from api.routes import ai_summaries
    app.include_router(ai_summaries.router)
    app.include_router(ai_summaries.alert_router)
    app.include_router(ai_summaries.trace_router)
except ImportError:
    pass

# مسارات Confidence Decomposition
try:
    from api.routes import confidence_decomposition
    app.include_router(confidence_decomposition.router)
except ImportError:
    pass

# مسارات RBAC
try:
    from api.routes import rbac
    app.include_router(rbac.router)
except ImportError:
    pass

# مسارات Audit Log
try:
    from api.routes import audit
    app.include_router(audit.router)
except ImportError:
    pass

# مسارات Annotations (ملاحظات بشرية)
try:
    from api.routes import annotations
    app.include_router(annotations.router)
except ImportError:
    pass

# مسارات Entity Intelligence Layer (P0-1)
try:
    from api.routes import entities
    app.include_router(entities.router)
except ImportError:
    pass

# مسارات Indicators & Warnings Engine (P0-4)
try:
    from api.routes import indicators
    app.include_router(indicators.router)
except ImportError:
    pass

# Autopilot (suggest + approve)
try:
    from api.routes import autopilot
    app.include_router(autopilot.router)
except ImportError:
    pass

# Dashboard (manager summary)
try:
    from api.routes import dashboard
    app.include_router(dashboard.router)
except ImportError:
    pass

# Search analytics (frontend telemetry)
try:
    from api.routes import search_analytics
    app.include_router(search_analytics.router)
except ImportError:
    pass

# P1: Hypothesis tracking
try:
    from api.routes import hypotheses
    app.include_router(hypotheses.router)
except ImportError:
    pass

# P2: Early Warning thresholds
try:
    from api.routes import early_warning_thresholds
    app.include_router(early_warning_thresholds.router)
except ImportError:
    pass

# P2: Flags + Narratives
try:
    from api.routes import flags
    app.include_router(flags.router)
except ImportError:
    pass

try:
    from api.routes import narratives
    app.include_router(narratives.router)
except ImportError:
    pass

# Sprint Intelligence APIs (signals, freshness, digest, briefs, explainability)
try:
    from api.routes import intel
    app.include_router(intel.router)
except ImportError:
    pass

# Geo features are disabled

# --------------------------------------------------
# Static UI
# --------------------------------------------------
ui_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "ui")
if os.path.exists(ui_path):
    # Mount static files for CSS, images, etc.
    app.mount("/static", StaticFiles(directory=ui_path), name="static")
    # Mount JS files specifically from the js subdirectory
    js_path = os.path.join(ui_path, "js")
    if os.path.exists(js_path):
        app.mount("/js", StaticFiles(directory=js_path), name="js")
    # Mount CSS files specifically from the css subdirectory
    css_path = os.path.join(ui_path, "css")
    if os.path.exists(css_path):
        app.mount("/css", StaticFiles(directory=css_path), name="css")

@app.get("/ui")
async def serve_ui():
    ui_file = os.path.join(
        os.path.dirname(os.path.dirname(__file__)),
        "ui",
        "index.html"
    )
    if os.path.exists(ui_file):
        # منع مشاكل cache/partial content التي قد تسبب أخطاء غريبة في المتصفح
        return FileResponse(
            ui_file,
            media_type="text/html; charset=utf-8",
            headers={
                "Cache-Control": "no-store, max-age=0",
                "Pragma": "no-cache",
            },
        )
    return {"message": "الواجهة الأمامية غير متوفرة"}

# Serve JS files directly (if needed)
@app.get("/js/{file_path:path}")
async def serve_js(file_path: str):
    """خدمة ملفات JavaScript (للتطوير فقط)"""
    if not settings.DEBUG:
        raise HTTPException(status_code=404, detail="Not available in production")
    js_file = os.path.join(
        os.path.dirname(os.path.dirname(__file__)),
        "ui",
        "js",
        file_path
    )
    if os.path.exists(js_file):
        return FileResponse(js_file, media_type="application/javascript")
    raise HTTPException(status_code=404, detail="JS file not found")

# --------------------------------------------------
# Health & Root
# --------------------------------------------------
@app.get("/")
def root():
    logger.debug("Root endpoint accessed")
    return {
        "project": "Basir-OSINT",
        "description": "Intelligent Open-Source Intelligence Platform",
        "status": "running",
        "version": "0.1.0"
    }

@app.get("/health")
def health_check():
    """فحص صحة التطبيق"""
    logger.debug("Health check endpoint accessed")
    return {
        "status": "healthy",
        "service": "Basir-OSINT API"
    }


@app.get("/api/config")
def get_api_config():
    """إعدادات API للواجهة: قاعدة الرابط (فارغة عند نفس الـ origin)"""
    return {
        "api_base": "",
        "project": "Basir-OSINT",
        "version": "0.1.0"
    }

@app.get("/favicon.ico", include_in_schema=False)
def favicon():
    """تفادي 404 لطلب favicon من المتصفح"""
    return Response(status_code=204)
