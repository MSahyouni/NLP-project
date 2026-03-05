"""
AI Client - عميل موحد لـ Ollama و OpenAI
Unified AI Client for Ollama and OpenAI
"""
from __future__ import annotations

import json
import logging
import time
from typing import Any, Dict, Optional, Type, TypeVar
from enum import Enum

import requests
from pydantic import BaseModel, ValidationError

from core.ai.schemas import AIProviderConfig

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)


class AIErrorType(Enum):
    """أنواع أخطاء AI"""
    NETWORK_ERROR = "network_error"
    TIMEOUT = "timeout"
    INVALID_RESPONSE = "invalid_response"
    VALIDATION_ERROR = "validation_error"
    RATE_LIMIT = "rate_limit"
    BUDGET_EXCEEDED = "budget_exceeded"
    UNKNOWN = "unknown"


class AIError(RuntimeError):
    """خطأ في استدعاء AI"""
    def __init__(self, message: str, error_type: AIErrorType = AIErrorType.UNKNOWN):
        super().__init__(message)
        self.error_type = error_type
        self.message = message


def _extract_json(text: str) -> str:
    """
    استخراج JSON من النص (حتى لو كان هناك نص إضافي)
    Tries to extract a JSON object from a model output that may contain stray text.
    """
    text = text.strip()
    if not text:
        raise AIError("Model output did not contain JSON object.")

    if text.startswith("```"):
        lines = text.splitlines()
        if len(lines) >= 3 and lines[0].startswith("```") and lines[-1].strip() == "```":
            text = "\n".join(lines[1:-1]).strip()
            if text.lower().startswith("json"):
                text = text[4:].lstrip()

    decoder = json.JSONDecoder()
    for idx, ch in enumerate(text):
        if ch not in "[{":
            continue
        try:
            parsed, end = decoder.raw_decode(text[idx:])
        except json.JSONDecodeError:
            continue
        if isinstance(parsed, dict):
            return text[idx : idx + end].strip()
        if isinstance(parsed, list) and parsed and isinstance(parsed[0], dict):
            return json.dumps(parsed[0], ensure_ascii=False)

    # best-effort: find first '{' and last '}'
    i = text.find("{")
    j = text.rfind("}")
    if i != -1 and j != -1 and j > i:
        return text[i : j + 1]
    raise AIError("Model output did not contain JSON object.")


def _repair_truncated_json(payload: str) -> Optional[str]:
    """
    محاولة إصلاح JSON مقطوع (استجابة نموذج طويلة).
    يحاول موازنة الأقواس؛ إذا فشل (قطع داخل سلسلة) يقتطع عند آخر عنصر مكتمل.
    """
    if not payload or not payload.strip():
        return None
    s = payload.strip()
    if s.endswith(","):
        s = s[:-1]
    open_braces = s.count("{") - s.count("}")
    open_brackets = s.count("[") - s.count("]")
    if open_brackets < 0 or open_braces < 0:
        return None
    candidate = s + "]" * open_brackets + "}" * open_braces
    try:
        json.loads(candidate)
        return candidate
    except json.JSONDecodeError:
        pass
    # اقتطاع عند آخر }, أو ], (عنصر مكتمل) ثم إغلاق
    for sep in ("},", "],"):
        idx = s.rfind(sep)
        if idx != -1:
            truncated = s[: idx + len(sep)].rstrip().rstrip(",")
            ob = truncated.count("{") - truncated.count("}")
            obr = truncated.count("[") - truncated.count("]")
            if obr >= 0 and ob >= 0:
                repaired = truncated + "]" * obr + "}" * ob
                try:
                    json.loads(repaired)
                    return repaired
                except json.JSONDecodeError:
                    continue
    return None


