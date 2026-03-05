"""
Documents Routes
مسارات API للمستندات
"""

import logging
import threading
import asyncio
from datetime import datetime
from fastapi import APIRouter, HTTPException, Query, Request, Depends, Response
from fastapi.responses import JSONResponse, StreamingResponse
from typing import List, Optional, Dict, Any, Iterable
from sqlalchemy.orm import Session
from slowapi import Limiter

from api.auth.deps import get_current_user
from core.rate_limit import limiter

from core.storage.database import (
    get_database_engine,
    get_session_factory,
    Document,
    Category,
    Classification
)
from configs.settings import settings
from configs.rss_countries import get_source_info
from core.ingestion.connectors.rss_connector import RSSManager
from core.ingestion.source_manager import SourceManager, SourceType, SourceTag
from core.storage.models import Document as DocumentModel
from pydantic import BaseModel
from core.ai.services import get_ai_service
from core.events.linking import suggest_events_for_document

logger = logging.getLogger(__name__)

# Search filter: when AI_SEARCH_QUERY_EXPANSION is True, expands query with AI synonyms
def _search_filter(search: Optional[str], Document, or_):
    if not search or not search.strip():
        return None
    try:
        from core.ai.search_utils import expand_search_query_ai
        terms = expand_search_query_ai(search.strip())
    except Exception:
        terms = [search.strip()]
    clauses = []
    for t in terms:
        if not t:
            continue
        st = f"%{t}%"
        clauses.append(Document.title.ilike(st))
        clauses.append(Document.content.ilike(st))
    return or_(*clauses) if clauses else None

# API Versioning (P2)
router_v1 = APIRouter(prefix="/api/v1/documents", tags=["Documents v1"])
router = APIRouter(prefix="/documents", tags=["Documents"])  # Legacy (backward compatibility)


class DocumentResponse(BaseModel):
    """استجابة المستند"""
    id: str
    title: str
    content: Optional[str] = None  # فقط في GET /documents/{id}
    content_preview: Optional[str] = None  # preview في القائمة (نص فقط - آمن)
    content_length: Optional[int] = None  # طول المحتوى (أحرف)
    word_count: Optional[int] = None  # عدد الكلمات (تحسين تحليلي)
    source: str
    source_url: str
    published_at: str
    collected_at: str
    language: str
    category: Optional[str] = None
    extraction_method: Optional[str] = None  # trafilatura, bs4, rss (RSS Full-text extraction)
    meta_data: Optional[Dict[str, Any]] = None  # معلومات إضافية (feed_url, author, tags, etc.)
    quality_score: Optional[float] = None  # درجة الجودة 0.0–1.0 (عرض استخباراتي)
    extraction_confidence: Optional[float] = None  # ثقة الاستخراج 0.0–1.0


class RefreshResponse(BaseModel):
    """استجابة تحديث الأخبار من RSS"""
    fetched: int  # عدد المستندات الجديدة المُدخلة (للتوافق مع الواجهة)
    total_fetched: int  # إجمالي ما تم جلبه من المصادر قبل إزالة المكرر
    sources: List[str]
    skipped_duplicate: Optional[int] = None  # عدد المتخطى (الرابط موجود مسبقاً)


# حالة مهمة التحديث في الخلفية (للنهج الاحترافي: 202 + استعلام الحالة)
_refresh_state: Dict[str, Any] = {
    "running": False,
    "phase": "idle",  # idle | fetching | inserting
    "total_fetched": 0,
    "inserted_so_far": 0,
    "skipped": 0,
    "error": None,
    "started_at": None,
    "finished_at": None,
}
_refresh_lock = threading.Lock()


# حفظ كل N مستند في DB لضمان وصول المستندات الجديدة حتى عند تعطل السيرفر أو إيقافه
_REFRESH_COMMIT_BATCH = 20


def _run_refresh_job(state: Dict[str, Any], current_user: dict) -> None:
    """
    تشغيل التحديث (جلب + إدراج) وتحديث state للمتابعة.
    يُستدعى من thread في الخلفية أو بشكل متزامن عند wait=1.
    يتم الحفظ في DB كل _REFRESH_COMMIT_BATCH مستند لضمان وصول المستندات الجديدة.
    """
    from datetime import datetime
    try:
        with _refresh_lock:
            state["phase"] = "fetching"
            state["error"] = None
        engine = get_database_engine(settings.DATABASE_URL)
        Session = get_session_factory(engine)
        session = Session()
        try:
            from core.ai import AIError, get_ai_cfg
            from core.ai.guard import get_ai_guard
            from core.ai.location_extractor import extract_locations_ai
            from core.entities.entity_extraction_service import extract_mentions
            from core.ingestion.unified_manager import UnifiedIngestionManager
            from configs.rss_countries import get_countries_for_source
            from urllib.parse import urlparse

            def _domain_from_url(url: str) -> str:
                if not url or not url.strip():
                    return ""
                try:
                    host = (urlparse(url.strip()).netloc or "").lower()
                    return host[4:] if host.startswith("www.") else host
                except Exception:
                    return ""

            unified_manager = UnifiedIngestionManager()
            documents = unified_manager.fetch_all(
                rss_urls=settings.RSS_SOURCES if settings.RSS_SOURCES else [],
                limit_per_source=getattr(settings, "RSS_LIMIT_PER_SOURCE", 50),
                hours_back=getattr(settings, "RSS_HOURS_BACK", 72),
            )
            total_fetched = len(documents) if documents else 0
            with _refresh_lock:
                state["total_fetched"] = total_fetched
                state["phase"] = "inserting"
            if not documents:
                logger.warning("🔄 Refresh: لم يُجلب أي مستند.")
                with _refresh_lock:
                    state["running"] = False
                    state["finished_at"] = datetime.utcnow().isoformat()
                return

            # خريطة نطاق المصدر -> (rss_url, source_info) لربط المستندات بجدول sources
            feed_domain_map = {}
            for rss_url in (settings.RSS_SOURCES or []):
                domain = _domain_from_url(rss_url)
                if domain:
                    feed_domain_map[domain] = {"rss_url": rss_url, "source_info": get_source_info(rss_url)}
            source_manager = SourceManager()

            inserted = 0
            existing_urls = {url for (url,) in session.query(Document.source_url).all() if url}
            ai_loc_calls = 0
            ai_loc_max = int(getattr(settings, "AI_LOCATION_MAX_PER_REFRESH", 12))
            PREVIEW_LENGTH = 600

            for doc in documents:
                if doc.source_url and doc.source_url in existing_urls:
                    continue
                content_hash = doc.metadata.get("content_hash") if doc.metadata else None
                content_preview = None
                if doc.content:
                    content_preview = (doc.content[:PREVIEW_LENGTH] + "...") if len(doc.content) > PREVIEW_LENGTH else doc.content
                meta_data = doc.metadata.copy() if doc.metadata else {}
                meta_data["content_preview"] = content_preview
                # ربط المستند بالمصدر (جدول sources) حسب نطاق source_url
                doc_domain = _domain_from_url(doc.source_url or "")
                feed_info = feed_domain_map.get(doc_domain) if doc_domain else None
                source_info = (feed_info or {}).get("source_info") or {}
                rss_url = (feed_info or {}).get("rss_url")
                countries = get_countries_for_source(rss_url) if rss_url else []
                db_source_id = None
                if rss_url and source_info:
                    try:
                        ns = source_manager.get_or_create_source(
                            name=source_info.get("name") or doc.source or "RSS",
                            url=rss_url,
                            source_type=SourceType.RSS,
                            source_tag=SourceTag.MEDIA,
                            trust_score=0.5,
                            language=source_info.get("language") or "ar",
                        )
                        db_source_id = getattr(ns, "id", None)
                    except Exception as e:
                        logger.debug("ربط المستند بالمصدر: %s", e)
                if countries:
                    meta_data["countries"] = countries
                    meta_data["geographic_locations"] = countries
                if source_info:
                    meta_data["source_language"] = source_info.get("language", "unknown")
                    meta_data["source_region"] = source_info.get("region", "Unknown")
                    meta_data["source_category"] = source_info.get("category", "Unknown")
                    meta_data["source_name"] = source_info.get("name", "Unknown")
                if "entities" not in meta_data:
                    meta_data["entities"] = []
                try:
                    if not meta_data.get("entities"):
                        mentions = extract_mentions((doc.title or "") + "\n" + (doc.content or ""), max_mentions=80)
                        locs = []
                        seen = set()
                        for m in mentions:
                            if getattr(m, "entity_type", None) != "location":
                                continue
                            name = (m.canonical_name or "").strip()
                            if not name or name in seen:
                                continue
                            seen.add(name)
                            locs.append({"text": name, "label": "LOCATION"})
                            if len(locs) >= 8:
                                break
                        if locs:
                            meta_data["entities"] = locs
                            meta_data["location_extraction"] = "deterministic_v1"
                except Exception:
                    pass
                try:
                    if (not meta_data.get("entities")) and (ai_loc_calls < ai_loc_max):
                        guard = get_ai_guard()
                        user_id = current_user.get("sub") if isinstance(current_user, dict) else None
                        allowed, _ = guard.check_budget(user_id=user_id, task="doc_location_extract")
                        if allowed:
                            cfg = get_ai_cfg(settings)
                            snippet = (doc.content or "")[:1400]
                            out = extract_locations_ai(cfg, title=doc.title or "", text=snippet, language=doc.language or "ar", timeout_s=min(int(getattr(settings, "AI_TIMEOUT", 60)), 90))
                            locs_ai = [{"text": (loc.name or "").strip(), "label": "LOCATION", "confidence": float(loc.confidence or 0.6)} for loc in (out.locations or [])[:5] if (loc.name or "").strip()]
                            if locs_ai:
                                meta_data["entities"] = locs_ai
                                meta_data["location_extraction"] = "ai_v1"
                            ai_loc_calls += 1
                            guard.record_usage(user_id=user_id, endpoint="/documents/refresh", operation="location_extract", task="doc_location_extract", model=cfg.model, provider=cfg.provider, success=True)
                except Exception:
                    pass
                now_utc = datetime.utcnow()
                db_doc = Document(
                    title=doc.title or "",
                    content=doc.content or "",
                    source=doc.source or "RSS",
                    source_id=db_source_id,
                    source_url=doc.source_url or "",
                    content_hash=content_hash,
                    published_at=doc.published_at or now_utc,
                    collected_at=now_utc,
                    language=doc.language or "ar",
                    meta_data=meta_data,
                    visibility="public",
                )
                session.add(db_doc)
                inserted += 1
                if doc.source_url:
                    existing_urls.add(doc.source_url)
                # حفظ دوري في DB لضمان وصول المستندات الجديدة حتى عند تعطل/إيقاف السيرفر
                if inserted % _REFRESH_COMMIT_BATCH == 0:
                    session.commit()
                    with _refresh_lock:
                        state["inserted_so_far"] = inserted

            session.commit()
            skipped = total_fetched - inserted
            logger.info("🔄 انتهى التحديث: مجلوب=%d، مُدرج=%d، متخطى=%d", total_fetched, inserted, skipped)
            with _refresh_lock:
                state["running"] = False
                state["finished_at"] = datetime.utcnow().isoformat()
                state["inserted_so_far"] = inserted
                state["skipped"] = skipped
        finally:
            session.close()
    except Exception as e:
        logger.exception("🔄 Refresh job failed")
        with _refresh_lock:
            state["running"] = False
            state["error"] = str(e)
            state["finished_at"] = datetime.utcnow().isoformat()


