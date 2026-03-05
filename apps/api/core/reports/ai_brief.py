"""
AI Brief - تقارير موجزة للقيادة
AI-powered executive briefs for leadership
"""

import logging
import json
import re
from typing import Dict, List, Optional, Any
from datetime import datetime, timedelta

from core.ai import get_ai_cfg, build_brief as ai_build_brief_func, AIBrief as NewAIBrief
from core.ai.schemas import LegacyAIBrief as AIBrief, BriefAlert, BriefEvent  # Use legacy format
from configs.settings import settings
from core.storage.database import (
    get_session_factory,
    get_database_engine,
    Alert,
    Event,
    Document
)

logger = logging.getLogger(__name__)


_UUID_RE = re.compile(r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b")
_ID_TOKEN_RE = re.compile(r"\b(?:id|doc_id|event_id|alert_id)\s*[:=]\s*[^\s\)\],;]+", re.IGNORECASE)
_EN_SUMMARY_RE = re.compile(r"\bexecutive\s+summary\b\s*:?", re.IGNORECASE)


def _strip_internal_ids(text: str) -> str:
    s = str(text or "")
    s = _UUID_RE.sub("", s)
    s = _ID_TOKEN_RE.sub("", s)
    s = re.sub(r"\b(?:id|doc_id|event_id|alert_id)\s*[:=]\s*", "", s, flags=re.IGNORECASE)
    s = s.replace("(id:", "(")
    s = re.sub(r"\(\s*\)", "", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def _normalize_brief_text(text: str) -> str:
    s = _strip_internal_ids(text)
    s = _EN_SUMMARY_RE.sub("", s)
    s = s.replace("**", "")
    s = re.sub(r"\s+", " ", s).strip(" \n\t-:؛،")
    return s


def _format_executive_summary(text: str) -> str:
    s = _normalize_brief_text(text)
    if not s:
        return "ملخص تنفيذي غير متوفر حالياً بسبب نقص المعطيات."

    sentences = [x.strip() for x in re.split(r"(?<=[\.؟!])\s+", s) if x.strip()]
    if len(sentences) >= 3:
        first = " ".join(sentences[:2]).strip()
        second = " ".join(sentences[2:4]).strip()
        third = " ".join(sentences[4:6]).strip() if len(sentences) > 4 else ""
        parts = [p for p in [first, second, third] if p]
        return "\n".join(parts)

    # بعض النماذج تُنتج فقرة واحدة طويلة مفصولة بفواصل فقط.
    if len(sentences) <= 1 and len(s) >= 200:
        clauses = [c.strip() for c in re.split(r"[،؛;]+", s) if c and c.strip()]
        if len(clauses) >= 6:
            chunk = max(2, len(clauses) // 3)
            p1 = "، ".join(clauses[:chunk]).strip()
            p2 = "، ".join(clauses[chunk:chunk * 2]).strip()
            p3 = "، ".join(clauses[chunk * 2:]).strip()
            parts = [p for p in [p1, p2, p3] if p]
            normalized_parts = []
            for p in parts:
                normalized_parts.append(p if p.endswith((".", "؟", "!")) else (p + "."))
            return "\n".join(normalized_parts)
    return s


def build_brief_context(period_hours: int = 24) -> Dict[str, Any]:
    """
    بناء سياق التقرير الموجز
    
    Args:
        period_hours: عدد الساعات للفترة (24 = يومي، 168 = أسبوعي)
    
    Returns:
        Dict containing: alerts, events, stats
    """
    import hashlib

    def _severity_rank(sev: Optional[str]) -> int:
        sev_u = (sev or "").upper()
        return {
            "CRITICAL": 4,
            "HIGH": 3,
            "MEDIUM": 2,
            "LOW": 1,
        }.get(sev_u, 0)

    def _cluster_event_id(seed: str) -> str:
        digest = hashlib.sha1(seed.encode("utf-8")).hexdigest()[:12]
        return f"cluster_{digest}"

    def _safe_dict(v: Any) -> Dict[str, Any]:
        return v if isinstance(v, dict) else {}

    engine = get_database_engine(settings.DATABASE_URL)
    session_factory = get_session_factory(engine)
    cutoff_time = datetime.now() - timedelta(hours=period_hours)
    
    with session_factory() as session:
        # جلب أهم 5 تنبيهات
        top_alerts = (
            session.query(Alert)
            .filter(Alert.created_at >= cutoff_time)
            .order_by(
                # ترتيب حسب الخطورة (CRITICAL > HIGH > MEDIUM > LOW)
                Alert.severity.desc(),
                Alert.created_at.desc()
            )
            .limit(5)
            .all()
        )
        
        # جلب أهم 5 أحداث
        top_events = (
            session.query(Event)
            .filter(Event.first_seen >= cutoff_time)
            .order_by(
                Event.confidence_score.desc(),
                Event.source_count.desc()
            )
            .limit(5)
            .all()
        )
        
        # إحصائيات عامة
        total_alerts = session.query(Alert).filter(Alert.created_at >= cutoff_time).count()
        total_events = session.query(Event).filter(Event.first_seen >= cutoff_time).count()
        total_documents = session.query(Document).filter(Document.collected_at >= cutoff_time).count()
        
        # حساب متوسط الثقة
        events_with_confidence = (
            session.query(Event.confidence_score)
            .filter(Event.first_seen >= cutoff_time, Event.confidence_score.isnot(None))
            .all()
        )
        avg_confidence = 0.0
        if events_with_confidence:
            confidences = [e[0] for e in events_with_confidence if e[0] is not None]
            if confidences:
                avg_confidence = sum(confidences) / len(confidences)

        # =========================================
        # Items normalized for AI (DB OR fallback)
        # =========================================
        top_alert_items: List[Dict[str, Any]] = [
            {
                "id": a.id,
                "severity": a.severity,
                "type": getattr(a, "alert_type", None),
                "message": (a.message or ""),
                "event_id": getattr(a, "event_id", None),
            }
            for a in (top_alerts or [])
        ]
        top_event_items: List[Dict[str, Any]] = [
            {
                "id": e.id,
                "title": (e.title or "—"),
                "confidence": int(((e.confidence_score or 0.0) * 100)),
                "confidence_score": float(e.confidence_score or 0.0),
                "source_count": int(e.source_count or 0),
                "category": getattr(e, "category_id", None),
                "first_seen": getattr(e, "first_seen", None),
            }
            for e in (top_events or [])
        ]

        context_sources = {
            "events": "db",
            "alerts": "db",
        }

        # =========================================
        # Fallback #1: cluster documents into events
        # Use when Events table is empty for period.
        # =========================================
        clustered_events: List[Any] = []
        if not top_event_items:
            try:
                from core.events.clustering import EventClustering
                from core.storage.models import Document as DocModel

                docs = (
                    session.query(Document)
                    .filter(Document.collected_at >= cutoff_time, Document.is_duplicate.is_(False))
                    .order_by(Document.published_at.desc())
                    .limit(200)
                    .all()
                )
                doc_models = [
                    DocModel(
                        id=d.id,
                        title=d.title,
                        content=d.content,
                        source=d.source,
                        source_url=d.source_url,
                        published_at=d.published_at,
                        language=d.language or "ar",
                        metadata=_safe_dict(getattr(d, "meta_data", None)),
                    )
                    for d in docs
                ]

                clustering = EventClustering(similarity_threshold=0.6)
                clustered_events = clustering.cluster_documents(doc_models) or []

                # normalize cluster -> items
                normalized_cluster_items: List[Dict[str, Any]] = []
                for ev in clustered_events:
                    md = _safe_dict(getattr(ev, "metadata", None))
                    doc_ids = list(getattr(ev, "documents", None) or [])
                    seed = "|".join(sorted([str(x) for x in doc_ids if x])) or (
                        f"{getattr(ev, 'title', '')}|{getattr(ev, 'first_seen', '')}|{getattr(ev, 'last_updated', '')}"
                    )
                    ev_id = getattr(ev, "id", None) or _cluster_event_id(seed)

                    conf_score = md.get("confidence_score")
                    try:
                        conf_score_f = float(conf_score) if conf_score is not None else 0.0
                    except Exception:
                        conf_score_f = 0.0

                    src_count = md.get("sources_count")
                    if src_count is None:
                        src_count = len(doc_ids)
                    try:
                        src_count_i = int(src_count or 0)
                    except Exception:
                        src_count_i = 0

                    normalized_cluster_items.append(
                        {
                            "id": ev_id,
                            "title": (getattr(ev, "title", None) or "—"),
                            "confidence": int(conf_score_f * 100),
                            "confidence_score": conf_score_f,
                            "source_count": src_count_i,
                            "category": getattr(ev, "category", None),
                            "first_seen": getattr(ev, "first_seen", None),
                        }
                    )

                # prefer highest-confidence then most sources
                normalized_cluster_items.sort(
                    key=lambda x: (x.get("confidence_score", 0.0), x.get("source_count", 0)),
                    reverse=True,
                )
                top_event_items = normalized_cluster_items[:5]

                # stats fallback
                if clustered_events:
                    context_sources["events"] = "cluster"
                    total_events = max(total_events, len(clustered_events))
                    all_conf = [x.get("confidence_score", 0.0) for x in normalized_cluster_items if x.get("confidence_score") is not None]
                    if all_conf:
                        avg_confidence = sum(all_conf) / len(all_conf)
            except Exception as exc:
                logger.warning("Failed to build clustered events fallback: %s", exc, exc_info=True)

        # =========================================
        # Fallback #2: early warning alerts
        # Use when Alerts table is empty for period.
        # =========================================
        if not top_alert_items and (clustered_events or top_event_items):
            try:
                from core.events.early_warning import get_early_warning_system

                # Build events list for early warning system
                events_for_ews: List[Dict[str, Any]] = []
                if clustered_events:
                    for ev in clustered_events:
                        md = _safe_dict(getattr(ev, "metadata", None))
                        doc_ids = list(getattr(ev, "documents", None) or [])
                        seed = "|".join(sorted([str(x) for x in doc_ids if x])) or (
                            f"{getattr(ev, 'title', '')}|{getattr(ev, 'first_seen', '')}|{getattr(ev, 'last_updated', '')}"
                        )
                        ev_id = getattr(ev, "id", None) or _cluster_event_id(seed)

                        conf_score = md.get("confidence_score")
                        try:
                            conf_score_f = float(conf_score) if conf_score is not None else 0.0
                        except Exception:
                            conf_score_f = 0.0

                        src_count = md.get("sources_count")
                        if src_count is None:
                            src_count = len(doc_ids)
                        try:
                            src_count_i = int(src_count or 0)
                        except Exception:
                            src_count_i = 0

                        events_for_ews.append(
                            {
                                "id": ev_id,
                                "title": (getattr(ev, "title", None) or "—"),
                                "category": getattr(ev, "category", None),
                                "source_count": src_count_i,
                                "confidence_score": conf_score_f,
                                "first_seen": getattr(ev, "first_seen", None) or cutoff_time,
                            }
                        )
                else:
                    # fallback to top_event_items only
                    for e in top_event_items:
                        events_for_ews.append(
                            {
                                "id": e.get("id"),
                                "title": e.get("title"),
                                "category": e.get("category"),
                                "source_count": e.get("source_count", 0),
                                "confidence_score": e.get("confidence_score", 0.0),
                                "first_seen": e.get("first_seen") or cutoff_time,
                            }
                        )

                docs_for_ews = (
                    session.query(Document)
                    .filter(Document.collected_at >= cutoff_time, Document.is_duplicate.is_(False))
                    .order_by(Document.published_at.desc())
                    .limit(500)
                    .all()
                )
                documents_for_ews = [
                    {
                        "id": d.id,
                        "published_at": d.published_at,
                        "source": d.source,
                        "is_duplicate": bool(getattr(d, "is_duplicate", False)),
                    }
                    for d in docs_for_ews
                ]

                ews = get_early_warning_system()
                ews_alerts = ews.detect_patterns(
                    events=events_for_ews,
                    documents=documents_for_ews,
                    dedup_aware=True,
                )

                # sort most severe first, then newest
                ews_alerts = sorted(
                    ews_alerts,
                    key=lambda a: (
                        _severity_rank(getattr(a, "severity", None)),
                        getattr(a, "created_at", datetime.min),
                    ),
                    reverse=True,
                )

                top_alert_items = [
                    {
                        "id": getattr(a, "id", None),
                        "severity": getattr(a, "severity", None),
                        "type": getattr(a, "alert_type", None),
                        "message": getattr(a, "message", "") or "",
                        "event_id": getattr(a, "event_id", None),
                    }
                    for a in (ews_alerts[:5] if ews_alerts else [])
                ]

                if top_alert_items:
                    context_sources["alerts"] = "early_warning"
                    total_alerts = max(total_alerts, len(ews_alerts or []))
            except Exception as exc:
                logger.warning("Failed to build early-warning alerts fallback: %s", exc, exc_info=True)

        return {
            # raw DB rows (compat)
            "top_alerts": top_alerts,
            "top_events": top_events,
            # normalized items used by AI
            "top_alert_items": top_alert_items,
            "top_event_items": top_event_items,
            "context_sources": context_sources,
            "stats": {
                "total_alerts": total_alerts,
                "total_events": total_events,
                "total_documents": total_documents,
                "avg_confidence": avg_confidence,
                "period_hours": period_hours,
                "sources": context_sources,
            },
        }


def generate_ai_brief(period_hours: int = 24) -> AIBrief:
    """
    توليد تقرير موجز AI للقيادة
    
    Args:
        period_hours: عدد الساعات للفترة (24 = يومي، 168 = أسبوعي)
    
    Returns:
        AIBrief: تقرير موجز منظم
    """
    # بناء السياق
    context = build_brief_context(period_hours)
    
    # بناء context للـ AI (صغير ومركز)
    from datetime import datetime
    period_name = "يومي" if period_hours == 24 else ("أسبوعي" if period_hours == 168 else f"{period_hours} ساعة")
    
    ai_context = {
        "period": period_name,
        "period_date": datetime.now().strftime("%Y-%m-%d"),
        "stats": context["stats"],
        "top_alerts": [
            {
                "severity": alert.get("severity"),
                "type": alert.get("type"),
                "message": (alert.get("message") or "")[:200],
            }
            for alert in (context.get("top_alert_items") or [])
        ],
        "top_events": [
            {
                "title": event.get("title") or "—",
                "confidence": int(event.get("confidence") or 0),
                "source_count": int(event.get("source_count") or 0),
            }
            for event in (context.get("top_event_items") or [])
        ],
    }
    
    # استدعاء AI باستخدام النظام الجديد
    cfg = get_ai_cfg(settings)
    new_brief = ai_build_brief_func(cfg, ai_context)
    
    # تحويل NewAIBrief إلى AIBrief (legacy format)
    brief_alerts = []
    brief_events = []
    executive_summary = _format_executive_summary(new_brief.executive_summary)
    
    # تحويل top_alerts و top_events من strings إلى BriefAlert/BriefEvent
    for i, alert_str in enumerate(new_brief.top_alerts[:5]):
        # البحث عن alert من context
        items = context.get("top_alert_items") or []
        if i < len(items):
            alert = items[i]
            brief_alerts.append(BriefAlert(
                id=alert.get("id"),
                severity=alert.get("severity"),
                summary=_normalize_brief_text(alert_str),
                recommendation="مراقبة مستمرة"
            ))
    
    for i, event_str in enumerate(new_brief.top_events[:5]):
        # البحث عن event من context
        items = context.get("top_event_items") or []
        if i < len(items):
            event = items[i]
            brief_events.append(BriefEvent(
                id=event.get("id"),
                title=event.get("title") or "—",
                summary=_normalize_brief_text(event_str),
                confidence=int(event.get("confidence") or 0)
            ))
    
    # إنشاء AIBrief (legacy format)
    brief = AIBrief(
        executive_summary=executive_summary,
        top_alerts=brief_alerts,
        top_events=brief_events,
        recommended_actions=[_normalize_brief_text(x) for x in (new_brief.recommended_monitoring_actions or []) if _normalize_brief_text(x)],
        confidence_assessment=f"ثقة {new_brief.confidence}%"
    )
    
    logger.info(f"✅ AI Brief generated | Period={period_hours}h | Confidence={new_brief.confidence}")
    
    return brief
