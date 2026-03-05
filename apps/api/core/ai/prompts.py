"""
AI Prompts - Prompts موحدة لجميع مهام AI
Unified AI Prompts for all AI tasks
"""
from __future__ import annotations
import json
from typing import Any, Dict, List

SYSTEM_INTEL_STYLE = """أنت مساعد استخباراتي محترف. مهمتك إنتاج تقارير استخباراتية بالعربية الفصيحة.

**قواعد صارمة (غير قابلة للتفاوض):**
1. **اللغة: العربية فقط** - جميع النصوص (executive_summary, top_alerts, top_events, recommended_actions) يجب أن تكون بالعربية الفصيحة. ممنوع استخدام الإنجليزية إلا للأسماء العلمية أو المصطلحات التقنية التي لا يوجد لها ترجمة عربية.
2. **الأسلوب:** إيجاز شديد، مهني، محايد، استخباراتي.
3. **الدقة:** ممنوع التخمين. إذا نقصت الأدلة قل ذلك بوضوح بالعربية.
4. **التنسيق:** التزم بإخراج JSON فقط بدون أي نص إضافي أو markdown.

**مثال على النص المطلوب:**
- ✅ صحيح: "شهدت الفترة زيادة في النشاط الاستخباراتي مع 5 تنبيهات عالية الخطورة..."
- ❌ خطأ: "During the period, there was an increase in intelligence activity..."

**تذكر:** أنت تكتب للقيادة العربية - استخدم العربية فقط.
"""


def _json_only(schema_hint: Dict[str, Any]) -> str:
    return (
        "أخرج JSON فقط مطابقًا للمخطط التالي (لا تكتب شرحًا ولا markdown):\n"
        + json.dumps(schema_hint, ensure_ascii=False)
    )


EVENT_SUMMARY_SCHEMA_HINT = {
    "what_happened": "ملخص حدث بجملة/سطرين",
    "where": "الموقع (مدينة/منطقة/إحداثي إن وجد)",
    "who": ["قائمة الجهات/الأشخاص/الكيانات الأساسية"],
    "why_it_matters": "سبب الأهمية تشغيلياً/أمنياً",
    "confidence": 0,
    "evidence": [{"doc_id": "string", "source": "string", "published_at": "ISO", "url": "string"}],
    "caveats": ["نقاط نقص/التباس"]
}

ALERT_EXPLAIN_SCHEMA_HINT = {
    "why_now": "لماذا هذا التنبيه الآن؟",
    "what_changed": ["ما الذي تغيّر عن baseline؟"],
    "key_evidence": ["أهم أدلة/مؤشرات رقمية أو مصادر"],
    "risks": ["مخاطر محتملة مرتبطة بالسياق الحالي"],
    "next_questions": ["أسئلة متابعة للمحلل/جمع معلومات"],
    "confidence": 0
}

BRIEF_SCHEMA_HINT = {
    "title": "تقرير استخباراتي يومي",
    "period": "YYYY-MM-DD",
    "executive_summary": "ملخص تنفيذي بالعربية (نصف صفحة كحد أقصى) - ممنوع الإنجليزية",
    "top_alerts": ["أهم 3-5 تنبيهات بصياغة قصيرة بالعربية"],
    "top_events": ["أهم 3-5 أحداث بصياغة قصيرة بالعربية"],
    "recommended_monitoring_actions": ["مقترحات متابعة/مراقبة بالعربية فقط (غير تنفيذية)"],
    "confidence": 0
}


def build_event_summary_prompt(context: Dict[str, Any]) -> Dict[str, str]:
    user = {
        "task": "event_summary",
        "context": context,
        "requirements": [
            "اعتمد فقط على الأدلة في context",
            "اربط evidence ب doc_id قدر الإمكان",
            "ضع confidence 0-100 حسب قوة الأدلة وتعدد المصادر",
            "جميع النصوص يجب أن تكون بالعربية الفصيحة - ممنوع الإنجليزية"
        ],
    }
    return {
        "system": SYSTEM_INTEL_STYLE + "\n" + _json_only(EVENT_SUMMARY_SCHEMA_HINT),
        "user": json.dumps(user, ensure_ascii=False),
    }


