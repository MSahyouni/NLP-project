"""
AI Summaries API - API endpoints لملخصات AI
AI Summaries API endpoints
"""

import logging
from typing import Optional
from datetime import datetime, timedelta
import hashlib
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import JSONResponse

from core.events.event_summary import ai_summarize_event
from core.events.alert_explain import ai_explain_alert
from core.ai.schemas import EventSummary, AlertExplanation
from api.auth.deps import get_current_user
from core.storage.database import get_session_factory, get_database_engine, Event, Alert, Document
from configs.settings import settings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/events", tags=["AI Summaries"])
alert_router = APIRouter(prefix="/api/alerts", tags=["AI Explanations"])
trace_router = APIRouter(prefix="/api/ai/trace", tags=["AI Traceability"])


@router.get("/{event_id}/summary", response_model=EventSummary)
async def get_event_summary(
    event_id: str,
    current_user: dict = Depends(get_current_user)
):
    """
    الحصول على ملخص AI لحدث
    
    - إذا كان الملخص موجوداً، يُعاد مباشرة
    - إذا لم يكن موجوداً، يتم توليده تلقائياً
    """
    try:
        engine = get_database_engine(settings.DATABASE_URL)
        Session = get_session_factory(engine)
        session = Session()
        try:
            event = session.query(Event).filter(Event.id == event_id).first()
            if not event:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="الحدث غير موجود"
                )
        finally:
            session.close()
        
        # توليد أو جلب الملخص
        summary = ai_summarize_event(event_id, force_regenerate=False)
        
        return summary
    
    except HTTPException:
        # تمرير HTTPException مباشرة (404, 403, etc.)
        raise
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )
    except Exception as e:
        logger.error(f"Failed to get event summary | Event={event_id} | Error={e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"فشل في جلب ملخص الحدث: {str(e)}"
        )


@router.post("/{event_id}/summary/regenerate", response_model=EventSummary)
async def regenerate_event_summary(
    event_id: str,
    current_user: dict = Depends(get_current_user)
):
    """
    إعادة توليد ملخص AI لحدث (admin/analyst فقط)
    
    - يجبر إعادة التوليد حتى لو كان الملخص موجوداً
    """
    try:
        # التحقق من الصلاحيات (يمكن تحسينه لاحقاً)
        user_role = current_user.get("role", "viewer")
        if user_role not in ["admin", "analyst"]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="ليس لديك صلاحية لإعادة توليد الملخص"
            )
        
        engine = get_database_engine(settings.DATABASE_URL)
        Session = get_session_factory(engine)
        session = Session()
        try:
            event = session.query(Event).filter(Event.id == event_id).first()
            if not event:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="الحدث غير موجود"
                )
        finally:
            session.close()
        
        # إعادة توليد الملخص
        summary = ai_summarize_event(event_id, force_regenerate=True)
        
        logger.info(f"Event summary regenerated | Event={event_id} | User={current_user.get('username')}")
        
        return summary
    
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )
    except Exception as e:
        logger.error(f"Failed to regenerate event summary | Event={event_id} | Error={e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"فشل في إعادة توليد ملخص الحدث: {str(e)}"
        )


# =========================
# Alert Explanation Endpoints
# =========================

@alert_router.get("/{alert_id}/explanation", response_model=AlertExplanation)
async def get_alert_explanation(
    alert_id: str,
    current_user: dict = Depends(get_current_user)
):
    """
    الحصول على تفسير AI لتنبيه
    
    - إذا كان التفسير موجوداً، يُعاد مباشرة
    - إذا لم يكن موجوداً، يتم توليده تلقائياً
    """
    try:
        engine = get_database_engine(settings.DATABASE_URL)
        Session = get_session_factory(engine)
        session = Session()
        try:
            alert = session.query(Alert).filter(Alert.id == alert_id).first()
            if not alert:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="التنبيه غير موجود"
                )
        finally:
            session.close()
        
        # توليد أو جلب التفسير
        explanation = ai_explain_alert(alert_id, force_regenerate=False)
        
        return explanation
    
    except HTTPException:
        # تمرير HTTPException مباشرة (404, 403, etc.)
        raise
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )
    except Exception as e:
        logger.error(f"Failed to get alert explanation | Alert={alert_id} | Error={e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"فشل في جلب تفسير التنبيه: {str(e)}"
        )