def _get_documents_impl(
    request: Request,  # ⚠️ إجباري للـ Rate Limiting
    response: Response,
    current_user: dict = Depends(get_current_user),
    limit: int = Query(10, ge=1, le=100),
    offset: int = Query(0, ge=0),
    source: Optional[str] = None,
    category: Optional[str] = None,
    search: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    sort: Optional[str] = Query("newest", pattern="^(newest|oldest|title|collected_newest)$"),
    language: Optional[str] = None,
):
    """
    جلب المستندات مع دعم البحث المتقدم
    
    Args:
        limit, offset, source, category, search, date_from, date_to, sort: كما هو.
        language: تصفية حسب لغة المستند (ar, en, fr, es, tr).
        
    Returns:
        كائن يحتوي على قائمة المستندات وعدد النتائج الإجمالي
    """
    try:
        from datetime import datetime
        from sqlalchemy import or_, func
        
        engine = get_database_engine(settings.DATABASE_URL)
        Session = get_session_factory(engine)
        session = Session()

        try:
            query = session.query(Document)
            
            # تصفية حسب المصدر
            if source:
                query = query.filter(Document.source == source)
            
            # تصفية حسب اللغة
            if language and language.strip():
                query = query.filter(Document.language == language.strip().lower())
            
            # تصفية حسب الفئة (من خلال Classification و Category)
            if category:
                # البحث عن Category بالكود أولاً
                category_obj = session.query(Category).filter(Category.code == category).first()
                if category_obj:
                    query = query.join(Classification).filter(Classification.primary_category_id == category_obj.id)
            
            # البحث في العنوان والمحتوى
            if search:
                sf = _search_filter(search, Document, or_)
                if sf is not None:
                    query = query.filter(sf)
            
            # تصفية حسب التاريخ (مع validation)
            if date_from:
                try:
                    date_from_obj = datetime.fromisoformat(date_from.replace('Z', '+00:00'))
                    query = query.filter(Document.published_at >= date_from_obj)
                except ValueError as e:
                    raise HTTPException(
                        status_code=400,
                        detail=f"تاريخ البداية غير صالح: {date_from}. يجب أن يكون بصيغة ISO (مثال: 2026-01-27T00:00:00)"
                    )
            
            if date_to:
                try:
                    date_to_obj = datetime.fromisoformat(date_to.replace('Z', '+00:00'))
                    query = query.filter(Document.published_at <= date_to_obj)
                except ValueError as e:
                    raise HTTPException(
                        status_code=400,
                        detail=f"تاريخ النهاية غير صالح: {date_to}. يجب أن يكون بصيغة ISO (مثال: 2026-01-27T23:59:59)"
                    )
            
            # حساب العدد الإجمالي قبل التصفية
            total_count = query.count()
            
            # الترتيب
            if sort == "oldest":
                query = query.order_by(Document.published_at.asc())
            elif sort == "title":
                query = query.order_by(Document.title.asc())
            elif sort == "collected_newest":
                query = query.order_by(Document.collected_at.desc(), Document.id.desc())
            else:  # newest - حسب published_at
                query = query.order_by(Document.published_at.desc())
            
            # التصفح
            documents = query.offset(offset).limit(limit).all()

            # إعادة ترتيب دلالي عند تفعيل AI_SEARCH_SEMANTIC ووجود استعلام بحث
            if search and getattr(settings, "AI_SEARCH_SEMANTIC", False) and documents:
                try:
                    from core.ai.search_utils import semantic_rerank_with_stored
                    doc_ids = [d.id for d in documents]
                    id_to_doc = {d.id: d for d in documents}
                    def get_text(doc_id):
                        d = id_to_doc.get(doc_id)
                        if not d:
                            return ("", "")
                        return (d.title or "", (d.content or "")[:1500])
                    ordered_ids = semantic_rerank_with_stored(
                        session, search.strip(), doc_ids,
                        get_document_text=get_text,
                        top_k=len(doc_ids),
                    )
                    documents = [id_to_doc[oid] for oid in ordered_ids if oid in id_to_doc]
                except Exception:
                    pass

            # إعداد Preview (محسوب مرة واحدة - ليس runtime)
            PREVIEW_LENGTH = 600
            
            # استخدام content_preview من meta_data إذا كان محفوظاً (computed field)
            # أو حسابها مرة واحدة
            result_docs = []
            for doc in documents:
                # محاولة جلب preview من meta_data (إذا كان محفوظاً)
                content_preview = None
                if doc.meta_data and isinstance(doc.meta_data, dict):
                    content_preview = doc.meta_data.get('content_preview')
                
                # إذا لم يكن محفوظاً، نحسبه (ولكن لا نحفظه هنا - سيتم في ingestion)
                if not content_preview and doc.content:
                    content_preview = (
                        doc.content[:PREVIEW_LENGTH] + "..." 
                        if len(doc.content) > PREVIEW_LENGTH 
                        else doc.content
                    )
                
                # حساب word_count (تحسين تحليلي)
                word_count = 0
                if doc.content:
                    # حساب بسيط للكلمات (يفصل على المسافات)
                    words = doc.content.strip().split()
                    word_count = len(words) if words else 0
                
                # استخراج extraction_method من meta_data
                extraction_method = None
                meta_data_dict = None
                if doc.meta_data and isinstance(doc.meta_data, dict):
                    extraction_method = doc.meta_data.get('extraction_method', 'rss')
                    # إرجاع meta_data (أو نسخة محدودة)
                    meta_data_dict = doc.meta_data
                
                result_docs.append(
                    DocumentResponse(
                        id=doc.id,
                        title=doc.title,
                        content=None,  # لا نرسل content الكامل في القائمة
                        content_preview=content_preview,  # نص فقط - آمن من XSS
                        content_length=len(doc.content) if doc.content else 0,
                        word_count=word_count,  # عدد الكلمات
                        source=doc.source,
                        source_url=doc.source_url,
                        published_at=doc.published_at.isoformat() if doc.published_at else None,
                        collected_at=doc.collected_at.isoformat() if doc.collected_at else None,
                        language=doc.language,
                        extraction_method=extraction_method,  # طريقة الاستخراج
                        meta_data=meta_data_dict,  # معلومات إضافية
                        quality_score=getattr(doc, "quality_score", None),
                        extraction_confidence=getattr(doc, "extraction_confidence", None),
                    )
                )
            
            return {
                "documents": result_docs,
                "total_count": total_count,
                "limit": limit,
                "offset": offset
            }
        finally:
            session.close()

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"خطأ: {str(e)}")