class AIClient:
    """عميل AI موحد لـ Ollama و OpenAI"""
    
    def __init__(self, cfg: AIProviderConfig):
        self.cfg = cfg
        # آخر استخدام من استجابة المزود (tokens_used, cost_usd) — يُملأ بعد _call
        self._last_usage: Optional[Dict[str, Any]] = None

    def generate_json(
        self, 
        *, 
        system: str, 
        user: str, 
        out_model: Type[T],
        allow_fallback: bool = True
    ) -> T:
        """
        توليد JSON من AI مع validation
        
        Args:
            system: System prompt
            user: User prompt
            out_model: Pydantic model class للنتيجة
            allow_fallback: السماح بـ Fallback Mode
        
        Returns:
            Validated Pydantic model instance
        
        Raises:
            AIError: إذا فشل AI و allow_fallback=False
        """
        last_err: Optional[Exception] = None
        last_error_type = AIErrorType.UNKNOWN
        
        for attempt in range(self.cfg.max_retries + 1):
            try:
                self._last_usage = None
                raw = self._call(system=system, user=user)
                payload = _extract_json(raw)
                try:
                    data = json.loads(payload)
                except json.JSONDecodeError as e:
                    # محاولة إصلاح JSON مقطوع (استجابة طويلة من النموذج)
                    repaired = _repair_truncated_json(payload)
                    if repaired:
                        try:
                            data = json.loads(repaired)
                            logger.info("Repaired truncated JSON from AI response (pos ~%s)", getattr(e, "pos", "?"))
                        except json.JSONDecodeError:
                            raise e
                    else:
                        raise e
                return out_model.model_validate(data)
            except requests.Timeout as e:
                last_err = e
                last_error_type = AIErrorType.TIMEOUT
                logger.warning(f"AI call attempt {attempt + 1} failed: Timeout")
            except requests.RequestException as e:
                last_err = e
                last_error_type = AIErrorType.NETWORK_ERROR
                logger.warning(f"AI call attempt {attempt + 1} failed: Network error: {e}")
            except json.JSONDecodeError as e:
                last_err = e
                last_error_type = AIErrorType.INVALID_RESPONSE
                logger.warning(f"AI call attempt {attempt + 1} failed: Invalid JSON: {e}")
            except ValidationError as e:
                last_err = e
                last_error_type = AIErrorType.VALIDATION_ERROR
                logger.warning(f"AI call attempt {attempt + 1} failed: Validation error: {e}")
            except AIError as e:
                last_err = e
                last_error_type = e.error_type
                logger.warning(f"AI call attempt {attempt + 1} failed: {e}")
            except Exception as e:
                last_err = e
                last_error_type = AIErrorType.UNKNOWN
                logger.warning(f"AI call attempt {attempt + 1} failed: Unknown error: {e}")
            
            if attempt >= self.cfg.max_retries:
                break
            time.sleep(0.25 * (attempt + 1))
        
        logger.error(f"AI generate_json failed after {self.cfg.max_retries + 1} attempts: {last_err}")
        
        # إذا كان Fallback مسموح، نرفع خطأ typed للتعامل معه
        if allow_fallback:
            raise AIError(f"AI generate_json failed: {last_err}", last_error_type)
        else:
            raise AIError(f"AI generate_json failed: {last_err}", last_error_type)

    def _call(self, *, system: str, user: str) -> str:
        """استدعاء AI حسب Provider"""
        if self.cfg.provider == "ollama":
            return self._call_ollama(system=system, user=user)
        if self.cfg.provider == "openai":
            return self._call_openai(system=system, user=user)
        raise AIError(f"Unsupported provider: {self.cfg.provider}")

    def _call_ollama(self, *, system: str, user: str) -> str:
        """استدعاء Ollama API (Local أو Cloud)"""
        base_url = self.cfg.base_url.rstrip("/")
        
        # Ollama Cloud يستخدم /api/chat مع API key
        # Ollama Local يستخدم /api/chat بدون API key (عادة)
        url = base_url + "/api/chat"
        
        headers = {
            "Content-Type": "application/json",
        }
        if self.cfg.api_key:
            headers["Authorization"] = f"Bearer {self.cfg.api_key}"
        
        body = {
            "model": self.cfg.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "stream": False,
        }
        
        # إضافة options فقط لـ Local (Cloud قد لا يدعمها)
        if "localhost" in base_url or "127.0.0.1" in base_url:
            body["options"] = {
                "temperature": 0.2,
                "num_ctx": 4096,
            }
        else:
            body["temperature"] = 0.2
        
        r = requests.post(url, json=body, headers=headers, timeout=self.cfg.timeout_s)
        r.raise_for_status()
        js = r.json()
        
        # Ollama returns: {"message":{"content":"..."}, "eval_count": N, "prompt_eval_count": M}
        msg = js.get("message", {}) or {}
        content = msg.get("content", "") or ""
        prompt_eval = js.get("prompt_eval_count")
        eval_count = js.get("eval_count")
        total = None
        if eval_count is not None:
            total = int(eval_count) + (int(prompt_eval) if prompt_eval is not None else 0)
        self._last_usage = {"tokens_used": total, "cost_usd": None} if total is not None else None
        
        if not content:
            raise AIError("Ollama returned empty response")
        return content

    def _call_openai(self, *, system: str, user: str) -> str:
        """استدعاء OpenAI API"""
        if not self.cfg.api_key:
            raise AIError("OPENAI_API_KEY is required for provider=openai")

        url = "https://api.openai.com/v1/chat/completions"
        headers = {"Authorization": f"Bearer {self.cfg.api_key}"}
        body = {
            "model": self.cfg.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "temperature": 0.2,
        }
        r = requests.post(url, headers=headers, json=body, timeout=self.cfg.timeout_s)
        r.raise_for_status()
        js = r.json()
        usage = js.get("usage", {}) or {}
        total_tokens = usage.get("total_tokens")
        self._last_usage = (
            {"tokens_used": total_tokens, "cost_usd": None}  # cost يمكن حسابه لاحقاً من pricing
            if total_tokens is not None else None
        )
        choices = js.get("choices", [])
        if not choices:
            raise AIError("OpenAI returned no choices")
        return choices[0]["message"]["content"]