@alert_router.post("/{alert_id}/explanation/regenerate", response_model=AlertExplanation)
async def regenerate_alert_explanation(
    alert_id: str,
    current_user: dict = Depends(get_current_user)
):
    """
    إعادة توليد تفسير AI لتنبيه (admin/analyst فقط)
    """
    try:
        # التحقق من الصلاحيات
        user_role = current_user.get("role", "viewer")
        if user_role not in ["admin", "analyst"]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="ليس لديك صلاحية لإعادة توليد التفسير"
            )
        
        engine = get_database_engine(settings.DATABASE_URL)
        Session = get_session_factory(engine)
        session = Session()
        try:
            alert = session.query(Alert).filter(Alert.id == alert_id).first()
            if not alert:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="التنبيه غير موجود"
                )
        finally:
            session.close()
        
        # إعادة توليد التفسير
        explanation = ai_explain_alert(alert_id, force_regenerate=True)
        
        logger.info(f"Alert explanation regenerated | Alert={alert_id} | User={current_user.get('username')}")
        
        return explanation
    
    except HTTPException:
        # تمرير HTTPException مباشرة (404, 403, etc.)
        raise
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )
    except Exception as e:
        logger.error(f"Failed to regenerate alert explanation | Alert={alert_id} | Error={e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"فشل في إعادة توليد تفسير التنبيه: {str(e)}"
        )


# =========================
# Traceability Endpoint
# =========================

trace_router = APIRouter(prefix="/api/ai/trace", tags=["AI Traceability"])

# تخزين مؤقت لنتائج Trace (تقليل زمن الاستجابة من ~50s إلى <1s عند التكرار)
_trace_cache: dict = {}
_trace_cache_ttl_seconds = 600  # 10 دقائق

def _trace_cache_key(object_type: str, object_id: str) -> str:
    return f"trace:{object_type}:{object_id}"

def _trace_cache_get(object_type: str, object_id: str):
    key = _trace_cache_key(object_type, object_id)
    entry = _trace_cache.get(key)
    if not entry:
        return None
    expires_at = entry.get("expires_at")
    if expires_at and datetime.now().timestamp() > expires_at:
        try:
            del _trace_cache[key]
        except KeyError:
            pass
        return None
    return entry.get("data")

def _trace_cache_set(object_type: str, object_id: str, data: dict):
    key = _trace_cache_key(object_type, object_id)
    _trace_cache[key] = {
        "data": data,
        "expires_at": (datetime.now() + timedelta(seconds=_trace_cache_ttl_seconds)).timestamp(),
    }

def _stable_cluster_event_id(doc_ids, title: str = "", first_seen: Optional[datetime] = None, last_updated: Optional[datetime] = None) -> str:
    """
    Match the stable cluster id strategy used in /events/cluster and ai_brief.
    """
    seed = ""
    if doc_ids:
        seed = "|".join(sorted([str(x) for x in doc_ids if x]))
    if not seed:
        seed = f"{title}|{first_seen}|{last_updated}"
    digest = hashlib.sha1(seed.encode("utf-8")).hexdigest()[:12]
    return f"cluster_{digest}"


def _parse_synthetic_timestamp(object_id: str) -> Optional[datetime]:
    """
    Synthetic early-warning alerts embed a unix timestamp at the end:
    e.g. anom_cluster_abcd1234_1769979754.781404
    """
    try:
        tail = object_id.rsplit("_", 1)[-1]
        ts = float(tail)
        # guard unreasonable values
        if ts < 1_000_000_000:
            return None
        return datetime.fromtimestamp(ts)
    except Exception:
        return None


