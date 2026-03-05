"""
Autopilot AI (Suggest + Approve)

Generates structured proposals using the configured AI provider (ollama/openai).
This module is the primary AI path for autopilot; fallback and heuristic fill
are handled by API routes (api/routes/autopilot.py). See docs/AUTOPILOT_AI_REVIEW.md
for flow and expansion options.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from core.ai.client import AIClient, AIError
from core.ai.schemas import AIProviderConfig


class AutopilotProposalItem(BaseModel):
    id: str
    kind: str
    title: str
    rationale: str
    confidence: float = Field(0.5, ge=0.0, le=1.0)
    payload: Dict[str, Any] = Field(default_factory=dict)


class AutopilotProposals(BaseModel):
    flags: List[AutopilotProposalItem] = Field(default_factory=list)
    narratives: List[AutopilotProposalItem] = Field(default_factory=list)
    indicators: List[AutopilotProposalItem] = Field(default_factory=list)
    thresholds: List[AutopilotProposalItem] = Field(default_factory=list)
    entities: List[AutopilotProposalItem] = Field(default_factory=list)
    sources: List[AutopilotProposalItem] = Field(default_factory=list)
    summaries: List[AutopilotProposalItem] = Field(default_factory=list)
    event_links: List[AutopilotProposalItem] = Field(default_factory=list)
    briefs: List[AutopilotProposalItem] = Field(default_factory=list)
    source_updates: List[AutopilotProposalItem] = Field(default_factory=list)
    alerts: List[AutopilotProposalItem] = Field(default_factory=list)
    case_actions: List[AutopilotProposalItem] = Field(default_factory=list)


def build_autopilot_prompt(
    *,
    strictness: str,
    language: str,
    documents: List[Dict[str, Any]],
    existing: Optional[Dict[str, Any]] = None,
) -> Dict[str, str]:
    """
    Build prompts for Autopilot proposal generation.
    """
    strictness = (strictness or "balanced").strip().lower()
    if strictness not in ("conservative", "balanced", "aggressive"):
        strictness = "balanced"

    existing = existing or {}

    system = (
        "أنت مساعد استخباراتي OSINT. مهمتك توليد اقتراحات قابلة للتطبيق داخل النظام.\n"
        "ممنوع حذف أو تعديل بيانات حساسة. فقط اقترح إنشاء/تحديث بسيط.\n"
        "يجب أن تُرجع JSON صالح فقط بدون أي نص إضافي.\n"
        "\n"
        "المخرجات يجب أن تكون كائن JSON بهذه البنية تماماً:\n"
        "{\n"
        '  "flags": [ProposalItem...],\n'
        '  "narratives": [ProposalItem...],\n'
        '  "indicators": [ProposalItem...],\n'
        '  "thresholds": [ProposalItem...],\n'
        '  "entities": [ProposalItem...],\n'
        '  "sources": [ProposalItem...],\n'
        '  "summaries": [ProposalItem...],\n'
        '  "event_links": [ProposalItem...],\n'
        '  "briefs": [ProposalItem...],\n'
        '  "source_updates": [ProposalItem...],\n'
        '  "alerts": [ProposalItem...],\n'
        '  "case_actions": [ProposalItem...]\n'
        "}\n"
        "\n"
        "حيث ProposalItem:\n"
        "{\n"
        '  "id": "uuid-string",\n'
        '  "kind": "one of: flag.create | narrative_rule.create | indicator.create | threshold.upsert | entities.extract | document.summarize | event.link_document | brief.generate | source.trust_update | source.disable | alert.create | case.add_documents",\n'
        '  "title": "string",\n'
        '  "rationale": "string",\n'
        '  "confidence": 0.0-1.0,\n'
        '  "payload": { ... }\n'
        "}\n"
        "\n"
        "قواعد مهمة:\n"
        "- لا تضع اقتراحات متطابقة مع existing قدر الإمكان.\n"
        "- عدد الاقتراحات (balanced): flags<=8, narratives<=6, indicators<=4, thresholds<=2, entities<=6.\n"
        "- في conservative: قلل العدد وزد الثقة.\n"
        "- في aggressive: زِد العدد قليلاً لكن حافظ على منطق واضح.\n"
        "\n"
        "تعريف payload لكل kind:\n"
        "- flag.create payload:\n"
        '  {"object_type":"document","object_id":"<doc_id>","flag_type":"misinfo|narrative|other","severity":1-5,'
        ' "rationale_text":"...","evidence_json":{"matched":[...],"document_title":"...","source":"autopilot_ai"}}\n'
        "- narrative_rule.create payload:\n"
        '  {"name":"...","description":"...","time_window_hours":24-168,"is_enabled":true,'
        ' "rule_json":{"keywords":[...],"logic":"OR","keyword_fields":"both|title|content"}}\n'
        "- indicator.create payload:\n"
        '  {"name":"...","description":"...","severity":1-5,"time_window_hours":6-168,"is_enabled":true,'
        ' "rule_json":{"keywords":[...],"logic":"OR","keyword_fields":"title|content|both"}}\n'
        "- threshold.upsert payload:\n"
        '  {"scope":"global","scope_value":null,"metric":"min_docs_for_detection","value":number,"is_enabled":true}\n'
        "- entities.extract payload:\n"
        '  {"document_id":"<doc_id>","max_mentions":10-120,"reason":"..."}\n'
        "- document.summarize payload:\n"
        '  {"document_id":"<doc_id>","summary_type":"short|medium|long"}\n'
        "- event.link_document payload:\n"
        '  {"event_id":"<event_id>","document_id":"<doc_id>","link_type":"supporting|primary","relevance":0.0-1.0}\n'
        "- brief.generate payload:\n"
        '  {"period_hours":24|48|168,"title":"تقرير موجز آخر N ساعة"}\n'
        "- source.trust_update payload:\n"
        '  {"source_id":"<source_id>","trust_score":0.0-1.0}\n'
        "  قيّم مصداقية المصدر بناءً على جودة المحتوى وتكرار الفشل؛ قدّم تبريراً قصيراً في rationale.\n"
        "- source.disable payload:\n"
        '  {"source_id":"<source_id>","reason":"..."}\n'
        "  قدّم سبب التعطيل (مثل: محتوى غير موثوق، تكرار أخطاء، خروج عن النطاق).\n"
        "- alert.create payload:\n"
        '  {"event_id":"<event_id>","severity":"LOW|MEDIUM|HIGH|CRITICAL","message":"...","alert_type":"PATTERN|THRESHOLD|ANOMALY","level":"TACTICAL|OPERATIONAL|STRATEGIC"}\n'
        "- case.add_documents payload (تنفّذ من الواجهة):\n"
        '  {"case_id":"<case_id>","document_ids":["<doc_id>",...],"document_titles":{}}\n'
        "\n"
        "ضع document.summarize في summaries، event.link_document في event_links، brief.generate في briefs، source.trust_update/source.disable في source_updates، alert.create في alerts، case.add_documents في case_actions.\n"
        "إذا لم تكن متأكداً، أرجع قوائم فارغة بدلاً من اختراع بيانات."
    )

    user = (
        f"اللغة: {language}\n"
        f"strictness: {strictness}\n"
        "\n"
        "existing (لتجنب التكرار):\n"
        f"{existing}\n"
        "\n"
        "documents (آخر الأخبار):\n"
        f"{documents}\n"
        "\n"
        "أعد JSON فقط."
    )
    return {"system": system, "user": user}


def generate_autopilot_proposals(
    cfg: AIProviderConfig,
    *,
    strictness: str,
    language: str,
    documents: List[Dict[str, Any]],
    existing: Optional[Dict[str, Any]] = None,
) -> AutopilotProposals:
    """
    Generate proposals using configured AI client.
    """
    client = AIClient(cfg)
    p = build_autopilot_prompt(
        strictness=strictness,
        language=language,
        documents=documents,
        existing=existing,
    )
    return client.generate_json(system=p["system"], user=p["user"], out_model=AutopilotProposals)

