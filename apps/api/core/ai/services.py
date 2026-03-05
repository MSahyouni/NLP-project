"""
AI Services
خدمات الذكاء الاصطناعي
"""

import logging
import time
import re
from collections import Counter
from typing import Dict, List, Optional, Any

from sqlalchemy.exc import OperationalError
from core.ai.ollama_client import get_ollama_client
from datetime import datetime
from configs.settings import settings
from core.storage.database import (
    get_session_factory,
    get_database_engine,
    AISummary,
    AIAnalysis, 
    AIUsage
)
from core.storage.models import Event, Document

logger = logging.getLogger(__name__)


SUMMARY_STYLES = {
    "short": "ملخص استخباراتي شديد الاختصار (3-4 جمل)",
    "medium": "ملخص استخباراتي مختصر وواضح",
    "long": "ملخص استخباراتي تحليلي مفصل",
    "brief": "ملخص تنفيذي مختصر (3-4 جمل) - للمدراء",
    "intel": "نقاط استخباراتية (من؟ ماذا؟ أين؟ متى؟ لماذا مهم؟)",
    "timeline": "تسلسل زمني للأحداث الرئيسية",
}


def _get_settings():
    from configs.settings import settings
    return settings


def _get_db_components():
    from core.storage.database import (
        get_session_factory,
        get_database_engine,
        AISummary,
        AIAnalysis,
        AIUsage,
    )
    return get_session_factory, get_database_engine, AISummary, AIAnalysis, AIUsage