def _try_build_synthetic_alert_trace(session, object_id: str) -> Optional[dict]:
    """
    If an alert doesn't exist in DB (e.g. early warning alerts generated on-the-fly),
    attempt to recompute it and return a usable trace instead of 404.
    """
    try:
        # Parse synthetic alert id pattern so we can match a recomputed alert
        # even though the embedded timestamp changes on every run.
        prefix = object_id.split("_", 1)[0] if object_id else ""
        match_key = {"prefix": prefix, "event_id": None, "category": None, "bucket_ts": None}
        try:
            if prefix in {"anom", "esc"} and "_" in object_id:
                rest = object_id[len(prefix) + 1 :]
                match_key["event_id"] = rest.rsplit("_", 1)[0]  # everything before the last timestamp segment
            elif prefix == "rep" and "_" in object_id:
                rest = object_id[len(prefix) + 1 :]
                match_key["category"] = rest.rsplit("_", 1)[0]
            elif prefix == "spike" and "_" in object_id:
                # spike_{latest_bucket.timestamp()}_{now.timestamp()}
                rest = object_id[len(prefix) + 1 :]
                match_key["bucket_ts"] = rest.split("_", 1)[0]
        except Exception:
            pass

        ref_time = _parse_synthetic_timestamp(object_id) or datetime.now()
        cutoff = ref_time - timedelta(hours=48)

        # Pull recent docs and build clusters, then run EarlyWarning patterns.
        try:
            from core.events.clustering import EventClustering
            from core.storage.models import Document as DocModel
            from core.events.early_warning import get_early_warning_system
        except Exception:
            return None

        docs = (
            session.query(Document)
            .filter(Document.collected_at >= cutoff, Document.collected_at <= ref_time + timedelta(hours=1))
            .order_by(Document.published_at.desc())
            .limit(300)
            .all()
        )
        if not docs:
            return None

        doc_models = [
            DocModel(
                id=d.id,
                title=d.title,
                content=d.content,
                source=d.source,
                source_url=d.source_url,
                published_at=d.published_at,
                language=d.language or "ar",
                metadata=(getattr(d, "meta_data", None) if isinstance(getattr(d, "meta_data", None), dict) else {}),
            )
            for d in docs
        ]

        clustering = EventClustering(similarity_threshold=0.6)
        clustered_events = clustering.cluster_documents(doc_models) or []

        # Map cluster id -> cluster event
        cluster_map = {}
        events_for_ews = []
        for ev in clustered_events:
            doc_ids = list(getattr(ev, "documents", None) or [])
            ev_id = getattr(ev, "id", None) or _stable_cluster_event_id(
                doc_ids,
                title=getattr(ev, "title", "") or "",
                first_seen=getattr(ev, "first_seen", None),
                last_updated=getattr(ev, "last_updated", None),
            )
            md = getattr(ev, "metadata", None) if isinstance(getattr(ev, "metadata", None), dict) else {}
            conf_score = md.get("confidence_score", 0.0)
            try:
                conf_score = float(conf_score or 0.0)
            except Exception:
                conf_score = 0.0
            src_count = md.get("sources_count")
            if src_count is None:
                src_count = len(doc_ids)
            try:
                src_count = int(src_count or 0)
            except Exception:
                src_count = 0

            cluster_map[ev_id] = ev
            events_for_ews.append(
                {
                    "id": ev_id,
                    "title": getattr(ev, "title", "") or "—",
                    "category": getattr(ev, "category", None),
                    "source_count": src_count,
                    "confidence_score": conf_score,
                    "first_seen": getattr(ev, "first_seen", None) or cutoff,
                }
            )

        docs_for_ews = [
            {
                "id": d.id,
                "published_at": d.published_at,
                "source": d.source,
                "is_duplicate": bool(getattr(d, "is_duplicate", False)),
            }
            for d in docs
        ]

        ews = get_early_warning_system()
        ews_alerts = ews.detect_patterns(events=events_for_ews, documents=docs_for_ews, dedup_aware=True) or []
        # Match by stable parts (prefix + event/category) since ids embed a volatile timestamp.
        hit = None
        if match_key["prefix"] == "anom" and match_key["event_id"]:
            want = f"anom_{match_key['event_id']}_"
            hit = next((a for a in ews_alerts if str(getattr(a, "id", "")).startswith(want)), None)
        elif match_key["prefix"] == "esc" and match_key["event_id"]:
            want = f"esc_{match_key['event_id']}_"
            hit = next((a for a in ews_alerts if str(getattr(a, "id", "")).startswith(want)), None)
        elif match_key["prefix"] == "rep" and match_key["category"]:
            want = f"rep_{match_key['category']}_"
            hit = next((a for a in ews_alerts if str(getattr(a, "id", "")).startswith(want)), None)
        elif match_key["prefix"] == "spike" and match_key["bucket_ts"]:
            want = f"spike_{match_key['bucket_ts']}_"
            hit = next((a for a in ews_alerts if str(getattr(a, "id", "")).startswith(want)), None)
        else:
            # fallback: best-effort by exact id (rare), then by same prefix
            hit = next((a for a in ews_alerts if getattr(a, "id", None) == object_id), None) or next(
                (a for a in ews_alerts if str(getattr(a, "id", "")).startswith(prefix + "_")), None
            )
        if not hit:
            return None

        trace = {
            "object_type": "alert",
            "object_id": object_id,
            "synthetic": True,
            "documents": [],
            "event": None,
            "alerts": [
                {
                    "id": getattr(hit, "id", object_id),
                    "alert_type": getattr(hit, "alert_type", None),
                    "severity": getattr(hit, "severity", None),
                    "message": getattr(hit, "message", None),
                    "created_at": getattr(hit, "created_at", None).isoformat() if getattr(hit, "created_at", None) else None,
                    "explanation": getattr(hit, "explanation", None),
                    "metadata": getattr(hit, "metadata", None),
                    "event_id": getattr(hit, "event_id", None),
                }
            ],
            "ai_outputs": [],
            "reviews": [],
        }

        # attach event + evidence if we can resolve it
        ev_id = getattr(hit, "event_id", None)
        if ev_id:
            # DB event
            db_event = session.query(Event).filter(Event.id == ev_id).first()
            if db_event:
                trace["event"] = {
                    "id": db_event.id,
                    "title": db_event.title,
                    "description": db_event.description,
                    "status": db_event.status,
                    "confidence_score": db_event.confidence_score,
                    "first_seen": db_event.first_seen.isoformat() if db_event.first_seen else None,
                    "source_count": db_event.source_count,
                }
            # clustered event
            elif ev_id in cluster_map:
                ev = cluster_map[ev_id]
                md = getattr(ev, "metadata", None) if isinstance(getattr(ev, "metadata", None), dict) else {}
                conf_score = md.get("confidence_score", 0.0)
                try:
                    conf_score = float(conf_score or 0.0)
                except Exception:
                    conf_score = 0.0
                src_count = md.get("sources_count")
                doc_ids = list(getattr(ev, "documents", None) or [])
                if src_count is None:
                    src_count = len(doc_ids)
                try:
                    src_count = int(src_count or 0)
                except Exception:
                    src_count = 0

                trace["event"] = {
                    "id": ev_id,
                    "title": getattr(ev, "title", "") or "—",
                    "description": getattr(ev, "description", "") or None,
                    "status": "clustered",
                    "confidence_score": conf_score,
                    "first_seen": getattr(ev, "first_seen", None).isoformat() if getattr(ev, "first_seen", None) else None,
                    "source_count": src_count,
                }

                if doc_ids:
                    db_docs = session.query(Document).filter(Document.id.in_(doc_ids)).all()
                    # Preserve cluster doc order if possible
                    by_id = {d.id: d for d in db_docs}
                    for i, did in enumerate(doc_ids[:20]):
                        d = by_id.get(did)
                        if not d:
                            continue
                        trace["documents"].append(
                            {
                                "id": d.id,
                                "title": d.title,
                                "source": d.source,
                                "published_at": d.published_at.isoformat() if d.published_at else None,
                                "relevance_score": None,
                                "is_primary_evidence": True if i == 0 else False,
                            }
                        )

        return trace
    except Exception as exc:
        logger.warning("Synthetic alert trace failed | id=%s | err=%s", object_id, exc, exc_info=True)
        return None


