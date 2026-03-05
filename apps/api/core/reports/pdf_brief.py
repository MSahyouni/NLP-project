"""
PDF export for AI Brief — تقرير موجز PDF للقيادة
Formatted PDF for leadership (title, date, summary, alerts, events, recommendations).
"""
from __future__ import annotations

import io
import logging
import os
import sys
from datetime import datetime
from typing import Any, Dict, List

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer

logger = logging.getLogger(__name__)

# Optional: register a font that supports Arabic (e.g. Arial on Windows)
def _register_arabic_font():
    try:
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont
        if sys.platform == "win32":
            path = os.path.join(os.environ.get("WINDIR", "C:\\Windows"), "Fonts", "arial.ttf")
            if os.path.isfile(path):
                pdfmetrics.registerFont(TTFont("ArabicFont", path))
                return "ArabicFont"
        # Linux: try DejaVu or Noto (often present)
        for name, path in [
            ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "DejaVuSans"),
            ("/usr/share/fonts/opentype/noto/NotoSansArabic-Regular.ttf", "NotoSansArabic"),
        ]:
            if os.path.isfile(name):
                try:
                    pdfmetrics.registerFont(TTFont("ArabicFont", name))
                    return "ArabicFont"
                except Exception:
                    continue
    except Exception as e:
        logger.debug("Could not register Arabic font: %s", e)
    return "Helvetica"


def build_pdf_brief(brief: Dict[str, Any], title: str = "تقرير موجز AI", period_label: str = "") -> bytes:
    """
    Build a PDF from a brief dict (LegacyAIBrief-like).
    brief: executive_summary, top_alerts, top_events, recommended_actions, confidence_assessment, generated_at
    Returns PDF bytes.
    """
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=2 * cm,
        leftMargin=2 * cm,
        topMargin=1.5 * cm,
        bottomMargin=1.5 * cm,
    )
    styles = getSampleStyleSheet()
    font_name = _register_arabic_font()

    title_style = ParagraphStyle(
        name="BriefTitle",
        parent=styles["Heading1"],
        fontName=font_name,
        fontSize=16,
        spaceAfter=12,
        alignment=1,
    )
    heading_style = ParagraphStyle(
        name="BriefHeading",
        parent=styles["Heading2"],
        fontName=font_name,
        fontSize=12,
        spaceBefore=14,
        spaceAfter=6,
    )
    body_style = ParagraphStyle(
        name="BriefBody",
        parent=styles["Normal"],
        fontName=font_name,
        fontSize=10,
        spaceAfter=8,
    )
    small_style = ParagraphStyle(
        name="BriefSmall",
        parent=styles["Normal"],
        fontName=font_name,
        fontSize=9,
        spaceAfter=4,
    )

    story = []

    # Title and date
    story.append(Paragraph(title, title_style))
    gen_at = brief.get("generated_at")
    if isinstance(gen_at, str):
        date_str = gen_at[:10] if len(gen_at) >= 10 else gen_at
    elif gen_at:
        date_str = getattr(gen_at, "strftime", lambda s: str(gen_at))("%Y-%m-%d")
    else:
        date_str = datetime.utcnow().strftime("%Y-%m-%d")
    if period_label:
        story.append(Paragraph(f"<b>الفترة:</b> {period_label} | <b>تاريخ التقرير:</b> {date_str}", body_style))
    else:
        story.append(Paragraph(f"<b>تاريخ التقرير:</b> {date_str}", body_style))
    story.append(Spacer(1, 12))

    # Executive summary
    summary = brief.get("executive_summary") or ""
    if summary:
        story.append(Paragraph("<b>الملخص التنفيذي</b>", heading_style))
        story.append(Paragraph(summary.replace("\n", "<br/>"), body_style))

    # Top alerts
    alerts: List[Dict[str, Any]] = brief.get("top_alerts") or []
    if alerts:
        story.append(Paragraph("<b>أهم التنبيهات</b>", heading_style))
        for i, a in enumerate(alerts, 1):
            if isinstance(a, dict):
                sev = a.get("severity") or "—"
                summ = (a.get("summary") or "—").replace("\n", " ")
                rec = (a.get("recommendation") or "").strip()
                text = f"{i}. [{sev}] {summ}"
                if rec:
                    text += f" — توصية: {rec}"
            else:
                text = f"{i}. {a}"
            story.append(Paragraph(text.replace("<", "&lt;").replace(">", "&gt;"), small_style))
        story.append(Spacer(1, 6))

    # Top events
    events: List[Dict[str, Any]] = brief.get("top_events") or []
    if events:
        story.append(Paragraph("<b>أهم الأحداث</b>", heading_style))
        for i, e in enumerate(events, 1):
            if isinstance(e, dict):
                tit = (e.get("title") or "—").replace("\n", " ")
                summ = (e.get("summary") or "").replace("\n", " ")
                conf = e.get("confidence", "—")
                text = f"{i}. {tit} (ثقة: {conf}%)"
                if summ:
                    text += f" — {summ}"
            else:
                text = f"{i}. {e}"
            story.append(Paragraph(text.replace("<", "&lt;").replace(">", "&gt;"), small_style))
        story.append(Spacer(1, 6))

    # Recommended actions
    actions: List[str] = brief.get("recommended_actions") or []
    if actions:
        story.append(Paragraph("<b>الإجراءات المقترحة</b>", heading_style))
        for i, action in enumerate(actions, 1):
            safe = (action or "").replace("<", "&lt;").replace(">", "&gt;")
            story.append(Paragraph(f"{i}. {safe}", small_style))
        story.append(Spacer(1, 6))

    # Confidence
    conf_assess = brief.get("confidence_assessment") or ""
    if conf_assess:
        story.append(Paragraph("<b>تقييم الثقة</b>", heading_style))
        story.append(Paragraph(conf_assess.replace("<", "&lt;").replace(">", "&gt;"), body_style))

    doc.build(story)
    return buffer.getvalue()