def _apply_document_filters(
    session: Session,
    query,
    source: Optional[str] = None,
    category: Optional[str] = None,
    search: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
):
    """تطبيق الفلاتر المشتركة على Query المستندات."""
    from datetime import datetime
    from sqlalchemy import or_

    if source:
        query = query.filter(Document.source == source)

    if category:
        category_obj = session.query(Category).filter(Category.code == category).first()
        if category_obj:
            query = query.join(Classification).filter(Classification.primary_category_id == category_obj.id)

    if search:
        sf = _search_filter(search, Document, or_)
        if sf is not None:
            query = query.filter(sf)

    if date_from:
        try:
            date_from_obj = datetime.fromisoformat(date_from.replace('Z', '+00:00'))
            query = query.filter(Document.published_at >= date_from_obj)
        except ValueError:
            raise HTTPException(
                status_code=400,
                detail=f"تاريخ البداية غير صالح: {date_from}. يجب أن يكون بصيغة ISO"
            )

    if date_to:
        try:
            date_to_obj = datetime.fromisoformat(date_to.replace('Z', '+00:00'))
            query = query.filter(Document.published_at <= date_to_obj)
        except ValueError:
            raise HTTPException(
                status_code=400,
                detail=f"تاريخ النهاية غير صالح: {date_to}. يجب أن يكون بصيغة ISO"
            )

    return query


# API Versioning: v1 endpoint
@router_v1.get("/")
@limiter.limit("30/minute")
async def get_documents_v1(
    request: Request,
    response: Response,
    current_user: dict = Depends(get_current_user),
    limit: int = Query(10, ge=1, le=100),
    offset: int = Query(0, ge=0),
    source: Optional[str] = None,
    category: Optional[str] = None,
    search: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    sort: Optional[str] = Query("newest", pattern="^(newest|oldest|title|collected_newest)$"),
    language: Optional[str] = None,
):
    """API v1: جلب المستندات"""
    return _get_documents_impl(
        request, response, current_user, limit, offset, source, category, search, date_from, date_to, sort, language
    )


# Legacy endpoint (backward compatibility)
@router.get("/")
@limiter.limit("30/minute")  # RATE LIMIT محسّن (من 5 إلى 30)
async def get_documents(
    request: Request,
    response: Response,
    current_user: dict = Depends(get_current_user),
    limit: int = Query(10, ge=1, le=100),
    offset: int = Query(0, ge=0),
    source: Optional[str] = None,
    category: Optional[str] = None,
    search: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    sort: Optional[str] = Query("newest", pattern="^(newest|oldest|title|collected_newest)$"),
    language: Optional[str] = None,
):
    """Legacy API: جلب المستندات (يستخدم نفس المنطق)"""
    return _get_documents_impl(
        request, response, current_user, limit, offset, source, category, search, date_from, date_to, sort, language
    )


@router.get("/refresh/status")
@limiter.limit("30/minute")
async def refresh_status(
    request: Request,
    response: Response,
    current_user: dict = Depends(get_current_user),
):
    """
    حالة مهمة التحديث في الخلفية.
    يُستخدم بعد استلام 202 من POST /documents/refresh للمتابعة.
    """
    with _refresh_lock:
        out = {
            "running": _refresh_state["running"],
            "phase": _refresh_state["phase"],
            "total_fetched": _refresh_state["total_fetched"],
            "inserted_so_far": _refresh_state["inserted_so_far"],
            "skipped": _refresh_state["skipped"],
            "error": _refresh_state["error"],
            "started_at": _refresh_state["started_at"],
            "finished_at": _refresh_state["finished_at"],
        }
    return out


@router.post("/refresh")
@limiter.limit("2/minute")
async def refresh_documents(
    request: Request,
    response: Response,
    current_user: dict = Depends(get_current_user),
    wait: bool = Query(False, description="انتظار انتهاء التحديث وإرجاع 200 (توافق مع العميل القديم)"),
):
    """
    جلب أخبار جديدة من RSS. الافتراضي: بدء التحديث في الخلفية وإرجاع 202.
    استخدم ?wait=1 للانتظار حتى النهاية وإرجاع 200 + RefreshResponse.
    """
    try:
        num_sources = len(settings.RSS_SOURCES or [])
        logger.info("🔄 طلب تحديث المستندات (مصادر RSS: %d, wait=%s)...", num_sources, wait)

        if wait:
            # وضع متزامن: انتظار حتى النهاية ثم 200
            import anyio
            with _refresh_lock:
                _refresh_state["running"] = True
                _refresh_state["phase"] = "fetching"
                _refresh_state["error"] = None
                _refresh_state["started_at"] = datetime.utcnow().isoformat()
            try:
                await anyio.to_thread.run_sync(_run_refresh_job, _refresh_state, current_user)
            finally:
                with _refresh_lock:
                    _refresh_state["running"] = False
            err = _refresh_state.get("error")
            if err:
                raise HTTPException(status_code=500, detail=f"خطأ في جلب الأخبار: {err}")
            return RefreshResponse(
                fetched=_refresh_state.get("inserted_so_far", 0),
                total_fetched=_refresh_state.get("total_fetched", 0),
                sources=settings.RSS_SOURCES if settings.RSS_SOURCES else [],
                skipped_duplicate=_refresh_state.get("skipped"),
            )

        # وضع خلفية: 202
        with _refresh_lock:
            if _refresh_state["running"]:
                return JSONResponse(
                    status_code=202,
                    content={
                        "status": "running",
                        "message": "جاري التحديث في الخلفية",
                        "phase": _refresh_state["phase"],
                        "inserted_so_far": _refresh_state["inserted_so_far"],
                        "total_fetched": _refresh_state["total_fetched"],
                    },
                )
            _refresh_state["running"] = True
            _refresh_state["phase"] = "fetching"
            _refresh_state["error"] = None
            _refresh_state["started_at"] = datetime.utcnow().isoformat()
            _refresh_state["total_fetched"] = 0
            _refresh_state["inserted_so_far"] = 0
            _refresh_state["skipped"] = 0
            _refresh_state["finished_at"] = None

        loop = asyncio.get_event_loop()
        loop.run_in_executor(None, lambda: _run_refresh_job(_refresh_state, current_user))

        return JSONResponse(
            status_code=202,
            content={
                "status": "started",
                "message": "بدء التحديث في الخلفية. استخدم GET /documents/refresh/status لمتابعة الحالة.",
            },
        )
    except HTTPException:
        raise
    except Exception as e:
        with _refresh_lock:
            _refresh_state["running"] = False
            _refresh_state["error"] = str(e)
        raise HTTPException(status_code=500, detail=f"خطأ في جلب الأخبار: {str(e)}")


