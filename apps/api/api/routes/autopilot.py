"""
Autopilot (Suggest + Approve)

Provides AI-assisted proposals for flags, narratives, indicators, thresholds,
sources, entities, summaries, event_links, briefs, source_updates, alerts, case_actions.

Flow:
- Primary: AI generates proposals via core.ai.autopilot.generate_autopilot_proposals().
- On AI failure (timeout, budget, error): heuristic fallback (_fallback_proposals).
- When prefer_ai_only=False (default): empty proposal lists are filled with heuristics.
- When prefer_ai_only=True: no heuristic fill; response reflects only AI (or full fallback).

Mode: suggest + user approval (no background scheduler).
See docs/AUTOPILOT_AI_REVIEW.md for review and expansion ideas.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional
import uuid
import time

from fastapi import APIRouter, Depends, HTTPException, Query

from api.auth.deps import get_current_user
from configs.settings import settings
from core.ai import AIError, get_ai_cfg
from core.ai.autopilot import generate_autopilot_proposals
from core.ai.guard import get_ai_guard
from core.logging_config import get_logger
from core.entities.entity_extraction_service import extract_mentions
from core.storage.database import (
    Alert,
    ContentFlag,
    Document,
    EarlyWarningThreshold,
    Event,
    Indicator,
    NarrativeRule,
    CanonicalEntity,
    CanonicalEntityMention,
    Source,
    get_database_engine,
    get_session_factory,
)
from core.events.linking import link_document_to_event, suggest_events_for_document
from core.ai.services import get_ai_service
from core.reports.ai_brief import generate_ai_brief
from core.ingestion.source_manager import SourceManager

logger = get_logger(__name__)

router = APIRouter(prefix="/api/autopilot", tags=["Autopilot"])


@dataclass
class Proposal:
    id: str
    kind: str
    title: str
    rationale: str
    confidence: float
    payload: Dict[str, Any]


AR_STOPWORDS = {
    "في", "من", "على", "إلى", "عن", "أن", "إن", "ما", "لا", "لم", "لن", "ثم",
    "هذا", "هذه", "ذلك", "تلك", "التي", "الذي", "الذين", "كما", "أي", "أو",
    "كان", "كانت", "يكون", "تكون", "مع", "بين", "بعد", "قبل", "حتى", "قد",
}


def _tokenize_ar(text: str) -> List[str]:
    import re

    if not text:
        return []
    # very simple tokenization (Arabic/Latin words)
    words = re.findall(r"[\u0600-\u06FF]{3,}|[A-Za-z]{4,}", text)
    out: List[str] = []
    for w in words:
        w2 = w.strip().lower()
        if len(w2) < 3:
            continue
        if w2 in AR_STOPWORDS:
            continue
        out.append(w2)
    return out


def _recent_documents(session, since: datetime, limit: int) -> List[Document]:
    return (
        session.query(Document)
        .filter(Document.published_at >= since)
        .order_by(Document.published_at.desc())
        .limit(limit)
        .all()
    )


def _propose_narratives(session, docs: List[Document], max_rules: int = 4) -> List[Proposal]:
    existing = session.query(NarrativeRule).all()
    existing_keywords = set()
    for r in existing:
        rj = r.rule_json if isinstance(r.rule_json, dict) else {}
        for kw in (rj.get("keywords") or []):
            if isinstance(kw, str) and kw.strip():
                existing_keywords.add(kw.strip().lower())

    counts: Dict[str, int] = {}
    for d in docs:
        text = f"{d.title or ''}\n{d.content or ''}"
        for tok in _tokenize_ar(text):
            counts[tok] = counts.get(tok, 0) + 1

    # pick top tokens not already covered
    top = sorted(counts.items(), key=lambda x: x[1], reverse=True)
    candidates = [t for t, c in top if t not in existing_keywords][:20]
    if not candidates:
        return []

    proposals: List[Proposal] = []
    chunk = 5
    for i in range(0, min(len(candidates), max_rules * chunk), chunk):
        kws = candidates[i : i + chunk]
        if len(kws) < 3:
            continue
        pid = str(uuid.uuid4())
        proposals.append(
            Proposal(
                id=pid,
                kind="narrative_rule.create",
                title="قاعدة سردية مقترحة: " + "، ".join(kws[:3]),
                rationale="اكتشاف كلمات/موضوعات متكررة في آخر الأخبار.",
                confidence=0.55,
                payload={
                    "name": "سردية: " + " / ".join(kws[:2]),
                    "description": "اقتراح تلقائي (Autopilot) بناءً على تكرار الكلمات في آخر الأخبار.",
                    "time_window_hours": 72,
                    "is_enabled": True,
                    "rule_json": {"keywords": kws, "logic": "OR", "keyword_fields": "both"},
                },
            )
        )
    return proposals


def _propose_flags(session, docs: List[Document], max_flags: int = 10) -> List[Proposal]:
    # Heuristic: sensational / misinformation-ish keywords (can be expanded)
    suspicious = ["عاجل", "كارثة", "انهيار", "مفبرك", "غير صحيح", "تسريب", "فضيحة", "صادم"]
    proposals: List[Proposal] = []
    for d in docs:
        title = (d.title or "")
        hits = [k for k in suspicious if k in title]
        if not hits:
            continue
        pid = str(uuid.uuid4())
        proposals.append(
            Proposal(
                id=pid,
                kind="flag.create",
                title=f"Flag مقترح لمستند: {d.id}",
                rationale="عنوان يحتوي مؤشرات مثيرة/تضليل محتمل: " + "، ".join(hits[:4]),
                confidence=0.6,
                payload={
                    "object_type": "document",
                    "object_id": d.id,
                    "flag_type": "misinfo" if any("مفبرك" in h or "غير صحيح" in h for h in hits) else "narrative",
                    "severity": 3,
                    "rationale_text": "اقتراح Autopilot: " + "، ".join(hits[:6]),
                    "evidence_json": {"source": "autopilot", "matched": hits, "document_title": title[:180]},
                },
            )
        )
        if len(proposals) >= max_flags:
            break
    return proposals


def _propose_indicators(session, docs: List[Document], max_indicators: int = 3) -> List[Proposal]:
    existing = session.query(Indicator).all()
    existing_names = {i.name.strip().lower() for i in existing if i.name}
    # Simple: reuse top terms as potential indicators
    counts: Dict[str, int] = {}
    for d in docs:
        for tok in _tokenize_ar(d.title or ""):
            counts[tok] = counts.get(tok, 0) + 1
    top = [t for t, c in sorted(counts.items(), key=lambda x: x[1], reverse=True)[:15]]
    if not top:
        return []

    proposals: List[Proposal] = []
    for idx in range(min(max_indicators, 3)):
        kw = top[idx]
        name = f"مؤشر تلقائي: {kw}"
        if name.lower() in existing_names:
            continue
        proposals.append(
            Proposal(
                id=str(uuid.uuid4()),
                kind="indicator.create",
                title=f"مؤشر مقترح: {kw}",
                rationale="كلمة متكررة في عناوين آخر الأخبار.",
                confidence=0.5,
                payload={
                    "name": name,
                    "description": "اقتراح Autopilot (عنوان متكرر).",
                    "severity": 3,
                    "time_window_hours": 24,
                    "is_enabled": True,
                    "rule_json": {"keywords": [kw], "logic": "OR", "keyword_fields": "title"},
                },
            )
        )
    return proposals


def _propose_thresholds(session, docs: List[Document]) -> List[Proposal]:
    # Conservative: suggest only if very low/high volume, and only as a suggestion.
    n = len(docs)
    proposals: List[Proposal] = []
    if n >= 800:
        proposals.append(
            Proposal(
                id=str(uuid.uuid4()),
                kind="threshold.upsert",
                title="اقتراح رفع min_docs_for_detection",
                rationale="حجم أخبار مرتفع اليوم؛ رفع الحد يقلل الضوضاء.",
                confidence=0.55,
                payload={
                    "scope": "global",
                    "scope_value": None,
                    "metric": "min_docs_for_detection",
                    "value": 25.0,
                    "is_enabled": True,
                },
            )
        )
    elif 0 < n <= 50:
        proposals.append(
            Proposal(
                id=str(uuid.uuid4()),
                kind="threshold.upsert",
                title="اقتراح خفض min_docs_for_detection",
                rationale="حجم أخبار منخفض؛ خفض الحد يمنع تفويت إنذارات.",
                confidence=0.5,
                payload={
                    "scope": "global",
                    "scope_value": None,
                    "metric": "min_docs_for_detection",
                    "value": 5.0,
                    "is_enabled": True,
                },
            )
        )
    return proposals


def _refine_fallback_rationales(proposals: Dict[str, List[Dict[str, Any]]], cfg) -> None:
    """استدعاء AI خفيف لتحسين نصوص التبرير (rationale) للاقتراحات الإرشادية. يعدّل proposals في المكان."""
    from core.ai.client import AIClient
    from pydantic import BaseModel, Field

    flat = []
    for key in ("flags", "narratives", "indicators", "thresholds", "entities", "summaries", "event_links", "briefs", "source_updates", "alerts", "case_actions"):
        for item in (proposals.get(key) or []):
            if isinstance(item, dict) and item.get("id"):
                flat.append({"id": item["id"], "kind": item.get("kind", ""), "title": (item.get("title") or "")[:150]})
    flat = flat[:25]
    if not flat:
        return

    class RationaleItem(BaseModel):
        id: str = ""
        rationale: str = ""

    class RefineOutput(BaseModel):
        rationales: List[RationaleItem] = Field(default_factory=list)

    system = "أعد JSON فقط: {\"rationales\": [{\"id\": \"<نفس id>\", \"rationale\": \"جملة عربية قصيرة تبرر الاقتراح\"}, ...]}. لكل عنصر قدّم تبريراً واحداً بالعربية."
    user = "الاقتراحات:\n" + "\n".join(f"- id: {x['id']} | kind: {x['kind']} | title: {x['title']}" for x in flat)
    try:
        client = AIClient(cfg)
        out = client.generate_json(system=system, user=user, out_model=RefineOutput)
        id_to_rationale = {r.id: r.rationale for r in (out.rationales or []) if r.id and r.rationale}
        for key in list(proposals.keys()):
            if not isinstance(proposals[key], list):
                continue
            for item in proposals[key]:
                if isinstance(item, dict) and item.get("id") and id_to_rationale.get(item["id"]):
                    item["rationale"] = (id_to_rationale.get(item["id"]) or item.get("rationale") or "")[:500]
    except Exception:
        raise


@router.get("/status")
async def autopilot_status(current_user: dict = Depends(get_current_user)):
    """Simple status endpoint."""
    return {
        "mode": "suggest_approve",
        "schedule": "manual_only",
        "enabled": True,
    }


def _fallback_proposals(session, docs: List[Document]) -> Dict[str, List[Dict[str, Any]]]:
    """Fallback proposal dict when AI is unavailable or errors."""
    return {
        "flags": [p.__dict__ for p in _propose_flags(session, docs)],
        "narratives": [p.__dict__ for p in _propose_narratives(session, docs)],
        "indicators": [p.__dict__ for p in _propose_indicators(session, docs)],
        "thresholds": [p.__dict__ for p in _propose_thresholds(session, docs)],
        "sources": [],
        "entities": [],
        "summaries": [],
        "event_links": [],
        "briefs": [],
        "source_updates": [],
        "alerts": [],
        "case_actions": [],
    }


@router.post("/propose")
async def propose(
    hours: int = Query(24, ge=1, le=168),
    max_docs: int = Query(250, ge=50, le=2000),
    prefer_ai_only: bool = Query(False, description="إذا true: لا يُملأ القوائم الفارغة بإرشادات برمجية؛ تُعاد فقط مخرجات AI (أو fallback دون ملء إضافي)."),
    current_user: dict = Depends(get_current_user),
):
    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()
    try:
        since = datetime.utcnow() - timedelta(hours=int(hours))
        docs = _recent_documents(session, since, int(max_docs))

        # Build compact doc context for AI (keep tokens low)
        doc_ctx: List[Dict[str, Any]] = []
        for d in docs[:50]:
            content = (d.content or "").strip().replace("\r", " ").replace("\n", " ")
            doc_ctx.append(
                {
                    "id": d.id,
                    "title": (d.title or "")[:240],
                    "source": d.source,
                    "published_at": d.published_at.isoformat() if d.published_at else None,
                    "url": d.source_url,
                    "snippet": content[:900],
                    "language": getattr(d, "language", None),
                }
            )

        existing_indicators = [
            (i.name or "").strip()
            for i in session.query(Indicator).order_by(Indicator.created_at.desc()).limit(200).all()
            if i.name
        ]
        existing_narratives = [
            (r.name or "").strip()
            for r in session.query(NarrativeRule).order_by(NarrativeRule.created_at.desc()).limit(200).all()
            if r.name
        ]
        existing = {
            "indicator_names": existing_indicators[:120],
            "narrative_names": existing_narratives[:120],
        }

        # AI attempt (balanced by your choice)
        guard = get_ai_guard()
        user_id = current_user.get("sub")
        allowed, budget_error = guard.check_budget(user_id=user_id, task="autopilot_propose")

        ai_used = False
        ai_error: Optional[str] = None
        strictness = "balanced"

        if allowed:
            cfg = get_ai_cfg(settings)
            # Autopilot: مهلة معقولة للـ AI ثم fallback. Ollama Cloud أبطأ من المحلي.
            try:
                base = str(getattr(cfg, "base_url", "") or "").lower()
                cap = 50 if "ollama.com" in base else 30
                cfg = cfg.model_copy(update={"timeout_s": min(int(cfg.timeout_s), cap), "max_retries": 0})
            except Exception:
                pass
            start = time.time()
            try:
                ai_out = generate_autopilot_proposals(
                    cfg,
                    strictness=strictness,
                    language="ar",
                    documents=doc_ctx,
                    existing=existing,
                )
                proposals: Dict[str, List[Dict[str, Any]]] = ai_out.model_dump()
                ai_used = True
                guard.record_usage(
                    user_id=user_id,
                    endpoint="/api/autopilot/propose",
                    operation="propose",
                    task="autopilot_propose",
                    model=cfg.model,
                    provider=cfg.provider,
                    execution_time=time.time() - start,
                    success=True,
                )
            except AIError as exc:
                ai_error = str(exc)
                guard.record_usage(
                    user_id=user_id,
                    endpoint="/api/autopilot/propose",
                    operation="propose",
                    task="autopilot_propose",
                    model=cfg.model,
                    provider=cfg.provider,
                    execution_time=time.time() - start,
                    success=False,
                    error_type=getattr(exc, "error_type", None).value if getattr(exc, "error_type", None) else None,
                    error_message=str(exc),
                )
                proposals = _fallback_proposals(session, docs)
        else:
            ai_error = budget_error
            proposals = _fallback_proposals(session, docs)

        # When prefer_ai_only=True, skip heuristic fill — return only AI (or full fallback) output.
        if not prefer_ai_only:
            # If AI did not return entity extraction suggestions, add a small heuristic:
            # pick a few newest docs with rich text and propose running extraction.
            if not proposals.get("entities"):
                ent_props: List[Dict[str, Any]] = []
                for d in docs[:8]:
                    if not (d.content and len(d.content) >= 800):
                        continue
                    ent_props.append(
                        {
                            "id": str(uuid.uuid4()),
                            "kind": "entities.extract",
                            "title": f"استخراج كيانات من مستند: {d.id}",
                            "rationale": "تشغيل استخراج الكيانات (P0 deterministic) لزيادة بيانات الكيانات بسرعة.",
                            "confidence": 0.55,
                            "payload": {"document_id": d.id, "max_mentions": 60, "reason": "autopilot_default"},
                        }
                    )
                    if len(ent_props) >= 4:
                        break
                proposals["entities"] = ent_props

            # اقتراحات افتراضية للمصفوفات الجديدة إن لم يُرجعها الـ AI
            if not proposals.get("summaries"):
                summary_props: List[Dict[str, Any]] = []
                for d in docs[:6]:
                    if not (d.content and len(d.content) >= 400):
                        continue
                    summary_props.append({
                        "id": str(uuid.uuid4()),
                        "kind": "document.summarize",
                        "title": f"تلخيص مستند: {(d.title or d.id)[:60]}",
                        "rationale": "تلخيص بالمستشار الذكي لتحسين التتبع والبحث.",
                        "confidence": 0.6,
                        "payload": {"document_id": d.id, "summary_type": "medium"},
                    })
                    if len(summary_props) >= 4:
                        break
                proposals["summaries"] = summary_props

            if not proposals.get("event_links"):
                event_link_props: List[Dict[str, Any]] = []
                for d in docs[:8]:
                    if not d.id:
                        continue
                    try:
                        suggestions = suggest_events_for_document(session, d, limit=1)
                        if not suggestions:
                            continue
                        ev = suggestions[0]
                        event_id = ev.get("id")
                        event_title = (ev.get("title") or "")[:80]
                        if not event_id:
                            continue
                        event_link_props.append({
                            "id": str(uuid.uuid4()),
                            "kind": "event.link_document",
                            "title": f"ربط مستند بحدث: {event_title}",
                            "rationale": ev.get("rationale") or "ربط تلقائي مقترح حسب التشابه الزمني والنصي.",
                            "confidence": float(ev.get("relevance", 0.5)) if ev.get("relevance") is not None else 0.5,
                            "payload": {
                                "event_id": event_id,
                                "document_id": d.id,
                                "link_type": "supporting",
                                "relevance": float(ev.get("relevance", 0.8)) if ev.get("relevance") is not None else 0.8,
                            },
                        })
                        if len(event_link_props) >= 4:
                            break
                    except Exception as e:
                        logger.debug("suggest_events_for_document skip: %s", e)
                proposals["event_links"] = event_link_props

            if not proposals.get("briefs"):
                proposals["briefs"] = [
                    {
                        "id": str(uuid.uuid4()),
                        "kind": "brief.generate",
                        "title": "توليد تقرير موجز لآخر 24 ساعة",
                        "rationale": "تقرير يومي يجمع أبرز المستندات والأحداث.",
                        "confidence": 0.7,
                        "payload": {"period_hours": 24},
                    },
                ]

            if not proposals.get("source_updates"):
                source_props: List[Dict[str, Any]] = []
                try:
                    low_trust = (
                        session.query(Source)
                        .filter(Source.is_enabled == True)
                        .filter(Source.trust_score < 0.4)
                        .filter(Source.check_count >= 3)
                        .order_by(Source.trust_score.asc())
                        .limit(2)
                        .all()
                    )
                    for s in low_trust:
                        source_props.append({
                            "id": str(uuid.uuid4()),
                            "kind": "source.trust_update",
                            "title": f"مراجعة ثقة المصدر: {(s.name or s.id)[:50]}",
                            "rationale": f"ثقة حالية {s.trust_score:.2f} — يمكن رفعها بعد التحقق.",
                            "confidence": 0.5,
                            "payload": {"source_id": s.id, "trust_score": min(0.6, s.trust_score + 0.15)},
                        })
                except Exception as e:
                    logger.debug("source_updates fallback skip: %s", e)
                proposals["source_updates"] = source_props

            if not proposals.get("alerts"):
                try:
                    from core.storage.database import Alert as AlertModel
                    events_without_alert = (
                        session.query(Event.id, Event.title)
                        .outerjoin(AlertModel, AlertModel.event_id == Event.id)
                        .filter(AlertModel.id == None)  # noqa: E711
                        .order_by(Event.last_updated.desc())
                        .limit(2)
                        .all()
                    )
                    alert_props: List[Dict[str, Any]] = []
                    for ev_id, ev_title in events_without_alert:
                        if not ev_id:
                            continue
                        alert_props.append({
                            "id": str(uuid.uuid4()),
                            "kind": "alert.create",
                            "title": f"إنشاء تنبيه لحدث: {(ev_title or ev_id)[:50]}",
                            "rationale": "الحدث لا يملك تنبيهاً — إضافة تنبيه للمراجعة.",
                            "confidence": 0.5,
                            "payload": {
                                "event_id": ev_id,
                                "severity": "MEDIUM",
                                "message": f"تنبيه من المستشار الذكي لحدث: {ev_title or ev_id}",
                                "alert_type": "PATTERN",
                                "level": "OPERATIONAL",
                            },
                        })
                    proposals["alerts"] = alert_props
                except Exception as e:
                    logger.debug("alerts fallback skip: %s", e)
                    proposals["alerts"] = proposals.get("alerts") or []

            if not proposals.get("case_actions"):
                proposals["case_actions"] = []

        # Optional: عند استخدام Fallback، استدعاء AI خفيف لتحسين rationale (إن تفعيل AI_AUTOPILOT_REFINE_FALLBACK)
        if not ai_used and getattr(settings, "AI_AUTOPILOT_REFINE_FALLBACK", False) and allowed:
            try:
                _refine_fallback_rationales(proposals, get_ai_cfg(settings))
            except Exception as e:
                logger.debug("Autopilot refine fallback skip: %s", e)

        return {
            "generated_at": datetime.utcnow().isoformat(),
            "hours": int(hours),
            "documents_considered": len(docs),
            "proposals": proposals,
            "ai_used": ai_used,
            "ai_error": ai_error,
            "strictness": strictness,
            "prefer_ai_only": prefer_ai_only,
        }
    finally:
        session.close()


@router.post("/apply")
async def apply(
    body: Dict[str, Any],
    current_user: dict = Depends(get_current_user),
):
    """
    Apply selected proposals.

    Body:
    {
      "actions": [ { "kind": "...", "payload": {...} }, ... ]
    }
    """
    actions = body.get("actions") if isinstance(body, dict) else None
    if not isinstance(actions, list):
        raise HTTPException(status_code=400, detail="actions يجب أن تكون قائمة")

    engine = get_database_engine(settings.DATABASE_URL)
    Session = get_session_factory(engine)
    session = Session()
    applied = 0
    client_actions: List[Dict[str, Any]] = []
    try:
        for a in actions:
            if not isinstance(a, dict):
                continue
            kind = str(a.get("kind") or "").strip()
            payload = a.get("payload") if isinstance(a.get("payload"), dict) else {}
            if not kind:
                continue

            if kind == "flag.create":
                session.add(
                    ContentFlag(
                        object_type=payload.get("object_type", "document"),
                        object_id=str(payload.get("object_id") or ""),
                        flag_type=payload.get("flag_type", "other"),
                        severity=int(payload.get("severity") or 3),
                        status="open",
                        rationale_text=payload.get("rationale_text"),
                        evidence_json=payload.get("evidence_json") or {},
                        created_by=current_user.get("sub", "local"),
                    )
                )
                applied += 1
                continue

            if kind == "narrative_rule.create":
                session.add(
                    NarrativeRule(
                        name=str(payload.get("name") or "").strip()[:200],
                        description=payload.get("description"),
                        rule_json=payload.get("rule_json") or {},
                        time_window_hours=int(payload.get("time_window_hours") or 24),
                        is_enabled=bool(payload.get("is_enabled", True)),
                    )
                )
                applied += 1
                continue

            if kind == "indicator.create":
                session.add(
                    Indicator(
                        name=str(payload.get("name") or "").strip()[:200],
                        description=payload.get("description"),
                        severity=int(payload.get("severity") or 3),
                        rule_json=payload.get("rule_json") or {},
                        time_window_hours=int(payload.get("time_window_hours") or 24),
                        is_enabled=bool(payload.get("is_enabled", True)),
                    )
                )
                applied += 1
                continue

            if kind == "threshold.upsert":
                metric = str(payload.get("metric") or "").strip()
                if not metric:
                    continue
                scope = str(payload.get("scope") or "global")
                scope_value = payload.get("scope_value")
                # upsert by (scope, scope_value, metric)
                q = session.query(EarlyWarningThreshold).filter(EarlyWarningThreshold.scope == scope)
                if scope_value is None:
                    q = q.filter(EarlyWarningThreshold.scope_value == None)  # noqa: E711
                else:
                    q = q.filter(EarlyWarningThreshold.scope_value == str(scope_value))
                q = q.filter(EarlyWarningThreshold.metric == metric)
                t = q.first()
                if not t:
                    t = EarlyWarningThreshold(
                        scope=scope,
                        scope_value=None if scope_value is None else str(scope_value),
                        metric=metric,
                        value=float(payload.get("value") or 0.0),
                        is_enabled=bool(payload.get("is_enabled", True)),
                    )
                    session.add(t)
                else:
                    t.value = float(payload.get("value") or t.value)
                    t.is_enabled = bool(payload.get("is_enabled", t.is_enabled))
                applied += 1
                continue

            if kind == "entities.extract":
                document_id = str(payload.get("document_id") or "").strip()
                max_mentions = int(payload.get("max_mentions") or 50)
                if not document_id:
                    continue
                if max_mentions < 1:
                    max_mentions = 20
                if max_mentions > 200:
                    max_mentions = 200

                doc = session.query(Document).filter(Document.id == document_id).first()
                if not doc:
                    continue

                mentions = extract_mentions(doc.content or "", max_mentions=max_mentions)
                # upsert canonical entities + mentions (same logic as /api/entities/extract)
                for m in mentions:
                    entity = (
                        session.query(CanonicalEntity)
                        .filter(CanonicalEntity.entity_type == m.entity_type)
                        .filter(CanonicalEntity.canonical_name == m.canonical_name)
                        .first()
                    )
                    if not entity:
                        entity = CanonicalEntity(
                            entity_type=m.entity_type,
                            canonical_name=m.canonical_name,
                            aliases=[m.canonical_name],
                            confidence=float(m.confidence),
                            meta_data={
                                "created_by": current_user.get("sub", "unknown"),
                                "source": "autopilot_entities_extract",
                            },
                        )
                        session.add(entity)
                        session.flush()

                    exists = (
                        session.query(CanonicalEntityMention)
                        .filter(CanonicalEntityMention.canonical_entity_id == entity.id)
                        .filter(CanonicalEntityMention.document_id == document_id)
                        .filter(CanonicalEntityMention.start_offset == m.start_offset)
                        .filter(CanonicalEntityMention.end_offset == m.end_offset)
                        .first()
                    )
                    if exists:
                        continue

                    session.add(
                        CanonicalEntityMention(
                            canonical_entity_id=entity.id,
                            document_id=document_id,
                            span_text=m.span_text,
                            start_offset=m.start_offset,
                            end_offset=m.end_offset,
                            confidence=float(m.confidence),
                        )
                    )
                applied += 1
                continue

            if kind == "document.summarize":
                document_id = str(payload.get("document_id") or "").strip()
                if not document_id:
                    continue
                doc = session.query(Document).filter(Document.id == document_id).first()
                if not doc or not (doc.content or "").strip():
                    continue
                try:
                    session.commit()
                except Exception:
                    session.rollback()
                try:
                    ai_service = get_ai_service()
                    summary_type = str(payload.get("summary_type") or "medium").strip()
                    max_length = 300 if summary_type == "long" else 200 if summary_type == "medium" else 150
                    result = ai_service.summarize(
                        text=(doc.title or "") + "\n" + (doc.content or ""),
                        source_type="document",
                        source_id=document_id,
                        max_length=max_length,
                        summary_type=summary_type,
                        language="ar",
                    )
                    if result:
                        applied += 1
                except Exception as e:
                    logger.warning("Autopilot document.summarize failed for doc %s: %s", document_id, e)
                continue

            if kind == "event.link_document":
                event_id = str(payload.get("event_id") or "").strip()
                document_id = str(payload.get("document_id") or "").strip()
                if not event_id or not document_id:
                    continue
                event = session.query(Event).filter(Event.id == event_id).first()
                document = session.query(Document).filter(Document.id == document_id).first()
                if not event or not document:
                    continue
                try:
                    user_id = current_user.get("sub")
                    link_document_to_event(
                        session=session,
                        event=event,
                        document=document,
                        link_type=str(payload.get("link_type") or "supporting").strip(),
                        relevance=float(payload.get("relevance")) if payload.get("relevance") is not None else 1.0,
                        created_by=user_id,
                    )
                    applied += 1
                except Exception as e:
                    logger.warning("Autopilot event.link_document failed: %s", e)
                continue

            if kind == "brief.generate":
                period_hours = int(payload.get("period_hours") or 24)
                if period_hours < 1:
                    period_hours = 24
                if period_hours > 720:
                    period_hours = 720
                try:
                    generate_ai_brief(period_hours=period_hours)
                    applied += 1
                except Exception as e:
                    logger.warning("Autopilot brief.generate failed: %s", e)
                continue

            if kind == "source.trust_update":
                source_id = str(payload.get("source_id") or "").strip()
                trust_score = float(payload.get("trust_score", 0.5))
                if not source_id:
                    continue
                trust_score = max(0.0, min(1.0, trust_score))
                try:
                    sm = SourceManager()
                    if sm.update_source_trust_score(source_id, trust_score):
                        applied += 1
                except Exception as e:
                    logger.warning("Autopilot source.trust_update failed: %s", e)
                continue

            if kind == "source.disable":
                source_id = str(payload.get("source_id") or "").strip()
                if not source_id:
                    continue
                try:
                    sm = SourceManager()
                    if sm.disable_source(source_id):
                        applied += 1
                except Exception as e:
                    logger.warning("Autopilot source.disable failed: %s", e)
                continue

            if kind == "alert.create":
                event_id = str(payload.get("event_id") or "").strip()
                if not event_id:
                    continue
                event = session.query(Event).filter(Event.id == event_id).first()
                if not event:
                    continue
                severity = str(payload.get("severity") or "MEDIUM").upper()
                if severity not in ("LOW", "MEDIUM", "HIGH", "CRITICAL"):
                    severity = "MEDIUM"
                message = str(payload.get("message") or "تنبيه من المستشار الذكي").strip()[:500]
                alert_type = str(payload.get("alert_type") or "PATTERN").strip()
                if alert_type not in ("PATTERN", "THRESHOLD", "ANOMALY"):
                    alert_type = "PATTERN"
                level = str(payload.get("level") or "OPERATIONAL").strip()
                if level not in ("TACTICAL", "OPERATIONAL", "STRATEGIC"):
                    level = "OPERATIONAL"
                session.add(
                    Alert(
                        event_id=event_id,
                        alert_type=alert_type,
                        level=level,
                        severity=severity,
                        message=message,
                        explanation=None,
                    )
                )
                applied += 1
                continue

            if kind == "case.add_documents":
                case_id = str(payload.get("case_id") or "").strip()
                document_ids = payload.get("document_ids")
                if not case_id or not isinstance(document_ids, list):
                    continue
                doc_ids = [str(x).strip() for x in document_ids if x][:50]
                if not doc_ids:
                    continue
                client_actions.append({
                    "kind": "case.add_documents",
                    "payload": {"case_id": case_id, "document_ids": doc_ids},
                })
                applied += 1
                continue

        session.commit()
        out: Dict[str, Any] = {"applied": applied}
        if client_actions:
            out["client_actions"] = client_actions
        return out
    except Exception as exc:
        session.rollback()
        logger.error("Autopilot apply failed: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail="فشل تطبيق Autopilot") from exc
    finally:
        session.close()