def _try_build_synthetic_event_trace(session, object_id: str) -> Optional[dict]:
    """
    If an event doesn't exist in DB (e.g. clustered events from /events/cluster),
    attempt to rebuild clusters from recent docs and return a usable trace.
    """
    try:
        if not object_id or not str(object_id).startswith("cluster_"):
            return None

        # We don't have an embedded timestamp like synthetic alerts do, so we use a
        # reasonable "recent window" for cluster reconstruction.
        ref_time = datetime.now()
        cutoff = ref_time - timedelta(hours=48)

        try:
            from core.events.clustering import EventClustering
            from core.storage.models import Document as DocModel
        except Exception:
            return None

        docs = (
            session.query(Document)
            .filter(Document.collected_at >= cutoff)
            .order_by(Document.published_at.desc())
            .limit(400)
            .all()
        )
        if not docs:
            return None

        doc_models = [
            DocModel(
                id=d.id,
                title=d.title,
                content=d.content,
                source=d.source,
                source_url=d.source_url,
                published_at=d.published_at,
                language=d.language or "ar",
                metadata=(getattr(d, "meta_data", None) if isinstance(getattr(d, "meta_data", None), dict) else {}),
            )
            for d in docs
        ]

        clustering = EventClustering(similarity_threshold=0.6)
        clustered_events = clustering.cluster_documents(doc_models) or []

        hit = None
        hit_doc_ids = []
        for ev in clustered_events:
            doc_ids = list(getattr(ev, "documents", None) or [])
            ev_id = getattr(ev, "id", None) or _stable_cluster_event_id(
                doc_ids,
                title=getattr(ev, "title", "") or "",
                first_seen=getattr(ev, "first_seen", None),
                last_updated=getattr(ev, "last_updated", None),
            )
            if ev_id == object_id:
                hit = ev
                hit_doc_ids = doc_ids
                break

        if not hit:
            return None

        md = getattr(hit, "metadata", None) if isinstance(getattr(hit, "metadata", None), dict) else {}
        conf_score = md.get("confidence_score", 0.0)
        try:
            conf_score = float(conf_score or 0.0)
        except Exception:
            conf_score = 0.0
        src_count = md.get("sources_count")
        if src_count is None:
            src_count = len(hit_doc_ids)
        try:
            src_count = int(src_count or 0)
        except Exception:
            src_count = 0

        trace = {
            "object_type": "event",
            "object_id": object_id,
            "synthetic": True,
            "documents": [],
            "event": {
                "id": object_id,
                "title": getattr(hit, "title", "") or "—",
                "description": getattr(hit, "description", "") or None,
                "status": "clustered",
                "confidence_score": conf_score,
                "first_seen": getattr(hit, "first_seen", None).isoformat() if getattr(hit, "first_seen", None) else None,
                "source_count": src_count,
            },
            "alerts": [],
            "ai_outputs": [],
            "reviews": [],
        }

        # attach evidence documents if possible
        if hit_doc_ids:
            db_docs = session.query(Document).filter(Document.id.in_(hit_doc_ids)).all()
            by_id = {d.id: d for d in db_docs}
            for i, did in enumerate(hit_doc_ids[:20]):
                d = by_id.get(did)
                if not d:
                    continue
                trace["documents"].append(
                    {
                        "id": d.id,
                        "title": d.title,
                        "source": d.source,
                        "published_at": d.published_at.isoformat() if d.published_at else None,
                        "relevance_score": None,
                        "is_primary_evidence": True if i == 0 else False,
                    }
                )

        # Optional: attach early-warning alerts related to this cluster id
        try:
            from core.events.early_warning import get_early_warning_system

            # Build a minimal events list for pattern detection
            events_for_ews = []
            for ev in clustered_events:
                doc_ids = list(getattr(ev, "documents", None) or [])
                ev_id = getattr(ev, "id", None) or _stable_cluster_event_id(
                    doc_ids,
                    title=getattr(ev, "title", "") or "",
                    first_seen=getattr(ev, "first_seen", None),
                    last_updated=getattr(ev, "last_updated", None),
                )
                md2 = getattr(ev, "metadata", None) if isinstance(getattr(ev, "metadata", None), dict) else {}
                c2 = md2.get("confidence_score", 0.0)
                try:
                    c2 = float(c2 or 0.0)
                except Exception:
                    c2 = 0.0
                s2 = md2.get("sources_count")
                if s2 is None:
                    s2 = len(doc_ids)
                try:
                    s2 = int(s2 or 0)
                except Exception:
                    s2 = 0
                events_for_ews.append(
                    {
                        "id": ev_id,
                        "title": getattr(ev, "title", "") or "—",
                        "category": getattr(ev, "category", None),
                        "source_count": s2,
                        "confidence_score": c2,
                        "first_seen": getattr(ev, "first_seen", None) or cutoff,
                    }
                )

            docs_for_ews = [
                {
                    "id": d.id,
                    "published_at": d.published_at,
                    "source": d.source,
                    "is_duplicate": bool(getattr(d, "is_duplicate", False)),
                }
                for d in docs[:500]
            ]

            ews = get_early_warning_system()
            ews_alerts = ews.detect_patterns(events=events_for_ews, documents=docs_for_ews, dedup_aware=True) or []
            rel = [a for a in ews_alerts if getattr(a, "event_id", None) == object_id]
            for a in rel[:5]:
                trace["alerts"].append(
                    {
                        "id": getattr(a, "id", None),
                        "alert_type": getattr(a, "alert_type", None),
                        "severity": getattr(a, "severity", None),
                        "message": getattr(a, "message", None),
                        "created_at": getattr(a, "created_at", None).isoformat() if getattr(a, "created_at", None) else None,
                        "explanation": getattr(a, "explanation", None),
                        "metadata": getattr(a, "metadata", None),
                    }
                )
        except Exception:
            # best-effort only
            pass

        return trace
    except Exception as exc:
        logger.warning("Synthetic event trace failed | id=%s | err=%s", object_id, exc, exc_info=True)
        return None