@router.post("/enrich/locations")
# Heavy operation: allow a few runs per minute to reduce accidental 429s from UI clicks.
@limiter.limit("3/minute")
async def enrich_document_locations(
    request: Request,
    response: Response,
    limit: int = Query(60, ge=10, le=300),
    current_user: dict = Depends(get_current_user),
):
    """
    تحسين دقة المواقع للمستندات الموجودة (بدون إعادة جلب RSS).

    - يملأ meta_data["entities"] بـ LOCATION entities عندما تكون مفقودة.
    - يستخدم استخراج حتمي سريع أولاً، ثم AI بشكل محدود.
    """
    try:
        import anyio
        from datetime import datetime

        def _do_enrich_sync() -> Dict[str, int]:
            from core.ai import AIError, get_ai_cfg
            from core.ai.guard import get_ai_guard
            from core.ai.location_extractor import extract_locations_ai
            from core.entities.entity_extraction_service import extract_mentions

            engine = get_database_engine(settings.DATABASE_URL)
            Session = get_session_factory(engine)
            session = Session()
            try:
                docs = (
                    session.query(Document)
                    .order_by(Document.published_at.desc())
                    .limit(int(limit))
                    .all()
                )

                updated = 0
                ai_used = 0
                ai_max = int(getattr(settings, "AI_LOCATION_MAX_PER_REFRESH", 12))
                guard = get_ai_guard()
                user_id = current_user.get("sub") if isinstance(current_user, dict) else None
                cfg = get_ai_cfg(settings)

                for d in docs:
                    md = d.meta_data if isinstance(d.meta_data, dict) else {}
                    if not isinstance(md, dict):
                        md = {}
                    md = dict(md)

                    ents = md.get("entities")
                    if isinstance(ents, list) and ents:
                        continue

                    # deterministic
                    locs = []
                    seen = set()
                    try:
                        mentions = extract_mentions((d.title or "") + "\n" + (d.content or ""), max_mentions=80)
                        for m in mentions:
                            if getattr(m, "entity_type", None) != "location":
                                continue
                            name = (m.canonical_name or "").strip()
                            if not name or name in seen:
                                continue
                            seen.add(name)
                            locs.append({"text": name, "label": "LOCATION"})
                            if len(locs) >= 8:
                                break
                    except Exception:
                        locs = []

                    if not locs and ai_used < ai_max:
                        allowed, _ = guard.check_budget(user_id=user_id, task="doc_location_extract")
                        if allowed:
                            try:
                                snippet = (d.content or "")
                                if len(snippet) > 1400:
                                    snippet = snippet[:1400]
                                out = extract_locations_ai(
                                    cfg,
                                    title=d.title or "",
                                    text=snippet,
                                    language=d.language or "ar",
                                    timeout_s=min(int(getattr(settings, "AI_TIMEOUT", 60)), 90),
                                )
                                locs_ai = []
                                seen2 = set()
                                for loc in (out.locations or [])[:5]:
                                    nm = (loc.name or "").strip()
                                    if not nm or nm in seen2:
                                        continue
                                    seen2.add(nm)
                                    locs_ai.append({"text": nm, "label": "LOCATION", "confidence": float(loc.confidence or 0.6)})
                                if locs_ai:
                                    locs = locs_ai
                                    md["location_extraction"] = "ai_v1"
                                ai_used += 1
                            except AIError:
                                ai_used += 1

                    if locs:
                        md["entities"] = locs
                        if "location_extraction" not in md:
                            md["location_extraction"] = "deterministic_v1"
                        d.meta_data = md
                        updated += 1

                session.commit()
                return {"updated": updated, "ai_calls": ai_used, "scanned": len(docs)}
            finally:
                session.close()

        stats = await anyio.to_thread.run_sync(_do_enrich_sync)
        return stats
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"خطأ في تحسين المواقع: {str(e)}")


@router.get("/stats")
@limiter.limit("10/minute")  # مثال limit مختلف
async def get_stats(
    request: Request,
    response: Response
):
    """إحصائيات المستندات مع KPIs للـ 24 ساعة الأخيرة"""
    try:
        from datetime import datetime, timedelta
        
        engine = get_database_engine(settings.DATABASE_URL)
        Session = get_session_factory(engine)
        session = Session()

        try:
            # إحصائيات عامة
            total_docs = session.query(Document).count()
            total_categories = session.query(Category).count()
            
            # إحصائيات آخر 24 ساعة و 7 أيام (استخدام UTC لاتساق مع collected_at عند الإدراج)
            now_utc = datetime.utcnow()
            last_24h = now_utc - timedelta(hours=24)
            last_7d = now_utc - timedelta(days=7)
            docs_24h = session.query(Document).filter(
                Document.collected_at >= last_24h
            ).count()
            docs_7d = session.query(Document).filter(
                Document.collected_at >= last_7d
            ).count()
            
            # عدد المصادر النشطة (التي نشرت خلال 24 ساعة)
            active_sources_24h = session.query(Document.source).filter(
                Document.collected_at >= last_24h
            ).distinct().count()
            
            # إحصائيات حسب المصدر
            sources = session.query(Document.source).distinct().all()
            source_stats = {}
            for (source,) in sources:
                if source:
                    source_stats[source] = session.query(Document).filter(Document.source == source).count()
            
            # عدد الأحداث خلال 24 ساعة (من خلال Event clustering)
            events_24h = 0
            try:
                from core.events import EventClustering
                recent_docs = session.query(Document).filter(
                    Document.collected_at >= last_24h
                ).limit(50).all()
                
                if recent_docs:
                    from core.storage.models import Document as DocModel
                    doc_models = [
                        DocModel(
                            id=doc.id,
                            title=doc.title,
                            content=doc.content,
                            source=doc.source,
                            source_url=doc.source_url,
                            published_at=doc.published_at,
                            language=doc.language
                        )
                        for doc in recent_docs
                    ]
                    clustering = EventClustering(similarity_threshold=0.6)
                    events = clustering.cluster_documents(doc_models)
                    events_24h = len(events)
            except Exception:
                pass  # إذا فشل clustering، نترك القيمة 0
            
            # عدد التنبيهات النشطة (من خلال Anomaly Detection)
            active_anomalies = 0
            try:
                from core.events.early_warning import get_early_warning_system
                recent_docs_for_anomalies = session.query(Document).order_by(
                    Document.collected_at.desc()
                ).limit(100).all()
                
                if recent_docs_for_anomalies:
                    from core.storage.models import Document as DocModel
                    doc_models = [
                        DocModel(
                            id=doc.id,
                            title=doc.title,
                            content=doc.content,
                            source=doc.source,
                            source_url=doc.source_url,
                            published_at=doc.published_at,
                            language=doc.language
                        )
                        for doc in recent_docs_for_anomalies
                    ]
                    warning_system = get_early_warning_system()
                    documents_dict = [
                        {
                            'id': doc.id,
                            'published_at': doc.published_at,
                            'source': doc.source,
                            'is_duplicate': False
                        }
                        for doc in doc_models
                    ]
                    alerts = warning_system.detect_patterns(
                        events=[],
                        documents=documents_dict,
                        dedup_aware=True
                    )
                    anomalies = [
                        {
                            "type": alert.alert_type,
                            "message": alert.message,
                            "severity": alert.level.value.upper() if hasattr(alert.level, 'value') else str(alert.level),
                            "explanation": alert.explanation
                        }
                        for alert in alerts
                    ]
                    active_anomalies = len(anomalies) if anomalies else 0
            except Exception:
                pass  # إذا فشل detection، نترك القيمة 0
            
            return {
                "total_documents": total_docs,
                "total_categories": total_categories,
                "by_source": source_stats,
                "kpis": {
                    "documents_24h": docs_24h,
                    "documents_7d": docs_7d,
                    "active_sources_24h": active_sources_24h,
                    "events_24h": events_24h,
                    "active_anomalies": active_anomalies
                }
            }
        finally:
            session.close()

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"خطأ في جلب الإحصائيات: {str(e)}")


@router.get("/categories")
async def get_categories():
    """جلب قائمة الفئات المتاحة"""
    try:
        from core.nlp.labels import CLASSIFICATION_CATEGORIES
        
        categories = []
        for code, info in CLASSIFICATION_CATEGORIES.items():
            categories.append({
                "code": code,
                "name": info["name"],
                "description": info.get("description", "")
            })
        
        return {"categories": categories}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"خطأ: {str(e)}")


@router_v1.get("/{document_id}/suggest-events")
@limiter.limit("20/minute")
async def suggest_events_for_document_v1(
    document_id: str,
    request: Request,
    response: Response,
    current_user: dict = Depends(get_current_user),
    limit: int = Query(5, ge=1, le=10)
):
    """اقتراح أحداث مشابهة لمستند (نطاق زمني + تشابه كلمات)."""
    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()

    try:
        document = session.query(Document).filter(Document.id == document_id).first()
        if not document:
            raise HTTPException(status_code=404, detail="المستند غير موجود")

        suggestions = suggest_events_for_document(session, document, limit=limit)
        return {
            "document_id": document_id,
            "suggestions": suggestions
        }
    finally:
        session.close()