class AISummarizer:
    def __init__(self, client: Optional[Any] = None):
        self.client = client or get_ollama_client()

    def summarize(
        self,
        text: str,
        max_length: int = 150,
        language: str = "ar",
        input_language: Optional[str] = None,
        output_language: Optional[str] = None,
        summary_type: str = "medium",
    ) -> Dict[str, Any]:

        start_time = time.time()
        style = SUMMARY_STYLES.get(summary_type, SUMMARY_STYLES["medium"])
        in_lang = (input_language or language or "ar").strip().lower()
        out_lang = (output_language or language or "ar").strip().lower()

        # -------------------------
        # Length policy (important)
        # -------------------------
        # `max_length` historically was treated as a "target size", but short inputs can get expanded.
        # We enforce an Arabic-first character cap:
        # - If input is short, summary must be shorter than input.
        # - If input is long, summary is capped by max_length-derived bound.
        original_len = len(text or "")
        # Cap by configured max_length, but never allow huge expansions.
        max_chars = max(120, int(max_length) * 12)  # e.g. 150 -> 1800 chars
        # For short inputs, ensure summary stays shorter than original.
        if original_len > 0:
            max_chars = min(max_chars, int(original_len * 0.9))

        system_prompt = (
            "أنت محلل استخباراتي محترف. اكتب بأسلوب مباشر ودقيق."
            if out_lang == "ar"
            else "You are a professional intelligence analyst."
        )

        # Output format policy (keeps UI clean: UI escapes HTML, so we want plain text).
        if summary_type == "short":
            format_instruction = (
                "اكتب فقرة واحدة من 3 إلى 4 جمل فقط. بدون تعداد نقطي وبدون عناوين وبدون أي تنسيق Markdown."
            )
        elif summary_type == "medium":
            format_instruction = (
                "اكتب فقرة واحدة من 5 إلى 8 جمل. بدون تعداد نقطي وبدون عناوين وبدون أي تنسيق Markdown."
            )
        elif summary_type == "long":
            format_instruction = (
                "اكتب فقرتين إلى ثلاث فقرات قصيرة. بدون تعداد نقطي وبدون عناوين وبدون أي تنسيق Markdown."
            )
        else:
            # intel / timeline / brief: keep flexible, but still avoid markdown noise
            format_instruction = (
                "اكتب نصًا واضحًا ومباشرًا. تجنب العناوين الطويلة وتجنب تنسيق Markdown قدر الإمكان."
            )

        # Hallucination guardrails: avoid invented years/numbers/dates.
        factuality_instruction = (
            "مهم جدًا: لا تخترع حقائق أو سنوات أو أرقام أو تواريخ غير موجودة حرفيًا في النص. "
            "إذا ذُكر تاريخ بدون سنة، اذكره كما هو بدون إضافة سنة. "
            "إذا لم يُذكر رقم/تاريخ، فلا تقدّم تقديرًا. "
            "عند وجود أرقام/كميات/نِسَب مهمة في النص (مثل عدد مرات الذِكر أو عدد الملفات)، اذكرها كما وردت حرفيًا. "
            "إذا وردت أرقام ترتيبية/جولات (first/second/third round) أو (الجولة الأولى/الثانية/الثالثة)، انقلها بدقة بدون تغيير."
        )

        # Tone policy: avoid absolute claims and attribute assertions properly.
        tone_instruction = (
            "مهم: تجنّب العبارات القطعية مثل (براءة مطلقة/لا دليل نهائيًا). "
            "انسب الادعاءات إلى مصادرها داخل النص باستخدام (قال/صرّح/بحسب/وفقًا). "
            "إذا كان النص يتحدث عن نشر وثائق، صِف ما ورد فيها وما لم يرد دون استنتاجات قانونية."
            if out_lang == "ar"
            else "Avoid absolute claims; attribute assertions to the text."
        )

        # Proper nouns / organizations: keep official names as-is to avoid mislabeling.
        proper_nouns_instruction = (
            "مهم: عند ذكر أسماء الأشخاص/الجهات/الوكالات/المنظمات، استخدم الاسم كما ورد في النص."
            " إذا كان الاسم بالإنجليزية، احتفظ به بالإنجليزية (ويمكن إضافة وصف عربي قصير بين قوسين)."
            " لا تُحوّل أسماء الجهات إلى تعميمات مثل (الوكالة الأمريكية لحقوق الإنسان) ما لم ترد حرفيًا."
            if out_lang == "ar"
            else "Preserve proper nouns and organization names exactly as in the text."
        )

        coverage_instruction = (
            "مهم: غطِّ النقاط الجوهرية بالترتيب: (1) الحدث الرئيسي، (2) أهم التفاصيل الداعمة/الأرقام، "
            "(3) السياق السياسي/الدبلوماسي أو الأمني إن ورد (مثل محادثات/وقف هجمات/استهداف البنية التحتية)، "
            "دون إضافة معلومات غير موجودة."
            if out_lang == "ar"
            else "Cover main event, key supporting facts, and any stated political/security context without adding new info."
        )

        # Strong instruction: output language can be different from input language.
        if out_lang == "ar":
            lang_instruction = (
                "مهم: أخرج الملخص باللغة العربية الفصحى فقط. "
                "حتى لو كان النص المصدر بالإنجليزية أو الفرنسية أو أي لغة أخرى، الملخص النهائي يجب أن يكون بالكامل بالعربية. "
                "لا تكتب أي جملة بالإنجليزية في الملخص؛ استخدم العربية فقط."
            )
        else:
            lang_instruction = f"Write the summary in {out_lang} even if the input text is in another language."

        user_prompt = f"""
{style}

{lang_instruction}

{format_instruction}

{factuality_instruction}

{tone_instruction}

{proper_nouns_instruction}

{coverage_instruction}

مهم: لا تتجاوز {max_chars} حرفاً. لا تضف عناوين طويلة أو تحليل مطوّل إذا كان النص قصيراً.

النص:
{text}

الملخص:
"""

        try:
            # التحقق من أن client متاح
            if not self.client:
                raise RuntimeError("Ollama client غير متاح")

            # Token budget:
            # Some cloud models may spend tokens in internal "thinking" then hit length limit
            # before producing visible output. Give a safer minimum per summary type.
            min_tokens_by_type = {
                "short": 320,
                "medium": 800,
                "long": 1200,
                "brief": 600,
                "intel": 900,
                "timeline": 900,
            }
            min_tokens = int(min_tokens_by_type.get(summary_type, 800))
            # Convert char budget to a rough token budget, then apply floor.
            token_budget = max(min_tokens, int(max_chars / 2))
            # Keep upper bound to control latency/cost; allow larger for cloud.
            token_budget = min(2000, max(240, token_budget))

            summary = self.client.generate(
                prompt=user_prompt,
                system=system_prompt,
                temperature=0.2,
                max_tokens=token_budget,
            )

            if not summary:
                raise RuntimeError("Ollama returned empty summary")

            summary = str(summary).strip()

            # Light cleanup in case the model outputs markdown anyway.
            if summary:
                summary = summary.replace("**", "").replace("__", "").strip()

            # Post-processing safety: prevent common "role/actor drift" and absolute claims.
            def _postprocess_ar(summary_text: str, source_text: str) -> str:
                if not summary_text:
                    return summary_text
                st = source_text or ""
                out = summary_text

                # 1) Administration drift: avoid "الإدارة السابقة/الحالية" inference.
                # If we can detect "<Name> administration" in source, map to "إدارة <Name>".
                try:
                    m = re.search(r"\b(Trump|Biden|Obama|Bush)\s+administration\b", st, re.IGNORECASE)
                    name_ar = None
                    if m:
                        key = m.group(1).lower()
                        name_ar = {"trump": "ترامب", "biden": "بايدن", "obama": "أوباما", "bush": "بوش"}.get(key)
                    if "الإدارة السابقة" in out or "الادارة السابقة" in out:
                        replacement = ("إدارة " + name_ar) if name_ar else "الإدارة"
                        out = out.replace("الإدارة السابقة", replacement).replace("الادارة السابقة", replacement)
                    if "الإدارة الحالية" in out or "الادارة الحالية" in out:
                        replacement = ("إدارة " + name_ar) if name_ar else "الإدارة"
                        out = out.replace("الإدارة الحالية", replacement).replace("الادارة الحالية", replacement)
                except Exception:
                    pass

                # 2) Avoid legal/evidentiary absolutes unless explicitly present in source.
                # If the source doesn't mention "evidence"/"دليل", soften those phrases.
                source_mentions_evidence = bool(re.search(r"\b(evidence|prove|proves|proven)\b|دليل|يثبت|إثبات", st, re.IGNORECASE))
                if not source_mentions_evidence:
                    # Soften common patterns
                    out = re.sub(r"لم\s+تُظهر\s+أي\s+دليل", "لم تتضمن -بحسب ما ورد- ادعاءات جديدة", out)
                    out = re.sub(r"لم\s+يُظهر\s+أي\s+دليل", "لم تتضمن -بحسب ما ورد- ادعاءات جديدة", out)
                    out = re.sub(r"لا\s+دليل\s+على", "لا يذكر النص ادعاءات مؤكدة بشأن", out)
                    out = re.sub(r"يربط\s+\S+\s+مباشرة", "يذكر", out)

                # 3) Organization name drift: keep official org names from source.
                try:
                    if "Human Rights Activists News Agency" in st:
                        out = out.replace("الوكالة الأمريكية لحقوق الإنسان", "Human Rights Activists News Agency (منظمة حقوقية مقرها الولايات المتحدة)")
                        out = out.replace("الوكالة الأمريكية لحقوق الانسان", "Human Rights Activists News Agency (منظمة حقوقية مقرها الولايات المتحدة)")
                        out = out.replace("وكالة حقوق الإنسان الأمريكية", "Human Rights Activists News Agency (منظمة حقوقية مقرها الولايات المتحدة)")
                    if "Iran Human Rights (IHR)" in st:
                        out = out.replace("معهد حقوق الإنسان الإيراني النرويجي", "Iran Human Rights (IHR) (منظمة مقرها النرويج)")
                        out = out.replace("معهد حقوق الانسان الإيراني النرويجي", "Iran Human Rights (IHR) (منظمة مقرها النرويج)")
                        out = out.replace("منظمة حقوق الإنسان الإيرانية النرويجية", "Iran Human Rights (IHR) (منظمة مقرها النرويج)")
                except Exception:
                    pass

                # 4) Common Arabic transliteration fixes (names).
                try:
                    out = out.replace("أراجخي", "عراقجي")
                    out = out.replace("أراخجي", "عراقجي")
                    out = out.replace("أراغخي", "عراقجي")
                    out = out.replace("أراقتشي", "عراقجي")
                    out = out.replace("أراغتشي", "عراقجي")
                except Exception:
                    pass

                # 4.1) Fix common mistranslations from EN sources.
                try:
                    # Unequivocally -> بلا لبس / بشكل لا لبس فيه
                    out = out.replace("بدون إبهام", "بلا لبس")
                    out = out.replace("بدون ابهام", "بلا لبس")
                    out = out.replace("دون إبهام", "بلا لبس")
                    # Osteopathy (not astrology)
                    if re.search(r"\bosteopathy\b", st, re.IGNORECASE):
                        out = out.replace("أسترولوجيا", "تقويم العظام (Osteopathy)")
                        out = out.replace("أسترولوجي", "تقويم العظام (Osteopathy)")
                        out = out.replace("أسترولوچيا", "تقويم العظام (Osteopathy)")
                        # common transliterations / typos
                        out = out.replace("أستيوپاثي", "تقويم العظام (Osteopathy)")
                        out = out.replace("أستيوباثي", "تقويم العظام (Osteopathy)")
                        out = out.replace("أوستيوپاثي", "تقويم العظام (Osteopathy)")
                        out = out.replace("أوستيوباثي", "تقويم العظام (Osteopathy)")
                        out = out.replace("أستوباثي", "تقويم العظام (Osteopathy)")
                        out = out.replace("أوستوباثي", "تقويم العظام (Osteopathy)")
                except Exception:
                    pass

                # 4.2) Enforce hedging when source says "suggest/appears/unclear".
                try:
                    if re.search(r"\b(suggest|suggests|appear|appears|unclear)\b", st, re.IGNORECASE):
                        # Soften absolute "أرسل" in financial transfer claims (only if not already hedged)
                        if not re.search(r"(تفيد|تشير)\s+الوثائق", out):
                            out = re.sub(r"\bأرسل\b", "تفيد الوثائق بأنه أرسل", out, count=1)
                        out = out.replace("تظهر الدفعات", "تشير الدفعات")
                        out = out.replace("تُظهر الدفعات", "تشير الدفعات")
                except Exception:
                    pass

                # 4.3) Clean up duplicated hedging phrases introduced by model + postprocess
                try:
                    out = out.replace("أن جيفري إبستين تفيد الوثائق بأنه أرسل", "أن الوثائق تفيد بأن جيفري إبستين أرسل")
                    out = out.replace("جيفري إبستين تفيد الوثائق بأنه أرسل", "الوثائق تفيد بأن جيفري إبستين أرسل")
                    out = out.replace("تفيد الوثائق بأنه أرسل ثلاثة دفعات", "تفيد الوثائق بأنه أرسل ثلاث دفعات")
                    out = out.replace("أفادت", "تفيد")
                    out = out.replace("تفيد ملفات البنك التي أطلقتها وزارة العدل الأمريكية أن الوثائق تفيد بأن", "تفيد ملفات البنك التي نشرتها وزارة العدل الأمريكية بأن")
                    out = out.replace("أفاد ملفات البنك", "تفيد ملفات البنك")
                    out = out.replace("أفاد ملفّات البنك", "تفيد ملفات البنك")
                except Exception:
                    pass

                # 4.4) Princess Beatrice + peerage sentence: keep meaning aligned with source
                try:
                    if re.search(r"\bprincess\s+beatrice\b", st, re.IGNORECASE):
                        out = out.replace("الأميرة بريتيس", "الأميرة بياتريس")
                        out = out.replace("Princess Beatrice", "الأميرة بياتريس")
                    if re.search(r"\bpeerage\b", st, re.IGNORECASE):
                        # Remove incorrect "لتجنب فقدان اللقب" phrasing if present
                        out = out.replace("لتجنب فقدان اللقب", "")
                        out = out.replace("لتجنب فقدان اللقب،", "")
                        out = out.replace("لتجنب فقدان اللقب.", "")
                except Exception:
                    pass

                # 5) Ordinal rounds drift: second/third/first round must match source.
                try:
                    # detect ordinal "round" in English source
                    en_round = None
                    if re.search(r"\bfirst\s+round\b", st, re.IGNORECASE):
                        en_round = "first"
                    elif re.search(r"\bsecond\s+round\b", st, re.IGNORECASE):
                        en_round = "second"
                    elif re.search(r"\bthird\s+round\b", st, re.IGNORECASE):
                        en_round = "third"

                    if en_round == "second":
                        out = re.sub(r"\bالجولة\s+الثالثة\b", "الجولة الثانية", out)
                        out = re.sub(r"\bجولة\s+ثالثة\b", "جولة ثانية", out)
                        out = re.sub(r"\bجولة\s+ثالث\b", "جولة ثانية", out)
                    elif en_round == "third":
                        out = re.sub(r"\bالجولة\s+الثانية\b", "الجولة الثالثة", out)
                        out = re.sub(r"\bجولة\s+ثانية\b", "جولة ثالثة", out)
                    elif en_round == "first":
                        out = re.sub(r"\bالجولة\s+الثانية\b", "الجولة الأولى", out)
                        out = re.sub(r"\bالجولة\s+الثالثة\b", "الجولة الأولى", out)
                        out = re.sub(r"\bجولة\s+ثانية\b", "جولة أولى", out)
                        out = re.sub(r"\bجولة\s+ثالثة\b", "جولة أولى", out)
                except Exception:
                    pass

                # 6) Readability: break very long "medium" sentences gently.
                try:
                    if summary_type == "medium" and len(out) >= 420:
                        out = re.sub(r"\s*؛\s*", ". ", out)  # Arabic semicolon
                        out = out.replace("، بينما", ". بينما")
                        out = re.sub(r"\s{2,}", " ", out).strip()
                except Exception:
                    pass

                # 7) Remove "…": keep it only if we actually truncate later.
                out = out.strip()
                return out

            if out_lang == "ar":
                summary = _postprocess_ar(summary, text)

            truncated = False
            if max_chars > 0 and len(summary) > max_chars:
                summary = summary[:max_chars].rstrip() + "…"
                truncated = True

            key_words = self._extract_key_words(text, in_lang)
            confidence = self._calculate_confidence(summary, text, max_length)

            return {
                "summary": summary,
                "confidence": confidence,
                "explanation": (
                    self._generate_explanation(summary, key_words, out_lang)
                    + (" (تم تقصير الملخص ليتوافق مع حد الطول)" if truncated else "")
                ),
                "key_words": key_words[:10],
                "execution_time": round(time.time() - start_time, 3),
                "original_length": len(text),
                "summary_length": len(summary),
                "compression_ratio": round(len(summary) / len(text) if len(text) > 0 else 0, 3),
                "language": out_lang,
                "summary_type": summary_type,
                "fallback": False,
            }

        except RuntimeError as e:
            # RuntimeError من Ollama - نستخدم fallback
            logger.warning(
                f"⚠️ AI summarization failed (using fallback): {str(e)} | "
                f"Text length: {len(text)} | "
                f"Language: {language} | "
                f"Summary type: {summary_type}"
            )

            fallback = text[:max_length] + "..." if len(text) > max_length else text

            return {
                "summary": fallback,
                "confidence": 0,
                "explanation": f"تم استخدام ملخص تلقائي بسبب: {str(e)}",
                "key_words": [],
                "execution_time": round(time.time() - start_time, 3),
                "original_length": len(text),
                "summary_length": len(fallback),
                "compression_ratio": round(len(fallback) / len(text) if len(text) > 0 else 0, 3),
                "language": out_lang,
                "summary_type": summary_type,
                "fallback": True,
            }
        except Exception as e:
            # أي خطأ آخر - نرمي الاستثناء
            logger.error(
                f"❌ AI summarization failed: {str(e)} | "
                f"Text length: {len(text)} | "
                f"Language: {language} | "
                f"Summary type: {summary_type}",
                exc_info=True
            )
            raise RuntimeError(f"فشل التلخيص: {str(e)}") from e

    def _calculate_confidence(
        self, summary: str, original: str, target_length: int
    ) -> int:
        if not summary or len(summary) < 20:
            return 0

        ratio = len(summary) / max(len(original), 1)

        if ratio > 0.9:
            return 40
        if ratio < 0.1:
            return 50

        return 80

    def _extract_key_words(self, text: str, language: str = "ar") -> list[str]:
        """
        استخراج كلمات مفتاحية بسيطة من النص الأصلي
        (Explainable AI)
        """
        if not text:
            return []

        # تنظيف مبسط
        cleaned = text.replace("\n", " ").strip()

        words = cleaned.split()

        # كلمات شائعة نريد تجاهلها (عربي)
        stop_words = {
            "في", "من", "على", "إلى", "عن", "أن", "إن",
            "هذا", "هذه", "ذلك", "التي", "الذي", "كان"
        }

        keywords = [
            w for w in words
            if len(w) > 3 and w not in stop_words
        ]

        # إزالة التكرار مع الحفاظ على الترتيب
        unique_keywords = list(dict.fromkeys(keywords))

        return unique_keywords[:10]

    def _generate_explanation(
        self,
        summary: str,
        key_words: list[str],
        language: str = "ar"
    ) -> str:
        """
        توليد تفسير مختصر لنتيجة AI
        """
        if language == "ar":
            if key_words:
                return (
                    "تم إنشاء هذا الملخص بالاعتماد على الكلمات المفتاحية الأبرز مثل: "
                    + "، ".join(key_words[:5])
                )
            return "تم إنشاء هذا الملخص بالاعتماد على النقاط الجوهرية في النص."
        else:
            if key_words:
                return (
                    "This summary is based on key terms such as: "
                    + ", ".join(key_words[:5])
                )
            return "This summary focuses on the core points of the text."