# Convenience helpers (used by your event/alert modules)
from core.ai.schemas import AISummaryEvent, AIExplainAlert, AIBrief  # noqa
from core.ai.prompts import build_event_summary_prompt, build_alert_explain_prompt, build_brief_prompt  # noqa


def summarize_event(cfg: AIProviderConfig, context: Dict[str, Any]) -> AISummaryEvent:
    """تلخيص حدث"""
    client = AIClient(cfg)
    p = build_event_summary_prompt(context)
    return client.generate_json(system=p["system"], user=p["user"], out_model=AISummaryEvent)


def explain_alert(cfg: AIProviderConfig, context: Dict[str, Any]) -> AIExplainAlert:
    """تفسير تنبيه"""
    client = AIClient(cfg)
    p = build_alert_explain_prompt(context)
    return client.generate_json(system=p["system"], user=p["user"], out_model=AIExplainAlert)


def build_brief(cfg: AIProviderConfig, context: Dict[str, Any]) -> AIBrief:
    """بناء تقرير موجز"""
    client = AIClient(cfg)
    p = build_brief_prompt(context)
    return client.generate_json(system=p["system"], user=p["user"], out_model=AIBrief)


# Backward compatibility - Legacy Gateway (deprecated, use new client instead)
_gateway_instance: Optional[Any] = None


def get_ai_gateway():
    """Legacy gateway - deprecated, use AIClient instead"""
    global _gateway_instance
    if _gateway_instance is None:
        from core.ai.ollama_client import get_ollama_client
        _gateway_instance = get_ollama_client()
    return _gateway_instance


def ai_generate(prompt: str, system_prompt: Optional[str] = None, model: Optional[str] = None, **kwargs) -> str:
    """Legacy function - deprecated, use AIClient instead"""
    gateway = get_ai_gateway()
    response = gateway.generate(
        prompt=prompt,
        system_prompt=system_prompt,
        model=model,
        **kwargs
    )
    return response.content