@router.get("/charts-data")
async def get_charts_data(
    source: Optional[str] = None,
    category: Optional[str] = None,
    search: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None
):
    """
    جلب بيانات الرسوم البيانية (الاتجاه الزمني + توزيع الفئات)
    
    Args:
        source: تصفية حسب المصدر
        category: تصفية حسب الفئة
        search: البحث في العنوان والمحتوى
        date_from: تاريخ البداية (ISO format)
        date_to: تاريخ النهاية (ISO format)
        
    Returns:
        بيانات الرسوم البيانية
    """
    try:
        from datetime import datetime
        from sqlalchemy import or_, func, Date
        from collections import defaultdict
        
        engine = get_database_engine(settings.DATABASE_URL)
        Session = get_session_factory(engine)
        session = Session()

        try:
            query = session.query(Document)
            
            # تطبيق نفس الفلاتر المستخدمة في البحث
            if source:
                query = query.filter(Document.source == source)
            
            if category:
                category_obj = session.query(Category).filter(Category.code == category).first()
                if category_obj:
                    query = query.join(Classification).filter(Classification.primary_category_id == category_obj.id)
            
            if search:
                sf = _search_filter(search, Document, or_)
                if sf is not None:
                    query = query.filter(sf)
            
            if date_from:
                try:
                    date_from_obj = datetime.fromisoformat(date_from.replace('Z', '+00:00'))
                    query = query.filter(Document.published_at >= date_from_obj)
                except ValueError:
                    pass
            
            if date_to:
                try:
                    date_to_obj = datetime.fromisoformat(date_to.replace('Z', '+00:00'))
                    query = query.filter(Document.published_at <= date_to_obj)
                except ValueError:
                    pass
            
            # جلب جميع المستندات المطابقة (بدون pagination)
            documents = query.all()
            
            # تجميع البيانات للاتجاه الزمني (حسب اليوم)
            timeline_data = defaultdict(int)
            for doc in documents:
                date_key = doc.published_at.date().isoformat()
                timeline_data[date_key] += 1
            
            # ترتيب التواريخ
            timeline_sorted = sorted(timeline_data.items())
            timeline_labels = [item[0] for item in timeline_sorted]
            timeline_counts = [item[1] for item in timeline_sorted]
            
            # تجميع البيانات لتوزيع الفئات
            categories_data = defaultdict(int)
            
            # جلب جميع الفئات
            all_categories = session.query(Category).all()
            category_map = {cat.id: cat for cat in all_categories}
            
            # جلب التصنيفات للمستندات المطابقة
            doc_ids = [doc.id for doc in documents]
            if doc_ids:
                classifications = session.query(Classification).filter(
                    Classification.document_id.in_(doc_ids)
                ).all()
                
                for classification in classifications:
                    category_obj = category_map.get(classification.primary_category_id)
                    if category_obj:
                        category_name = category_obj.name
                        categories_data[category_name] += 1
            
            # إذا لم توجد تصنيفات، نستخدم "غير محدد"
            if not categories_data and documents:
                categories_data["غير محدد"] = len(documents)
            
            # تحويل إلى قوائم
            category_labels = list(categories_data.keys())
            category_counts = list(categories_data.values())
            
            # إرجاع البيانات (حتى لو كانت فارغة)
            return {
                "timeline": {
                    "labels": timeline_labels if timeline_labels else [],
                    "data": timeline_counts if timeline_counts else []
                },
                "categories": {
                    "labels": category_labels if category_labels else [],
                    "data": category_counts if category_counts else []
                },
                "total_documents": len(documents)
            }
        finally:
            session.close()
            
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"خطأ: {str(e)}")


@router.get("/{document_id}")
@limiter.limit("20/minute")
async def get_document(
    request: Request,
    response: Response,
    document_id: str,
    current_user: dict = Depends(get_current_user)
):
    """جلب مستند محدد"""
    try:
        from core.auth.audit import log_audit_event
        from core.ingestion.content_extractor import extract_main_text
        from core.ingestion.text_cleaning import domain_from_url, clean_rt, clean_aljazeera, clean_sputnik_arabic, trim_before_title
        import requests
        from datetime import datetime
        import re

        def _looks_like_binary_text(text: str) -> bool:
            if not text:
                return False
            n = len(text)
            bad = 0
            for ch in text:
                o = ord(ch)
                if o == 0xFFFD:
                    bad += 1
                elif o < 32 and ch not in ("\n", "\r", "\t"):
                    bad += 1
            return bad >= 500 or (bad / max(1, n)) >= 0.02

        def _should_try_fulltext(text: str) -> bool:
            """Heuristic: RSS excerpts are usually short; try fulltext only when likely incomplete."""
            if not text:
                return True
            t = text.strip()
            if len(t) < 450:
                return True
            # Many RSS excerpts are 1-3 short paragraphs; treat very low word count as incomplete.
            if len(t.split()) < 90:
                return True
            return False

        def _detect_language_simple(text: str, current: str | None) -> str | None:
            """
            Heuristic language detection (AR/EN) without external deps.
            - Returns 'ar' or 'en' when confident, else returns current as-is.
            """
            if not text:
                return current
            t = text
            # Remove URLs to avoid skew
            t = re.sub(r"https?://\S+", " ", t)
            arabic = len(re.findall(r"[\u0600-\u06FF]", t))
            latin = len(re.findall(r"[A-Za-z]", t))
            # require enough signal
            if arabic >= 40 and arabic >= (latin * 2):
                return "ar"
            if latin >= 60 and latin >= (arabic * 2):
                return "en"
            return current
        
        engine = get_database_engine(settings.DATABASE_URL)
        Session = get_session_factory(engine)
        session = Session()

        try:
            doc = session.query(Document).filter_by(id=document_id).first()

            if not doc:
                raise HTTPException(status_code=404, detail="المستند غير موجود")
            
            # Audit Log: من فتح المستند
            try:
                user_id = current_user.get('sub', 'unknown')
                log_audit_event(
                    user_id=user_id,
                    action="document.view",
                    resource_type="document",
                    resource_id=document_id,
                    details={"title": doc.title[:100]}
                )
            except Exception as e:
                import logging
                logging.warning(f"Failed to log audit event: {e}")

            # جلب الفئة من Classification
            category = None
            try:
                classification = session.query(Classification).filter(
                    Classification.document_id == doc.id
                ).first()
                if classification and classification.category:
                    category = classification.category.code if hasattr(classification.category, 'code') else str(classification.category)
            except Exception:
                pass
            
            # حساب word_count و content_length
            # تنظيف محتوى العرض: إزالة أي نص قبل العنوان (مثل Stories/مشاهدة/مشاركة...)
            display_content = doc.content or ""
            if display_content and doc.title:
                display_content = trim_before_title(display_content, doc.title)

            # محاولة جلب النص الكامل عند الحاجة (عندما يكون المحتوى مقتطف RSS غالباً)
            # الهدف: أن يعرض المودال النص الكامل قدر الإمكان.
            try:
                md = doc.meta_data if isinstance(doc.meta_data, dict) else {}
                extraction_method_md = md.get("extraction_method", "rss") if isinstance(md, dict) else "rss"
                if doc.source_url and extraction_method_md in ("rss", "", None) and _should_try_fulltext(display_content):
                    headers = {
                        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                        "Accept-Language": "ar,en-US;q=0.9,en;q=0.8",
                        "Accept-Encoding": "gzip, deflate",
                    }
                    r = requests.get(doc.source_url, headers=headers, timeout=20, allow_redirects=True)
                    if r.status_code == 200 and r.text:
                        extracted, _method = extract_main_text(r.text, url=doc.source_url)
                        if extracted and not _looks_like_binary_text(extracted):
                            extracted = extracted.strip()
                            # Prefer extracted only if it's materially better
                            if len(extracted) >= 500 and len(extracted) >= (len(display_content or "") + 200):
                                # قص أي شيء قبل العنوان إن وجد
                                try:
                                    if doc.title:
                                        probe = " ".join(doc.title.split())[:60]
                                        idx = extracted.find(probe)
                                        if idx > 0:
                                            extracted = extracted[idx:]
                                except Exception:
                                    pass
                                display_content = extracted
                                # Persist improvement to avoid repeated fetches
                                try:
                                    doc.content = extracted
                                    md2 = dict(md) if isinstance(md, dict) else {}
                                    md2["extraction_method"] = _method or "trafilatura"
                                    md2["fulltext_refreshed_at"] = datetime.now().isoformat()
                                    doc.meta_data = md2
                                    session.commit()
                                except Exception:
                                    session.rollback()
            except Exception:
                # لا نفشل الطلب بسبب محاولة تحسين النص
                pass

            # إذا كان المحتوى غير نصي/مضغوط (كما يحدث لبعض عناصر RSS)، حاول إصلاحه on-demand
            if _looks_like_binary_text(display_content) and doc.source_url:
                try:
                    headers = {
                        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                        "Accept-Language": "ar,en-US;q=0.9,en;q=0.8",
                        "Accept-Encoding": "gzip, deflate",
                    }
                    r = requests.get(doc.source_url, headers=headers, timeout=20, allow_redirects=True)
                    if r.status_code == 200 and r.text:
                        extracted, _method = extract_main_text(r.text, url=doc.source_url)
                        if extracted and not _looks_like_binary_text(extracted) and len(extracted) >= 200:
                            # قص أي شيء قبل العنوان إن وجد
                            try:
                                probe = " ".join(doc.title.split())[:60]
                                idx = extracted.find(probe)
                                if idx > 0:
                                    extracted = extracted[idx:]
                            except Exception:
                                pass
                            display_content = extracted
                except Exception:
                    # لا نفشل الطلب بسبب محاولة الإصلاح
                    pass

            # تنظيف boilerplate عند العرض (RT/Al Jazeera)
            if display_content and doc.source_url:
                dom = domain_from_url(doc.source_url)
                if dom and ("rtarabic" in dom or "rt.com" in dom):
                    display_content = clean_rt(display_content, title=doc.title)
                elif dom and "aljazeera" in dom:
                    display_content = clean_aljazeera(display_content, title=doc.title)
                elif dom and ("sarabic.ae" in dom or "sputniknews" in dom):
                    display_content = clean_sputnik_arabic(display_content, title=doc.title)

            # Fix misclassified language (e.g., English docs marked as AR)
            try:
                detected = _detect_language_simple(display_content, doc.language)
                if detected and detected != doc.language:
                    doc.language = detected
                    session.commit()
            except Exception:
                session.rollback()

            word_count = 0
            if display_content:
                words = display_content.strip().split()
                word_count = len(words) if words else 0
            
            # استخراج extraction_method من meta_data
            extraction_method = None
            meta_data_dict = None
            if doc.meta_data and isinstance(doc.meta_data, dict):
                extraction_method = doc.meta_data.get('extraction_method', 'rss')
                meta_data_dict = doc.meta_data

            return DocumentResponse(
                id=doc.id,
                title=doc.title,
                content=display_content,
                source=doc.source,
                source_url=doc.source_url,
                published_at=doc.published_at.isoformat(),
                collected_at=doc.collected_at.isoformat(),
                language=doc.language,
                category=category,
                content_length=len(display_content) if display_content else 0,
                word_count=word_count,
                extraction_method=extraction_method,
                meta_data=meta_data_dict
            )
        finally:
            session.close()

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"خطأ: {str(e)}")