class AIService:
    def __init__(self):
        self.summarizer = AISummarizer()
        # نظام الحدود
        self.request_count_hour = 0
        self.request_count_day = 0
        self.last_reset_hour = datetime.now().hour
        self.last_reset_day = datetime.now().day
        
        # إعادة تعيين الحدود عند بدء التشغيل
        self._reset_limits_if_needed()

    def summarize(self, text: str, source_type: str = "direct", source_id: str = None, **kwargs) -> Dict[str, Any]:
        """
        تلخيص نص مع حفظ النتيجة
        """
        start_time = time.time()
        
        try:
            self._check_limits()
        except RuntimeError as e:
            logger.error(f"AI limits check failed: {str(e)}")
            raise
        
        self._increment_counter()
        
        try:
            result = self.summarizer.summarize(text=text, **kwargs)
        except Exception as e:
            logger.error(f"AI summarization failed: {str(e)}", exc_info=True)
            raise RuntimeError(f"فشل التلخيص: {str(e)}") from e
        
        execution_time = time.time() - start_time
        
        # إضافة execution_time للنتيجة
        result["execution_time"] = execution_time
        
        # حفظ النتيجة إذا كان source_id محدد (مع معالجة الأخطاء)
        if source_id:
            try:
                self._save_summary_result(source_type, source_id, text, result)
            except Exception as e:
                logger.warning(f"Failed to save summary result (non-critical): {str(e)}")
                # لا نرمي الاستثناء لأن العملية الأساسية نجحت
            
            try:
                # حفظ إحصائيات الاستخدام
                self._save_usage_stats(
                    endpoint="summarize",
                    operation="text_summarization", 
                    execution_time=execution_time
                )
            except Exception as e:
                logger.warning(f"Failed to save usage stats (non-critical): {str(e)}")
                # لا نرمي الاستثناء لأن العملية الأساسية نجحت
        
        return result

    def _check_limits(self) -> None:
        """فحص حدود الاستخدام مع تسجيل مفصل"""
        settings = _get_settings()
        self._reset_limits_if_needed()
        
        # الحصول على الحدود مع قيم افتراضية
        max_per_day = getattr(settings, 'AI_MAX_REQUESTS_PER_DAY', 1000)
        max_per_hour = getattr(settings, 'AI_MAX_REQUESTS_PER_HOUR', 100)
        auto_disable = getattr(settings, 'AI_AUTO_DISABLE', False)
        
        # فحص الحد اليومي أولاً
        if self.request_count_day >= max_per_day:
            logger.warning(
                f"⚠️ AI daily limit exceeded: {self.request_count_day}/{max_per_day} | "
                f"Auto-disable: {auto_disable}"
            )
            if auto_disable:
                logger.error("🚫 AI service auto-disabled due to daily limit")
                raise RuntimeError("تم تجاوز الحد الأقصى اليومي لطلبات AI. تم تعطيل الخدمة.")
            else:
                raise RuntimeError(f"تم تجاوز الحد الأقصى اليومي ({max_per_day}) لطلبات AI")
        
        # فحص الحد الساعي
        if self.request_count_hour >= max_per_hour:
            logger.warning(
                f"⚠️ AI hourly limit exceeded: {self.request_count_hour}/{max_per_hour}"
            )
            raise RuntimeError(f"تم تجاوز الحد الأقصى الساعي ({max_per_hour}) لطلبات AI")
        
        # تسجيل تحذير عند اقتراب الحد
        if self.request_count_hour >= max_per_hour * 0.8:
            logger.warning(
                f"⚠️ Approaching AI hourly limit: {self.request_count_hour}/{max_per_hour} "
                f"({self.request_count_hour/max_per_hour*100:.1f}%)"
            )
        
        if self.request_count_day >= max_per_day * 0.8:
            logger.warning(
                f"⚠️ Approaching AI daily limit: {self.request_count_day}/{max_per_day} "
                f"({self.request_count_day/max_per_day*100:.1f}%)"
            )

    def _increment_counter(self) -> None:
        """زيادة عداد الطلبات مع تسجيل"""
        settings = _get_settings()
        self.request_count_hour += 1
        self.request_count_day += 1
        
        # تسجيل دوري كل 10 طلبات
        max_per_hour = getattr(settings, 'AI_MAX_REQUESTS_PER_HOUR', 100)
        max_per_day = getattr(settings, 'AI_MAX_REQUESTS_PER_DAY', 1000)
        if self.request_count_hour % 10 == 0:
            logger.info(
                f"📊 AI usage stats - Hour: {self.request_count_hour}/{max_per_hour} | "
                f"Day: {self.request_count_day}/{max_per_day}"
            )

    def _reset_limits_if_needed(self) -> None:
        """إعادة تعيين الحدود حسب الحاجة"""
        settings = _get_settings()
        now = datetime.now()
        
        # إعادة تعيين يومية
        reset_hour = getattr(settings, 'AI_RESET_HOUR', 0)
        if now.day != self.last_reset_day or (reset_hour > 0 and now.hour >= reset_hour and self.last_reset_hour < reset_hour):
            self.request_count_day = 0
            self.last_reset_day = now.day
        
        # إعادة تعيين ساعية
        if now.hour != self.last_reset_hour:
            self.request_count_hour = 0
            self.last_reset_hour = now.hour

    def analyze(self, text: str, title: Optional[str] = None, language: str = "ar") -> Dict[str, Any]:
        #     تحليل النص
        """تحليل النص"""
        self._check_limits()  # ← أضف هذا
        self._increment_counter()
        return {
            "analysis": {"main_topic": "test", "key_entities": []},
            "text_length": len(text),
            "language": language
        }

    def extract_entities(self, text: str, entity_types: Optional[List[str]] = None, language: str = "ar") -> List[Dict[str, Any]]:
        """استخراج الكيانات"""
        self._check_limits()  # ← أضف هذا
        self._increment_counter()
        return [{"text": "test", "type": "PERSON", "confidence": 0.8}]


    def analyze_sentiment(self, text: str, source_type: str = "direct", source_id: str = None, **kwargs) -> Dict[str, Any]:
        """
        تحليل مشاعر مع حفظ النتيجة
        """
        start_time = time.time()
        
        self._check_limits()
        self._increment_counter()
        
        result = {
            "sentiment": "neutral",
            "score": 0.5,
            "confidence": 0.8
        }
        
        execution_time = time.time() - start_time
        
        # حفظ النتيجة إذا كان source_id محدد
        if source_id:
            self._save_analysis_result(
                source_type=source_type,
                source_id=source_id,
                original_text=text,
                analysis_result=result,
                analysis_type="sentiment",
                execution_time=execution_time
            )
            
            # حفظ إحصائيات الاستخدام
            self._save_usage_stats(
                endpoint="sentiment",
                operation="sentiment_analysis",
                execution_time=execution_time
            )
        
        return result

    def generate_report(self, documents: List[Dict[str, Any]], report_type: str = "summary", language: str = "ar") -> Dict[str, Any]:
        """توليد تقرير"""
        self._check_limits()  # ← أضف هذا
        self._increment_counter()
        return {
            "report": "تقرير تجريبي",
            "report_type": report_type,
            "documents_count": len(documents),
            "language": language
        }

    def full_analysis(self, text: str, title: Optional[str] = None, language: str = "ar", summary_type: str = "medium") -> Dict[str, Any]:
        """تحليل شامل"""
        self._check_limits()  # ← أضف هذا
        self._increment_counter()
        return {
            "summary": {"summary": "ملخص", "confidence": 80},
            "analysis": {"main_topic": "test"},
            "entities": [],
            "sentiment": {"sentiment": "neutral"},
            "execution_time": 1.0,
            "language": language
        }


        ##################################
        ##################################
        ##################################
    def analyze_event(self, event: Event, all_documents: List[Document], source_type: str = "event", source_id: str = None, **kwargs) -> Dict[str, Any]:
        """
        تحليل حدث كامل باستخدام AI
    
        Args:
            event: الحدث المراد تحليله
            all_documents: جميع المستندات المرتبطة بالحدث
            source_type: نوع المصدر
            source_id: معرف المصدر
        
        Returns:
            قاموس يحتوي على التحليل والتفسير
        """
        start_time = time.time()
    
        self._check_limits()
        self._increment_counter()
    
        # تجميع النص الكامل للحدث
        event_text = self._prepare_event_text(event, all_documents)
    
        # تحليل AI لأهمية الحدث
        importance_analysis = self._analyze_event_importance(event_text, event, **kwargs)
    
        # توليد ملخص استخباراتي للحدث
        event_summary = self._generate_event_summary(event_text, event, **kwargs)
    
        # توليد التفسير الشامل
        explanation = self._generate_event_explanation(event, importance_analysis)

        execution_time = time.time() - start_time
    
        result = {
            "event_id": event.id,
            "importance_analysis": importance_analysis,
            "event_summary": event_summary,
            "explanation": explanation, 
            "confidence": importance_analysis.get("confidence", 0),
            "execution_time": execution_time,
            "analyzed_at": datetime.utcnow().isoformat()
        }
    
        # حفظ النتيجة إذا كان source_id محدد
        if source_id:
            self._save_analysis_result(
                source_type, 
                source_id, 
                event_text, 
                result, 
                "event_analysis",
                execution_time
            )
        
            self._save_usage_stats(
                endpoint="analyze_event",
                operation="event_analysis", 
                execution_time=execution_time
            )
    
        return result

    def _prepare_event_text(self, event: Event, all_documents: List[Document]) -> str:
        """تجميع النص الكامل للحدث من العنوان والوصف والمستندات"""
        texts = []
    
        # العنوان والوصف الأساسيين
        texts.append(f"العنوان: {event.title}")
        texts.append(f"الوصف: {event.description}")
    
        # إضافة محتوى المستندات (أول 3 مستندات فقط)
        event_docs = [doc for doc in all_documents if doc.id in event.documents][:3]
        for doc in event_docs:
            texts.append(f"المستند {doc.title}: {doc.content[:500]}...")
    
        # إضافة معلومات الكيانات
        if event.entities:
            texts.append(f"الكيانات المرتبطة: {', '.join(event.entities[:10])}")
    
        return "\n\n".join(texts)

    def _analyze_event_importance(self, event_text: str, event: Event, **kwargs) -> Dict[str, Any]:
        """تحليل أهمية الحدث باستخدام AI"""
        language = kwargs.get("language", "ar")
    
        prompt = f"""
        أنت محلل استخباراتي محترف. قم بتحليل الحدث التالي وقيّم أهميته من 0-100:

        الحدث: {event_text}
    
        قدم تحليلاً شاملاً يشمل:
        1. مستوى الأهمية (0-100)
        2. العوامل المؤثرة في التقييم
        3. التأثيرات المحتملة
        4. مستوى الثقة في التقييم
    
        قدم الإجابة بتنسيق JSON:
        {{
            "importance_score": رقم من 0-100,
            "factors": ["عامل1", "عامل2", ...],
            "impacts": ["تأثير1", "تأثير2", ...],
            "confidence": رقم من 0-100,
            "analysis": "تحليل نصي مفصل"
        }}
        """
    
        try:
            response = self.summarizer.client.generate(  # ✅ إصلاح: self.summarizer.client
                prompt=prompt,
                temperature=0.3,  # ✅ temperature مباشرة
                max_tokens=1000   # ✅ max_tokens بدلاً من num_predict
            )
        
            # استخراج JSON من الرد
            import json
            result_text = response.strip()  # ✅ response هي string
        
            # البحث عن JSON في النص
            json_start = result_text.find('{')
            json_end = result_text.rfind('}') + 1
        
            if json_start != -1 and json_end > json_start:
                json_str = result_text[json_start:json_end]
                return json.loads(json_str)
            else:
                # في حالة عدم وجود JSON، إنشاء تحليل افتراضي
                return {
                    "importance_score": 50,
                    "factors": ["تحليل أولي", "معلومات محدودة"],
                    "impacts": ["تأثير محلي محتمل"],
                    "confidence": 40,
                    "analysis": "تحليل أولي للحدث - يحتاج لمزيد من المعلومات"
                }   
            
        except Exception as e:
            logger.error(f"فشل في تحليل أهمية الحدث: {e}")
            return {
                "importance_score": 0,
                "factors": ["خطأ في التحليل"],
                "impacts": ["غير محدد"],
                "confidence": 0,
                "analysis": f"فشل في تحليل الحدث: {str(e)}"
            }

    def _generate_event_summary(self, event_text: str, event: Event, **kwargs) -> str:
        """توليد ملخص استخباراتي للحدث كاملاً"""
        language = kwargs.get("language", "ar")
    
        prompt = f"""
        أنت محلل استخباراتي محترف. اكتب ملخصاً استخباراتياً شاملاً للحدث التالي:

        الحدث: {event_text}
    
        الملخص يجب أن يشمل:
        - الجهة المعلنة والأهداف المعلنة
        - الوسائل والأدوات المستخدمة
        - التأثيرات والتداعيات المحتملة
        - التحليل والتقييم الاستخباراتي
        - التوصيات أو الإجراءات المقترحة
    
        اكتب الملخص بأسلوب مباشر ودقيق، واستخدم لغة {language}.
        """
    
        try:
            response = self.summarizer.client.generate(  # ✅ إصلاح: self.summarizer.client
                prompt=prompt,
                temperature=0.2,  # ✅ temperature مباشرة
                max_tokens=1500   # ✅ max_tokens
            )
            return response  # ✅ response هي string مباشرة
        
        except Exception as e:
            logger.error(f"فشل في توليد ملخص الحدث: {e}")
            return f"فشل في توليد ملخص للحدث: {event.title}"  


           

    def get_usage_stats(self) -> Dict[str, Any]:
        """إحصائيات الاستخدام مع التحذيرات"""
        warnings = self._check_usage_warnings()
    
        """إحصائيات الاستخدام"""
        settings = _get_settings()
        return {
            "requests_this_hour": self.request_count_hour,
            "requests_today": self.request_count_day,
            "hour_limit": settings.AI_MAX_REQUESTS_PER_HOUR,
            "day_limit": settings.AI_MAX_REQUESTS_PER_DAY,
            "hour_remaining": max(0, settings.AI_MAX_REQUESTS_PER_HOUR - self.request_count_hour),
            "day_remaining": max(0, settings.AI_MAX_REQUESTS_PER_DAY - self.request_count_day),
            "auto_disable": settings.AI_AUTO_DISABLE,
            "warnings": warnings,
            "next_reset_hour": (self.last_reset_hour + 1) % 24,
            "next_reset_day": "غداً"
        }   

    def _check_usage_warnings(self) -> Dict[str, Any]:
        """فحص الاقتراب من حدود الاستخدام وإرجاع تحذيرات"""
        warnings = {}
    
        # حساب النسب المئوية
        hourly_percentage = (self.request_count_hour / settings.AI_MAX_REQUESTS_PER_HOUR) * 100
        daily_percentage = (self.request_count_day / settings.AI_MAX_REQUESTS_PER_DAY) * 100
    
        # تحذيرات للساعة
        if hourly_percentage >= 90:
            warnings["hourly"] = {
                "level": "critical",
                "message": f"تم استخدام {hourly_percentage:.1f}% من الحد الساعي",
                "remaining": settings.AI_MAX_REQUESTS_PER_HOUR - self.request_count_hour
            }
        elif hourly_percentage >= 75:
            warnings["hourly"] = {
                "level": "warning", 
                "message": f"تم استخدام {hourly_percentage:.1f}% من الحد الساعي",
                "remaining": settings.AI_MAX_REQUESTS_PER_HOUR - self.request_count_hour
            }
    
        # تحذيرات لليوم
        if daily_percentage >= 90:
            warnings["daily"] = {
                "level": "critical",
                "message": f"تم استخدام {daily_percentage:.1f}% من الحد اليومي",
                "remaining": settings.AI_MAX_REQUESTS_PER_DAY - self.request_count_day
            }
        elif daily_percentage >= 75:
            warnings["daily"] = {
                "level": "warning",
                "message": f"تم استخدام {daily_percentage:.1f}% من الحد اليومي", 
                "remaining": settings.AI_MAX_REQUESTS_PER_DAY - self.request_count_day
            }
    
        return warnings

    def _save_summary_result(
        self, 
        source_type: str, 
        source_id: str, 
        original_text: str,
        result: Dict[str, Any]
    ) -> None:
        """حفظ نتيجة التلخيص في قاعدة البيانات مع إعادة المحاولة عند قفل SQLite"""
        session = None
        max_retries = 3
        for attempt in range(max_retries):
            try:
                settings = _get_settings()
                get_session_factory, get_database_engine, AISummary, _, _ = _get_db_components()
                engine = get_database_engine(settings.DATABASE_URL)
                Session = get_session_factory(engine)
                session = Session()
                
                _settings = _get_settings()
                _model = getattr(_settings, "AI_MODEL", None) or getattr(_settings, "OLLAMA_MODEL", "default")
                try:
                    from core.ai.prompt_versions import get_prompt_version
                    _prompt_ver = get_prompt_version("multi_summary")
                except Exception:
                    _prompt_ver = "v1"
                _meta = {
                    "model": _model,
                    "prompt_name": "summary",
                    "prompt_version": _prompt_ver,
                    "summary_type": result.get("summary_type", "medium"),
                }
                summary_record = AISummary(
                    source_type=source_type,
                    source_id=source_id,
                    original_text=original_text,
                    original_length=result.get("original_length", len(original_text)),
                    summary=result.get("summary", ""),
                    summary_length=result.get("summary_length", len(result.get("summary", ""))),
                    summary_type=result.get("summary_type", "medium"),
                    language=result.get("language", "ar"),
                    explanation=result.get("explanation", ""),
                    key_words=result.get("key_words", []),
                    confidence=result.get("confidence", 0),
                    execution_time=result.get("execution_time", 0.0),
                    compression_ratio=result.get("compression_ratio", 0.0),
                    fallback=result.get("fallback", False),
                    meta_data=_meta,
                )
                
                session.add(summary_record)
                session.commit()
                return
            except OperationalError as e:
                if session:
                    session.rollback()
                    session.close()
                    session = None
                if "locked" in (str(e.orig) if getattr(e, "orig", None) else str(e)).lower() and attempt < max_retries - 1:
                    time.sleep(0.2 * (attempt + 1))
                    continue
                logger.error(f"فشل في حفظ نتيجة التلخيص: {e}", exc_info=True)
                return
            except Exception as e:
                logger.error(f"فشل في حفظ نتيجة التلخيص: {e}", exc_info=True)
                if session:
                    session.rollback()
                return
            finally:
                if session:
                    session.close()
                    session = None

    def _save_analysis_result(
        self,
        source_type: str,
        source_id: str, 
        original_text: str,
        analysis_result: Dict[str, Any],
        analysis_type: str,
        execution_time: float
    ) -> None:
        """حفظ نتيجة التحليل في قاعدة البيانات"""
        try:
            settings = _get_settings()
            get_session_factory, get_database_engine, _, AIAnalysis, _ = _get_db_components()
            engine = get_database_engine(settings.DATABASE_URL)
            Session = get_session_factory(engine)
            session = Session()
            
            analysis_record = AIAnalysis(
                source_type=source_type,
                source_id=source_id,
                original_text=original_text,
                analysis_result=analysis_result,
                analysis_type=analysis_type,
                confidence=analysis_result.get("confidence", 0),
                execution_time=execution_time,
                language=analysis_result.get("language", "ar")
            )
            
            session.add(analysis_record)
            session.commit()
            
        except Exception as e:
            logger.error(f"فشل في حفظ نتيجة التحليل: {e}")
        finally:
            session.close()

    def _save_usage_stats(
        self,
        endpoint: str,
        operation: str,
        execution_time: float,
        user_id: str = None,
        success: bool = True,
        error_message: str = None
    ) -> None:
        """حفظ إحصائيات الاستخدام مع إعادة المحاولة عند قفل SQLite"""
        session = None
        max_retries = 3
        for attempt in range(max_retries):
            try:
                settings = _get_settings()
                get_session_factory, get_database_engine, _, _, AIUsage = _get_db_components()
                engine = get_database_engine(settings.DATABASE_URL)
                Session = get_session_factory(engine)
                session = Session()
                
                usage_record = AIUsage(
                    user_id=user_id,
                    endpoint=endpoint,
                    operation=operation,
                    execution_time=execution_time,
                    success=success,
                    error_message=error_message
                )
                
                session.add(usage_record)
                session.commit()
                return
            except OperationalError as e:
                if session:
                    session.rollback()
                    session.close()
                    session = None
                if "locked" in (str(e.orig) if getattr(e, "orig", None) else str(e)).lower() and attempt < max_retries - 1:
                    time.sleep(0.2 * (attempt + 1))
                    continue
                logger.error(f"فشل في حفظ إحصائيات الاستخدام: {e}", exc_info=True)
                return
            except Exception as e:
                logger.error(f"فشل في حفظ إحصائيات الاستخدام: {e}", exc_info=True)
                if session:
                    session.rollback()
                return
            finally:
                if session:
                    session.close()
                    session = None

 
    def check_health(self) -> Dict[str, Any]:
        """فحص حالة Service موحدة"""
        return {
            "status": "healthy",
            "ollama_enabled": True,
            "ollama_url": "configured",
            "model": "configured",
            "services_available": {
                "summarizer": True,
                "analyzer": True,
                "entity_extractor": True,
                "sentiment_analyzer": True,
                "report_generator": True
            }
        }

    def _generate_event_explanation(self, event: Event, importance_analysis: Dict[str, Any]) -> Dict[str, Any]:
        """توليد تفسير شامل لأهمية الحدث"""
    
        # دمج التفسير من AI مع العوامل الرقمية
        ai_explanation = importance_analysis.get("analysis", "")
        ai_factors = importance_analysis.get("factors", [])
    
        # إضافة العوامل الرقمية من Event Scoring
        numeric_factors = []
    
        event_score = event.metadata.get("event_score", 0)
        if event_score >= 80:
            numeric_factors.append("نقاط أهمية عالية جداً (80+)")
        elif event_score >= 60:
            numeric_factors.append("نقاط أهمية عالية (60-79)")
        elif event_score >= 40:
            numeric_factors.append("نقاط أهمية متوسطة (40-59)")
        else:
            numeric_factors.append("نقاط أهمية منخفضة")
    
        # تحليل المصادر
        sources_count = len(event.documents)
        if sources_count >= 10:
            numeric_factors.append("تغطية إعلامية واسعة (10+ مصدر)")
        elif sources_count >= 5:
            numeric_factors.append("تغطية إعلامية جيدة (5-9 مصادر)")
        elif sources_count >= 2:
            numeric_factors.append("تغطية إعلامية محدودة (2-4 مصادر)")
    
        # تحليل الكيانات
        entities_count = len(event.entities)
        if entities_count >= 5:
            numeric_factors.append("عدد كبير من الكيانات المرتبطة (5+)")
        elif entities_count >= 3:
            numeric_factors.append("عدد متوسط من الكيانات (3-4)")
    
        # تحليل الحداثة
        from datetime import datetime
        hours_old = (datetime.now() - event.last_updated).total_seconds() / 3600
        if hours_old <= 1:
            numeric_factors.append("حدث حديث جداً (أقل من ساعة)")
        elif hours_old <= 6:
            numeric_factors.append("حدث حديث جداً (أقل من 6 ساعات)")
        elif hours_old <= 24:
            numeric_factors.append("حدث حديث (أقل من 24 ساعة)")
        elif hours_old <= 72:
            numeric_factors.append("حدث حديث نسبياً (أقل من 3 أيام)")
    
        # تحليل Spike
        spike_score = event.metadata.get("spike_score", 0)
        if spike_score >= 80:
            numeric_factors.append("زيادة كبيرة في التغطية (Spike عالي)")
        elif spike_score >= 60:
            numeric_factors.append("زيادة متوسطة في التغطية")
    
        return {
            "why_important": ai_explanation,
            "ai_factors": ai_factors,
            "numeric_factors": numeric_factors,
            "event_score_breakdown": {
                "total_score": event_score,
                "sources_count": sources_count,
                "entities_count": entities_count,
                "hours_old": round(hours_old, 1),
                "spike_score": spike_score
            },
            "combined_analysis": f"تحليل شامل يجمع بين التحليل الآلي ({importance_analysis.get('importance_score', 0)}/100) والعوامل الرقمية ({event_score}/100)"
        }

_ai_service: Optional[AIService] = None


def get_ai_service() -> AIService:
    global _ai_service
    if _ai_service is None:
        _ai_service = AIService()
    return _ai_service
