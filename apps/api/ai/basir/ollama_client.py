"""
Ollama API Client
عميل API لـ Ollama
"""

import logging
import time
from typing import Dict, List, Optional, Any

logger = logging.getLogger(__name__)


class OllamaClient:
    """عميل API لـ Ollama"""

    def __init__(
        self,
        base_url: Optional[str] = None,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        timeout: int = 30,
        max_retries: int = 3,
        retry_delay: float = 1.5,
    ):
        from configs.settings import settings
        # Prefer the unified AI_* settings; fall back to legacy OLLAMA_* for compatibility.
        self.base_url = (
            base_url
            or getattr(settings, "AI_BASE_URL", None)
            or getattr(settings, "OLLAMA_API_URL", None)
            or "http://localhost:11434"
        )
        self.api_key = (
            api_key
            or getattr(settings, "OPENAI_API_KEY", None)
            or getattr(settings, "OLLAMA_API_KEY", None)
        )
        self.model = (
            model
            or getattr(settings, "AI_MODEL", None)
            or getattr(settings, "OLLAMA_MODEL", None)
            or "phi"
        )
        self.timeout = (
            timeout
            or getattr(settings, "AI_TIMEOUT", None)
            or getattr(settings, "OLLAMA_TIMEOUT", 30)
        )

        # Enabled gate: keep legacy switch, but disable automatically if provider != ollama
        provider = getattr(settings, "AI_PROVIDER", "ollama")
        self.enabled = bool(getattr(settings, "OLLAMA_ENABLED", True)) and provider == "ollama"

        self.max_retries = max_retries
        self.retry_delay = retry_delay

        self.base_url = self.base_url.rstrip("/")

        # Accept both cloud base URL styles:
        # - https://ollama.com
        # - https://ollama.com/api  (docs often mention this)
        if "ollama.com" in self.base_url and self.base_url.endswith("/api"):
            self.base_url = self.base_url[:-4].rstrip("/")

        logger.info(
            f"Ollama Client initialized | URL={self.base_url} | Model={self.model}"
        )

    def _get_headers(self) -> Dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    def _make_request(
        self,
        endpoint: str,
        method: str = "POST",
        data: Optional[Dict] = None,
        params: Optional[Dict] = None,
    ) -> Dict[str, Any]:
        import requests

        if not self.enabled:
            raise RuntimeError("Ollama غير مفعّل من الإعدادات أو AI_PROVIDER ليس ollama")

        url = f"{self.base_url}{endpoint if endpoint.startswith('/') else '/' + endpoint}"
        headers = self._get_headers()

        last_error = None

        for attempt in range(1, self.max_retries + 1):
            try:
                response = (
                    requests.post(
                        url, json=data, params=params, headers=headers, timeout=self.timeout
                    )
                    if method == "POST"
                    else requests.get(
                        url, params=params, headers=headers, timeout=self.timeout
                    )
                )

                response.raise_for_status()
                try:
                    return response.json()
                except ValueError as e:
                    # Non-JSON responses happen when URL is wrong (e.g. HTML) or upstream proxies.
                    snippet = (response.text or "")[:500].replace("\n", " ")
                    raise RuntimeError(f"Invalid JSON from Ollama | URL: {url} | Body: {snippet}") from e

            except requests.exceptions.Timeout as e:
                last_error = e
                logger.warning(
                    f"⏱️ Ollama timeout (attempt {attempt}/{self.max_retries}) | "
                    f"URL: {url} | Timeout: {self.timeout}s"
                )

            except requests.exceptions.RequestException as e:
                last_error = e
                logger.warning(
                    f"❌ Ollama request failed (attempt {attempt}/{self.max_retries}) | "
                    f"URL: {url} | Error: {str(e)}"
                )

            if attempt < self.max_retries:
                time.sleep(self.retry_delay * attempt)

        logger.error(
            f"🚫 Failed to connect to Ollama after {self.max_retries} attempts | "
            f"URL: {url} | Last error: {str(last_error)}"
        )
        raise RuntimeError("فشل الاتصال بـ Ollama بعد عدة محاولات") from last_error

    def generate(
        self,
        prompt: str,
        system: Optional[str] = None,
        temperature: float = 0.3,
        max_tokens: Optional[int] = None,
    ) -> str:

        # Thinking controls:
        # - For GPT-OSS: set think="low|medium|high" (booleans are ignored)
        # - For most other models: think can be boolean
        try:
            from configs.settings import settings
            default_think = getattr(settings, "AI_THINK", False)
            gpt_oss_level = getattr(settings, "AI_GPT_OSS_THINK_LEVEL", "low")
        except Exception:
            default_think = False
            gpt_oss_level = "low"

        model_lc = (self.model or "").lower()
        think_value: Any = default_think
        if "gpt-oss" in model_lc:
            think_value = gpt_oss_level or "low"

        payload_generate = {
            "model": self.model,
            "prompt": prompt,
            "options": {"temperature": temperature},
            "think": think_value,
            "stream": False,
        }

        if system:
            payload_generate["system"] = system

        if max_tokens:
            payload_generate["options"]["num_predict"] = max_tokens

        try:
            # Empty response can happen intermittently on cloud gateways.
            # We'll retry a couple of times (fast) before falling back.
            try:
                from configs.settings import settings
                empty_retries = int(getattr(settings, "AI_EMPTY_RESPONSE_RETRIES", 2))
                empty_retry_delay = float(getattr(settings, "AI_EMPTY_RESPONSE_RETRY_DELAY", 0.6))
            except Exception:
                empty_retries = 2
                empty_retry_delay = 0.6

            last_generate: Dict[str, Any] = {}
            last_chat: Dict[str, Any] = {}

            for attempt in range(1, max(1, empty_retries) + 1):
                # Prefer /api/chat (recommended for both local + cloud)
                payload_chat: Dict[str, Any] = {
                    "model": self.model,
                    "messages": [],
                    "think": think_value,
                    "stream": False,
                }
                if system:
                    payload_chat["messages"].append({"role": "system", "content": system})
                payload_chat["messages"].append({"role": "user", "content": prompt})

                # Options: supported by local; cloud may ignore.
                payload_chat["options"] = {"temperature": temperature}
                if max_tokens:
                    payload_chat["options"]["num_predict"] = max_tokens

                last_chat = self._make_request("/api/chat", data=payload_chat)
                msg = (last_chat.get("message") or {}) if isinstance(last_chat, dict) else {}
                chat_content = (msg.get("content") or "").strip()
                if chat_content:
                    logger.debug(f"✅ Ollama generation successful (/api/chat) | Length: {len(chat_content)}")
                    return chat_content

                # Fallback to /api/generate (some models/gateways)
                last_generate = self._make_request("/api/generate", data=payload_generate)
                resp_text = (last_generate.get("response") or "").strip()
                if resp_text:
                    logger.debug(f"✅ Ollama generation successful (/api/generate) | Length: {len(resp_text)}")
                    return resp_text

                # Surface upstream error fields if present
                if isinstance(last_chat, dict) and last_chat.get("error"):
                    raise RuntimeError(f"Ollama chat error: {last_chat.get('error')}")
                if isinstance(last_generate, dict) and last_generate.get("error"):
                    raise RuntimeError(f"Ollama generate error: {last_generate.get('error')}")

                if attempt < max(1, empty_retries):
                    time.sleep(empty_retry_delay)

            # Helpful diagnostics (without dumping prompts)
            try:
                gen_done = last_generate.get("done_reason") if isinstance(last_generate, dict) else None
                chat_done = last_chat.get("done_reason") if isinstance(last_chat, dict) else None
                gen_thinking_len = len((last_generate.get("thinking") or "")) if isinstance(last_generate, dict) else 0
                chat_msg_len = len((((last_chat.get("message") or {}).get("content")) or "")) if isinstance(last_chat, dict) else 0
            except Exception:
                gen_done = chat_done = None
                gen_thinking_len = chat_msg_len = 0

            logger.error(
                "❌ Ollama returned empty response from both endpoints | "
                f"chat_done={chat_done} chat_msg_len={chat_msg_len} | "
                f"gen_done={gen_done} gen_thinking_len={gen_thinking_len} | "
                f"think={think_value} | "
                f"generate_keys={list(last_generate.keys()) if isinstance(last_generate, dict) else []} | "
                f"chat_keys={list(last_chat.keys()) if isinstance(last_chat, dict) else []}"
            )
            raise RuntimeError("Ollama returned empty response")
    
        except Exception as e:
            logger.error(
                f"❌ Ollama generation failed | Model: {self.model} | "
                f"Prompt length: {len(prompt)} | Error: {str(e)}",
                exc_info=True
            )
            raise

    def check_health(self) -> bool:
        try:
            self._make_request("/api/tags", method="GET")
            return True
        except Exception:
            return False

    def list_models(self) -> List[Dict[str, Any]]:
        """
        الحصول على قائمة النماذج المتاحة من Ollama
        """
        response = self._make_request("/api/tags", method="GET")
        return response.get("models", [])


_ollama_client_instance: Optional[OllamaClient] = None


def get_ollama_client() -> OllamaClient:
    global _ollama_client_instance
    if _ollama_client_instance is None:
        _ollama_client_instance = OllamaClient()
    return _ollama_client_instance