class SummarizeDocumentRequest(BaseModel):
    document_id: str
    summary_type: str = "medium"  # short, medium, long
    # Input language (document language). Output language can be forced by settings.
    language: str = "ar"


class BulkSummarizeRequest(BaseModel):
    document_ids: List[str]
    summary_type: str = "medium"
    # Input language (document language). Output language can be forced by settings.
    language: str = "ar"


class DocumentExportQuery(BaseModel):
    search: Optional[str] = None
    source: Optional[str] = None
    category: Optional[str] = None
    date_from: Optional[str] = None
    date_to: Optional[str] = None
    sort: Optional[str] = "newest"


class DocumentExportRequest(BaseModel):
    query: Optional[DocumentExportQuery] = None
    document_ids: Optional[List[str]] = None
    format: str = "csv"
    include_content: bool = False


@router.post("/summarize")
@limiter.limit("5/minute")  # حد للتلخيص
async def summarize_document(
    request: Request,
    response: Response,
    body: SummarizeDocumentRequest,
    current_user: dict = Depends(get_current_user)  # JWT مطلوب
):
    """
    تلخيص مستند باستخدام AI (محمي بـ JWT)
    مع Caching: يتحقق من وجود Summary حديث قبل التوليد
    """
    try:
        from datetime import datetime, timedelta
        from core.storage.database import AISummary
        
        engine = get_database_engine(settings.DATABASE_URL)
        Session = get_session_factory(engine)
        session = Session()
        
        try:
            # جلب المستند من قاعدة البيانات
            document = session.query(Document).filter(Document.id == body.document_id).first()
            if not document:
                raise HTTPException(status_code=404, detail="المستند غير موجود")
            
            # ---------------------------------------
            # Full-text refresh (RSS excerpts problem)
            # ---------------------------------------
            # بعض المصادر تحفظ مقتطف RSS طويل لكنه غير كامل. لتحسين التلخيص،
            # نحاول جلب النص الكامل من source_url قبل التلخيص (بشكل محدود).
            try:
                from core.ingestion.content_extractor import extract_main_text
                import requests

                def _safe_parse_iso(s: str):
                    if not s:
                        return None
                    try:
                        # handle trailing Z
                        s2 = s.replace("Z", "+00:00")
                        return datetime.fromisoformat(s2)
                    except Exception:
                        return None

                md = document.meta_data if isinstance(document.meta_data, dict) else {}
                method = md.get("extraction_method", "rss") if isinstance(md, dict) else "rss"
                last = md.get("fulltext_refreshed_at") if isinstance(md, dict) else None
                last_dt = _safe_parse_iso(str(last)) if last else None
                too_recent = last_dt and (datetime.utcnow() - last_dt).total_seconds() < 6 * 3600

                if (
                    not too_recent
                    and method in ("rss", "", None)
                    and document.source_url
                    and isinstance(document.source_url, str)
                ):
                    current = (document.content or "").strip()
                    headers = {
                        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                        "Accept-Language": "ar,en-US;q=0.9,en;q=0.8",
                        "Accept-Encoding": "gzip, deflate",
                    }
                    r = requests.get(document.source_url, headers=headers, timeout=20, allow_redirects=True)
                    if r.status_code == 200 and r.text:
                        extracted, extracted_method = extract_main_text(r.text, url=document.source_url)
                        extracted = (extracted or "").strip()
                        # only accept if it's materially better (avoid replacing good content)
                        if extracted and len(extracted) >= 800 and len(extracted) >= (len(current) + 200):
                            document.content = extracted
                            md2 = dict(md) if isinstance(md, dict) else {}
                            md2["extraction_method"] = extracted_method or "trafilatura"
                            md2["fulltext_refreshed_at"] = datetime.utcnow().isoformat()
                            document.meta_data = md2
                            session.commit()
            except Exception:
                # best-effort only; do not block summarization
                session.rollback()

            # التحقق من وجود Summary حديث (Caching)
            # مع Invalidation: إذا تغير content_hash، نتجاهل Cache
            ai_service = get_ai_service()
            model_name = getattr(ai_service, 'model', 'default')

            # Output language policy: always prefer settings to ensure consistent UX
            output_language = getattr(settings, "AI_SUMMARY_OUTPUT_LANGUAGE", "ar") or "ar"
            force_output_language = bool(getattr(settings, "AI_SUMMARY_FORCE_OUTPUT_LANGUAGE", True))
            effective_language = output_language if force_output_language else (body.language or output_language)
            
            # حساب content_hash الحالي
            import hashlib
            current_content_hash = hashlib.sha256(
                (document.title + "\n" + (document.content or "")).encode('utf-8')
            ).hexdigest()[:16]
            
            # البحث عن Summary حديث (خلال آخر 24 ساعة)
            cache_cutoff = datetime.utcnow() - timedelta(hours=24)
            existing_summary = session.query(AISummary).filter(
                AISummary.source_type == "document",
                AISummary.source_id == body.document_id,
                AISummary.summary_type == body.summary_type,
                # Important: do not mix cached summaries across languages
                AISummary.language == effective_language,
                AISummary.created_at >= cache_cutoff
            ).order_by(AISummary.created_at.desc()).first()
            
            # Invalidation: إذا تغير content_hash، نتجاهل Cache
            if existing_summary:
                # التحقق من content_hash من meta_data
                summary_meta = existing_summary.meta_data if hasattr(existing_summary, 'meta_data') else {}
                cached_content_hash = summary_meta.get('content_hash') if isinstance(summary_meta, dict) else None
                cached_policy_version = summary_meta.get('policy_version') if isinstance(summary_meta, dict) else None
                
                # إذا كان content_hash مختلفاً، نتجاهل Cache
                if cached_content_hash and cached_content_hash != current_content_hash:
                    existing_summary = None  # Invalidate cache
                # إذا تغيّرت سياسة/قالب التلخيص، نعيد التوليد
                if existing_summary and cached_policy_version != getattr(settings, "AI_SUMMARY_POLICY_VERSION", "v2"):
                    existing_summary = None
            
            if existing_summary:
                # إرجاع Summary من Cache
                cached_text = existing_summary.summary or ""

                # Backward-compat: older cached rows stored the whole dict as a string.
                # We try to extract only the "summary" field and self-heal the cache.
                extracted = None
                try:
                    s = str(cached_text).strip()
                    if s.startswith("{") and "summary" in s:
                        # JSON first
                        import json as _json
                        try:
                            obj = _json.loads(s)
                            if isinstance(obj, dict) and obj.get("summary"):
                                extracted = str(obj.get("summary"))
                        except Exception:
                            # Python dict literal (single quotes)
                            import ast as _ast
                            obj = _ast.literal_eval(s)
                            if isinstance(obj, dict) and obj.get("summary"):
                                extracted = str(obj.get("summary"))
                except Exception:
                    extracted = None

                if extracted and extracted.strip():
                    extracted = extracted.strip()
                    if extracted != cached_text:
                        try:
                            existing_summary.summary = extracted
                            existing_summary.summary_length = len(extracted)
                            # keep other metadata as-is
                            session.commit()
                        except Exception:
                            session.rollback()
                    cached_text = extracted

                return {
                    "document_id": body.document_id,
                    "document_title": document.title,
                    "summary": cached_text,
                    "cached": True,
                    "cached_at": existing_summary.created_at.isoformat() if existing_summary.created_at else None,
                    "traceability": {
                        "model": existing_summary.meta_data.get('model', 'unknown') if isinstance(existing_summary.meta_data, dict) else 'unknown',
                        "prompt_name": existing_summary.meta_data.get('prompt_name') if isinstance(existing_summary.meta_data, dict) else None,
                        "input_length": existing_summary.original_length,
                        "timestamp": existing_summary.created_at.isoformat() if existing_summary.created_at else None
                    }
                }
            
            # تقطيع النص إذا كان طويلاً (max 12000 حرف)
            MAX_CHARS = 12000
            full_text = f"العنوان: {document.title}\n\nالمحتوى:\n{document.content}"
            
            if len(full_text) > MAX_CHARS:
                # تقطيع: نأخذ أول MAX_CHARS حرف
                full_text = full_text[:MAX_CHARS] + "\n\n[... تم تقطيع النص للاختصار ...]"
            
            # Audit Log: من طلب AI Summary
            try:
                from core.auth.audit import get_audit_logger
                audit_logger = get_audit_logger()
                user_id = current_user.get('sub', 'unknown')
                username = current_user.get('sub', 'unknown')
                audit_logger.log(
                    user_id=user_id,
                    username=username,
                    action="ai.summarize.request",
                    resource_type="document",
                    resource_id=body.document_id,
                    details={"summary_type": body.summary_type}
                )
            except Exception as e:
                import logging
                logging.warning(f"Failed to log audit event: {e}")
            
            # تلخيص النص باستخدام AI
            result = ai_service.summarize(
                text=full_text,
                source_type="document",
                source_id=body.document_id,
                max_length=300,
                # Force Arabic (or configured) output even if input is another language
                language=effective_language,
                input_language=body.language,
                output_language=effective_language,
                summary_type=body.summary_type
            )

            summary_text = result.get("summary") if isinstance(result, dict) else str(result)
            if summary_text is None:
                summary_text = ""
            summary_text = str(summary_text).strip()
            
            # حفظ Summary في Cache مع Traceability
            try:
                from core.storage.database import AISummary
                import time
                import hashlib
                
                # حساب content_hash
                content_hash = hashlib.sha256(
                    (document.title + "\n" + (document.content or "")).encode('utf-8')
                ).hexdigest()[:16]
                
                # جلب prompt info من ai_service
                prompt_name = getattr(ai_service, 'current_prompt_name', None)
                prompt_version = getattr(ai_service, 'current_prompt_version', None)
                
                new_summary = AISummary(
                    source_type="document",
                    source_id=body.document_id,
                    original_text=full_text[:1000],  # أول 1000 حرف
                    original_length=len(full_text),
                    summary=summary_text,
                    summary_length=len(summary_text),
                    summary_type=body.summary_type,
                    language=effective_language,
                    confidence=int(result.get("confidence", 80)) if isinstance(result, dict) else 80,
                    execution_time=float(result.get("execution_time", 0.0)) if isinstance(result, dict) else 0.0,
                    compression_ratio=len(summary_text) / len(full_text) if len(full_text) > 0 else 0.0,
                    fallback=bool(result.get("fallback", False)) if isinstance(result, dict) else False,
                    meta_data={
                        "content_hash": content_hash,
                        "policy_version": getattr(settings, "AI_SUMMARY_POLICY_VERSION", "v2"),
                        "model": getattr(settings, "AI_MODEL", None) or getattr(settings, "OLLAMA_MODEL", "default"),
                        "prompt_name": prompt_name,
                        "prompt_version": prompt_version,
                        "input_length": len(full_text),
                        "explanation": result.get("explanation") if isinstance(result, dict) else None,
                        "key_words": result.get("key_words") if isinstance(result, dict) else None,
                        "input_language": body.language,
                        "output_language": effective_language,
                    }
                )
                session.add(new_summary)
                session.commit()
            except Exception as e:
                # إذا فشل الحفظ، لا نوقف العملية
                session.rollback()
                import logging
                logging.warning(f"Failed to cache summary: {e}")
            
            return {
                "document_id": body.document_id,
                "document_title": document.title,
                "summary": summary_text,
                "cached": False,
                "traceability": {
                    "model": getattr(settings, "AI_MODEL", None) or getattr(settings, "OLLAMA_MODEL", "default"),
                    "prompt_name": prompt_name,
                    "input_length": len(full_text),
                    "timestamp": datetime.utcnow().isoformat()
                }
            }
            
        finally:
            session.close()
        
    except HTTPException:
        raise
    except RuntimeError as e:
        if "تم تجاوز الحد" in str(e):
            raise HTTPException(status_code=429, detail=str(e))
        raise HTTPException(status_code=503, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"خطأ في تلخيص المستند: {str(e)}")