def build_alert_explain_prompt(context: Dict[str, Any]) -> Dict[str, str]:
    user = {
        "task": "alert_explain",
        "context": context,
        "requirements": [
            "فسّر المؤشرات الرقمية (count/baseline/ratio/growth)",
            "اذكر إن كان dedup أثر على الحساب",
            "ضع confidence 0-100",
            "جميع النصوص يجب أن تكون بالعربية الفصيحة - ممنوع الإنجليزية"
        ],
    }
    return {
        "system": SYSTEM_INTEL_STYLE + "\n" + _json_only(ALERT_EXPLAIN_SCHEMA_HINT),
        "user": json.dumps(user, ensure_ascii=False),
    }


def build_brief_prompt(context: Dict[str, Any]) -> Dict[str, str]:
    user = {
        "task": "daily_brief",
        "context": context,
        "requirements": [
            "تلخيص قيادي مختصر بالعربية الفصيحة فقط - ممنوع الإنجليزية تماماً",
            "نظّم executive_summary إلى 2-3 فقرات قصيرة متسلسلة منطقياً: صورة عامة -> أبرز التطورات -> الدلالات/المتابعة",
            "لا مبالغة ولا تنبؤ حتمي",
            "توصيات متابعة فقط",
            "ممنوع ذكر أي معرفات داخلية أو UUID أو id/doc_id/event_id/alert_id داخل النص",
            "اكتب جُملاً واضحة ومترابطة وتجنب الحشو والتكرار",
            "جميع الحقول (executive_summary, top_alerts, top_events, recommended_monitoring_actions) يجب أن تكون بالعربية",
            "إذا لم توجد تنبيهات أو أحداث، اكتب ذلك بالعربية بوضوح"
        ],
        "language_requirement": "STRICT_ARABIC_ONLY - جميع النصوص بالعربية فقط"
    }
    return {
        "system": SYSTEM_INTEL_STYLE + "\n" + _json_only(BRIEF_SCHEMA_HINT),
        "user": json.dumps(user, ensure_ascii=False),
    }


# Backward compatibility (for existing code)
EVENT_SUMMARY_SYSTEM_PROMPT = SYSTEM_INTEL_STYLE
ALERT_EXPLANATION_SYSTEM_PROMPT = SYSTEM_INTEL_STYLE
BRIEF_SYSTEM_PROMPT = SYSTEM_INTEL_STYLE

EVENT_SUMMARY_USER_PROMPT_TEMPLATE = "{context}"  # Legacy - use build_event_summary_prompt instead
ALERT_EXPLANATION_USER_PROMPT_TEMPLATE = "{context}"  # Legacy - use build_alert_explain_prompt instead
BRIEF_USER_PROMPT_TEMPLATE = "{context}"  # Legacy - use build_brief_prompt instead


def format_documents_for_prompt(documents: List[Dict[str, Any]], max_chars: int = 5000) -> str:
    """تنسيق المستندات للنص المطلوب"""
    if not documents:
        return "لا توجد مستندات متاحة"
    
    parts = []
    chars_used = 0
    for doc in documents:
        if chars_used >= max_chars:
            break
        doc_text = f"- {doc.get('title', '—')} ({doc.get('source', '—')})"
        if chars_used + len(doc_text) <= max_chars:
            parts.append(doc_text)
            chars_used += len(doc_text)
    
    return "\n".join(parts) if parts else "لا توجد مستندات متاحة"


def format_entities_for_prompt(entities: List[Dict[str, Any]]) -> str:
    """تنسيق الكيانات للنص المطلوب"""
    if not entities:
        return "لا توجد كيانات متاحة"
    
    parts = []
    for entity in entities[:10]:  # Limit to top 10
        parts.append(f"- {entity.get('name', '—')} ({entity.get('type', '—')})")
    
    return "\n".join(parts) if parts else "لا توجد كيانات متاحة"