# تحقق من المدخلات: object_id آمن (طول و أحرف) لمنع استغلال
def _validate_trace_params(object_type: str, object_id: str) -> None:
    import re
    if object_type not in ("event", "alert"):
        from fastapi import HTTPException
        raise HTTPException(status_code=422, detail="object_type must be 'event' or 'alert'")
    if not object_id or len(object_id) > 256:
        from fastapi import HTTPException
        raise HTTPException(status_code=422, detail="object_id length must be 1-256")
    if not re.match(r"^[a-zA-Z0-9_\-.]+$", object_id):
        from fastapi import HTTPException
        raise HTTPException(status_code=422, detail="object_id contains invalid characters")


@trace_router.get("/{object_type}/{object_id}")
async def get_ai_traceability(
    object_type: str,
    object_id: str,
    current_user: dict = Depends(get_current_user)
):
    """
    الحصول على سلسلة القرار AI (Traceability)
    
    يعرض: Documents → Event → Alert → AI Summary/Explanation → Human Review
    """
    _validate_trace_params(object_type, object_id)
    # تدقيق الوصول: تسجيل من فتح Trace
    try:
        from core.auth.audit import get_audit_logger
        get_audit_logger().log(
            user_id=current_user.get("sub"),
            username=current_user.get("sub", "unknown"),
            action="read",
            resource_type="trace",
            resource_id=f"{object_type}/{object_id}",
            details={"object_type": object_type, "object_id": object_id},
        )
    except Exception as exc:
        logger.warning("Failed to log audit for trace: %s", exc)
    # استرجاع من الـ cache إن وُجد (تقليل زمن الاستجابة من ~50s إلى <1s)
    cached = _trace_cache_get(object_type, object_id)
    if cached is not None:
        return cached

    try:
        engine = get_database_engine(settings.DATABASE_URL)
        Session = get_session_factory(engine)
        session = Session()
        
        try:
            trace = {
                "object_type": object_type,
                "object_id": object_id,
                "documents": [],
                "event": None,
                "alerts": [],
                "ai_outputs": [],
                "reviews": []
            }
            
            if object_type == "event":
                # جلب الحدث
                event = session.query(Event).filter(Event.id == object_id).first()
                if not event:
                    synth = _try_build_synthetic_event_trace(session, object_id)
                    if synth:
                        _trace_cache_set(object_type, object_id, synth)
                        return synth
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail="الحدث غير موجود"
                    )
                
                trace["event"] = {
                    "id": event.id,
                    "title": event.title,
                    "description": event.description,
                    "status": event.status,
                    "confidence_score": event.confidence_score,
                    "first_seen": event.first_seen.isoformat() if event.first_seen else None,
                    "source_count": event.source_count
                }
                
                # جلب المستندات المرتبطة (Evidence)
                from core.storage.database import EventDocument, Document
                event_docs = (
                    session.query(Document, EventDocument)
                    .join(EventDocument, EventDocument.document_id == Document.id)
                    .filter(EventDocument.event_id == object_id)
                    .order_by(EventDocument.relevance_score.desc())
                    .limit(20)
                    .all()
                )
                
                for doc, event_doc in event_docs:
                    trace["documents"].append({
                        "id": doc.id,
                        "title": doc.title,
                        "source": doc.source,
                        "published_at": doc.published_at.isoformat() if doc.published_at else None,
                        "relevance_score": event_doc.relevance_score,
                        "is_primary_evidence": event_doc.is_primary_evidence
                    })
                
                # جلب Alerts المرتبطة
                alerts = session.query(Alert).filter(Alert.event_id == object_id).all()
                for alert in alerts:
                    trace["alerts"].append({
                        "id": alert.id,
                        "alert_type": alert.alert_type,
                        "severity": alert.severity,
                        "message": alert.message,
                        "created_at": alert.created_at.isoformat() if alert.created_at else None
                    })
                
                # جلب AI Outputs
                from core.storage.database import AIOutput
                ai_outputs = session.query(AIOutput).filter(
                    AIOutput.object_type == "event",
                    AIOutput.object_id == object_id
                ).order_by(AIOutput.created_at.desc()).all()
                
                for output in ai_outputs:
                    trace["ai_outputs"].append({
                        "id": output.id,
                        "task": output.task,
                        "model": output.model,
                        "provider": output.provider,
                        "confidence": output.confidence,
                        "status": output.status,
                        "created_at": output.created_at.isoformat() if output.created_at else None,
                        "prompt_name": output.prompt_name,
                        "prompt_version": output.prompt_version
                    })
                    
                    # جلب Reviews
                    from core.storage.database import AIReview
                    reviews = session.query(AIReview).filter(
                        AIReview.output_id == output.id
                    ).order_by(AIReview.created_at.desc()).all()
                    
                    for review in reviews:
                        trace["reviews"].append({
                            "output_id": output.id,
                            "reviewer_id": review.reviewer_id,
                            "decision": review.decision,
                            "quality_score": review.quality_score,
                            "created_at": review.created_at.isoformat() if review.created_at else None
                        })
            
            elif object_type == "alert":
                # جلب Alert
                alert = session.query(Alert).filter(Alert.id == object_id).first()
                if not alert:
                    synth = _try_build_synthetic_alert_trace(session, object_id)
                    if synth:
                        _trace_cache_set(object_type, object_id, synth)
                        return synth
                    # استجابة 200 بدلاً من 404 حتى لا يظهر خطأ للمستخدم؛ واجهة تعرض رسالة من body
                    trace["alerts"] = []
                    trace["_fallback_message"] = "التنبيه غير موجود في قاعدة البيانات؛ لا توجد بيانات Trace متاحة."
                    _trace_cache_set(object_type, object_id, trace)
                    return trace
                
                trace["alerts"] = [{
                    "id": alert.id,
                    "alert_type": alert.alert_type,
                    "severity": alert.severity,
                    "message": alert.message,
                    "created_at": alert.created_at.isoformat() if alert.created_at else None
                }]
                
                # جلب Event المرتبط
                if alert.event_id:
                    event = session.query(Event).filter(Event.id == alert.event_id).first()
                    if event:
                        trace["event"] = {
                            "id": event.id,
                            "title": event.title,
                            "description": event.description,
                            "status": event.status,
                            "confidence_score": event.confidence_score
                        }
                        
                        # جلب المستندات من Event
                        from core.storage.database import EventDocument, Document
                        event_docs = (
                            session.query(Document, EventDocument)
                            .join(EventDocument, EventDocument.document_id == Document.id)
                            .filter(EventDocument.event_id == alert.event_id)
                            .order_by(EventDocument.relevance_score.desc())
                            .limit(10)
                            .all()
                        )
                        
                        for doc, event_doc in event_docs:
                            trace["documents"].append({
                                "id": doc.id,
                                "title": doc.title,
                                "source": doc.source,
                                "published_at": doc.published_at.isoformat() if doc.published_at else None,
                                "relevance_score": event_doc.relevance_score
                            })
                
                # جلب AI Outputs
                from core.storage.database import AIOutput
                ai_outputs = session.query(AIOutput).filter(
                    AIOutput.object_type == "alert",
                    AIOutput.object_id == object_id
                ).order_by(AIOutput.created_at.desc()).all()
                
                for output in ai_outputs:
                    trace["ai_outputs"].append({
                        "id": output.id,
                        "task": output.task,
                        "model": output.model,
                        "provider": output.provider,
                        "confidence": output.confidence,
                        "status": output.status,
                        "created_at": output.created_at.isoformat() if output.created_at else None
                    })
            
            _trace_cache_set(object_type, object_id, trace)
            return trace
            
        finally:
            session.close()
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get traceability | Type={object_type} | ID={object_id} | Error={e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"فشل في جلب سلسلة القرار: {str(e)}"
        )