@router_v1.post("/bulk/summarize")
@limiter.limit("10/minute")
async def bulk_summarize_documents(
    request: Request,
    response: Response,
    body: BulkSummarizeRequest,
    current_user: dict = Depends(get_current_user)
):
    """تلخيص مجموعة مستندات دفعة واحدة مع Cache لتقليل الضغط على AI."""
    from datetime import datetime, timedelta
    from core.storage.database import AISummary
    import hashlib

    if not body.document_ids:
        raise HTTPException(status_code=400, detail="document_ids مطلوبة")

    if len(body.document_ids) > 50:
        raise HTTPException(status_code=400, detail="الحد الأقصى 50 مستند لكل طلب")

    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()

    results = []
    cached_count = 0
    generated_count = 0

    try:
        ai_service = get_ai_service()
        model_name = getattr(ai_service, 'model', 'default')
        cache_cutoff = datetime.utcnow() - timedelta(hours=24)
        output_language = getattr(settings, "AI_SUMMARY_OUTPUT_LANGUAGE", "ar") or "ar"
        force_output_language = bool(getattr(settings, "AI_SUMMARY_FORCE_OUTPUT_LANGUAGE", True))
        effective_language = output_language if force_output_language else (body.language or output_language)

        for doc_id in body.document_ids:
            document = session.query(Document).filter(Document.id == doc_id).first()
            if not document:
                results.append({
                    "document_id": doc_id,
                    "status": "failed",
                    "error": "المستند غير موجود"
                })
                continue

            current_content_hash = hashlib.sha256(
                (document.title + "\n" + (document.content or "")).encode('utf-8')
            ).hexdigest()[:16]

            existing_summary = session.query(AISummary).filter(
                AISummary.source_type == "document",
                AISummary.source_id == doc_id,
                AISummary.summary_type == body.summary_type,
                AISummary.language == effective_language,
                AISummary.created_at >= cache_cutoff
            ).order_by(AISummary.created_at.desc()).first()

            if existing_summary:
                summary_meta = existing_summary.meta_data if hasattr(existing_summary, 'meta_data') else {}
                cached_content_hash = summary_meta.get('content_hash') if isinstance(summary_meta, dict) else None
                cached_policy_version = summary_meta.get('policy_version') if isinstance(summary_meta, dict) else None
                if cached_content_hash and cached_content_hash != current_content_hash:
                    existing_summary = None
                if existing_summary and cached_policy_version != getattr(settings, "AI_SUMMARY_POLICY_VERSION", "v2"):
                    existing_summary = None

            if existing_summary:
                cached_count += 1
                results.append({
                    "document_id": doc_id,
                    "status": "cached",
                    "error": None
                })
                continue

            full_text = f"العنوان: {document.title}\n\nالمحتوى:\n{document.content}"
            if len(full_text) > 12000:
                full_text = full_text[:12000] + "\n\n[... تم تقطيع النص للاختصار ...]"

            try:
                result = ai_service.summarize(
                    text=full_text,
                    source_type="document",
                    source_id=doc_id,
                    max_length=300,
                    language=effective_language,
                    input_language=body.language,
                    output_language=effective_language,
                    summary_type=body.summary_type
                )

                prompt_name = getattr(ai_service, 'current_prompt_name', None)
                prompt_version = getattr(ai_service, 'current_prompt_version', None)
                summary_text = result.get("summary") if isinstance(result, dict) else str(result)

                new_summary = AISummary(
                    source_type="document",
                    source_id=doc_id,
                    original_text=full_text[:1000],
                    original_length=len(full_text),
                    summary=summary_text,
                    summary_length=len(summary_text),
                    summary_type=body.summary_type,
                    language=effective_language,
                    confidence=80,
                    execution_time=result.get("execution_time", 0.0) if isinstance(result, dict) else 0.0,
                    compression_ratio=len(summary_text) / len(full_text) if len(full_text) > 0 else 0.0,
                    fallback=False,
                    meta_data={
                        "content_hash": current_content_hash,
                        "policy_version": getattr(settings, "AI_SUMMARY_POLICY_VERSION", "v2"),
                        "model": model_name,
                        "prompt_name": prompt_name,
                        "prompt_version": prompt_version,
                        "input_length": len(full_text),
                        "input_language": body.language,
                        "output_language": effective_language,
                    }
                )
                session.add(new_summary)
                session.commit()
                generated_count += 1
                results.append({
                    "document_id": doc_id,
                    "status": "generated",
                    "error": None
                })
            except RuntimeError as e:
                session.rollback()
                results.append({
                    "document_id": doc_id,
                    "status": "failed",
                    "error": str(e)
                })
            except Exception as e:
                session.rollback()
                results.append({
                    "document_id": doc_id,
                    "status": "failed",
                    "error": str(e)
                })

        return {
            "requested": len(body.document_ids),
            "generated": generated_count,
            "cached": cached_count,
            "results": results
        }

    finally:
        session.close()


@router_v1.post("/export")
@limiter.limit("10/minute")
async def export_documents_v1(
    request: Request,
    response: Response,
    body: DocumentExportRequest,
    current_user: dict = Depends(get_current_user)
):
    """تصدير المستندات عبر طلب واحد بصيغ CSV/JSON/Intel HTML."""
    import json
    import html
    from datetime import datetime

    export_format = (body.format or "csv").lower()
    if export_format not in {"csv", "json", "intel_html"}:
        raise HTTPException(status_code=400, detail="صيغة غير مدعومة")

    if not body.document_ids and not body.query:
        raise HTTPException(status_code=400, detail="document_ids أو query مطلوب")

    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()

    try:
        query = session.query(Document)

        if body.document_ids:
            query = query.filter(Document.id.in_(body.document_ids))
        elif body.query:
            query = _apply_document_filters(
                session,
                query,
                source=body.query.source,
                category=body.query.category,
                search=body.query.search,
                date_from=body.query.date_from,
                date_to=body.query.date_to,
            )

            sort_value = body.query.sort or "newest"
            if sort_value == "oldest":
                query = query.order_by(Document.published_at.asc())
            elif sort_value == "title":
                query = query.order_by(Document.title.asc())
            elif sort_value == "collected_newest":
                query = query.order_by(Document.collected_at.desc(), Document.id.desc())
            else:
                query = query.order_by(Document.published_at.desc())

        documents = query.all()

        def _document_payload(doc: Document) -> Dict[str, Any]:
            meta_data = doc.meta_data if isinstance(doc.meta_data, dict) else {}
            content_preview = meta_data.get('content_preview')
            if not content_preview and doc.content:
                content_preview = doc.content[:600] + "..." if len(doc.content) > 600 else doc.content

            return {
                "id": doc.id,
                "title": doc.title,
                "source": doc.source,
                "source_url": doc.source_url,
                "published_at": doc.published_at.isoformat() if doc.published_at else None,
                "collected_at": doc.collected_at.isoformat() if doc.collected_at else None,
                "language": doc.language,
                "content": doc.content if body.include_content else None,
                "content_preview": content_preview,
                "content_length": len(doc.content) if doc.content else 0,
                "word_count": len(doc.content.split()) if doc.content else 0,
                "meta_data": meta_data,
            }

        exported_at = datetime.utcnow().isoformat()

        if export_format == "csv":
            def _csv_stream() -> Iterable[str]:
                yield "\ufeff"
                yield "العنوان,المصدر,تاريخ النشر,الرابط,المحتوى (مقتطف),عدد الأحرف,عدد الكلمات\n"
                for doc in documents:
                    payload = _document_payload(doc)
                    title = (payload["title"] or "").replace('"', '""')
                    source_name = (payload["source"] or "").replace('"', '""')
                    published = payload["published_at"] or ""
                    url = (payload["source_url"] or "").replace('"', '""')
                    preview = (payload["content_preview"] or "").replace('"', '""').replace("\n", " ")
                    length = payload["content_length"] or 0
                    words = payload["word_count"] or 0
                    yield f'"{title}","{source_name}","{published}","{url}","{preview}",{length},{words}\n'

            filename = f"basir-documents-{exported_at[:10]}.csv"
            return StreamingResponse(
                _csv_stream(),
                media_type="text/csv; charset=utf-8",
                headers={"Content-Disposition": f'attachment; filename="{filename}"'}
            )

        if export_format == "json":
            def _json_stream() -> Iterable[str]:
                header = {
                    "exported_at": exported_at,
                    "count": len(documents),
                    "documents": []
                }
                yield json.dumps(
                    {k: v for k, v in header.items() if k != "documents"},
                    ensure_ascii=False
                )[:-1]
                yield ',"documents":['
                first = True
                for doc in documents:
                    payload = _document_payload(doc)
                    payload["content"] = doc.content if body.include_content else None
                    chunk = json.dumps(payload, ensure_ascii=False)
                    if not first:
                        yield ","
                    yield chunk
                    first = False
                yield "]}"

            filename = f"basir-documents-{exported_at[:10]}.json"
            return StreamingResponse(
                _json_stream(),
                media_type="application/json; charset=utf-8",
                headers={"Content-Disposition": f'attachment; filename="{filename}"'}
            )

        def _html_stream() -> Iterable[str]:
            yield '<!DOCTYPE html><html dir="rtl" lang="ar"><head>'
            yield '<meta charset="utf-8">'
            yield f"<title>Intel Brief - {exported_at[:10]}</title>"
            yield (
                "<style>"
                "body { font-family: \"Cairo\", Arial, sans-serif; padding: 2rem; line-height: 1.6; color: #333; }"
                "h1 { border-bottom: 2px solid #333; padding-bottom: 0.5rem; margin-bottom: 2rem; }"
                ".doc-item { margin-bottom: 2rem; padding: 1rem; border: 1px solid #ddd; border-radius: 4px; }"
                ".doc-title { font-size: 1.2em; font-weight: bold; margin-bottom: 0.5rem; color: #0066cc; }"
                ".doc-meta { font-size: 0.9em; color: #666; margin-bottom: 0.5rem; }"
                ".doc-content { margin-top: 1rem; white-space: pre-wrap; }"
                "@media print { body { padding: 1rem; } .doc-item { page-break-inside: avoid; } }"
                "</style></head><body>"
            )
            yield "<h1>Intel Brief</h1>"
            yield f"<p><strong>تاريخ التصدير:</strong> {exported_at[:10]}</p>"
            yield f"<p><strong>عدد المستندات:</strong> {len(documents)}</p><hr>"
            for doc in documents:
                payload = _document_payload(doc)
                title = html.escape(payload["title"] or "—")
                source_name = html.escape(payload["source"] or "—")
                published = html.escape(payload["published_at"] or "—")
                url = payload["source_url"]
                content = doc.content if body.include_content else payload.get("content_preview")
                content = html.escape(content) if content else None
                yield '<div class="doc-item">'
                yield f'<div class="doc-title">{title}</div>'
                meta = f"<strong>المصدر:</strong> {source_name} | <strong>تاريخ النشر:</strong> {published}"
                if url:
                    safe_url = html.escape(url)
                    meta += f' | <strong>الرابط:</strong> <a href="{safe_url}" target="_blank">{safe_url}</a>'
                yield f'<div class="doc-meta">{meta}</div>'
                if content:
                    yield f'<div class="doc-content">{content}</div>'
                yield "</div>"
            yield "</body></html>"

        filename = f"intel-brief-{exported_at[:10]}.html"
        return StreamingResponse(
            _html_stream(),
            media_type="text/html; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'}
        )
    finally:
        session.close()
