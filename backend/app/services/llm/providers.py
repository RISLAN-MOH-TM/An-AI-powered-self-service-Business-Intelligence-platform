from typing import Optional

import httpx

from app.core.config import get_settings
from app.services.llm.base import LLMGenerationResult, LLMProvider


class OllamaProvider(LLMProvider):
    provider_name = "ollama"

    def __init__(self, base_url: str, default_model: str):
        self.base_url = base_url.rstrip("/")
        self.default_model = default_model

    def generate(self, prompt: str, model: Optional[str] = None) -> LLMGenerationResult:
        selected = model or self.default_model
        url = f"{self.base_url}/api/generate"
        payload = {
            "model": selected,
            "prompt": prompt,
            "stream": False,
            "format": "json",
            "options": {"temperature": 0.0},
        }
        try:
            with httpx.Client(timeout=90.0) as client:
                resp = client.post(url, json=payload)
                resp.raise_for_status()
                data = resp.json()
        except httpx.TimeoutException as exc:
            raise RuntimeError(f"Ollama request timed out after 90s ({self.base_url}).") from exc
        except httpx.ConnectError as exc:
            raise RuntimeError(f"Could not connect to Ollama at {self.base_url}. Ensure Ollama is running.") from exc
        except httpx.HTTPStatusError as exc:
            raise RuntimeError(f"Ollama returned HTTP {exc.response.status_code}.") from exc
        return LLMGenerationResult(
            raw_text=data.get("response", ""),
            provider=self.provider_name,
            model=selected,
            tokens_used=data.get("eval_count"),
        )


class OpenAICompatibleProvider(LLMProvider):
    """Shared adapter for OpenAI-compatible hosted endpoints (Groq)."""

    def __init__(self, provider_name: str, api_url: str, api_key: str, default_model: str):
        self.provider_name = provider_name
        self.api_url = api_url
        self.api_key = api_key
        self.default_model = default_model

    def generate(self, prompt: str, model: Optional[str] = None) -> LLMGenerationResult:
        if not self.api_key:
            raise RuntimeError(f"{self.provider_name} API key is not configured on the backend.")
        selected = model or self.default_model
        if not selected:
            raise RuntimeError(f"{self.provider_name} model identifier is not configured.")
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": selected,
            "temperature": 0.0,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": "You generate strict JSON containing one safe read-only DuckDB SELECT query."},
                {"role": "user", "content": prompt},
            ],
        }
        try:
            with httpx.Client(timeout=60.0) as client:
                resp = client.post(self.api_url, headers=headers, json=payload)
                resp.raise_for_status()
                data = resp.json()
        except httpx.TimeoutException as exc:
            raise RuntimeError(f"{self.provider_name.title()} API request timed out after 60s.") from exc
        except httpx.ConnectError as exc:
            raise RuntimeError(f"Could not reach {self.provider_name.title()} API. Check network connectivity.") from exc
        except httpx.HTTPStatusError as exc:
            code = exc.response.status_code
            if code in (401, 403):
                raise RuntimeError(
                    f"{self.provider_name.title()} authentication failed (HTTP {code}). Check the configured API key."
                ) from exc
            if code == 429:
                raise RuntimeError(f"{self.provider_name.title()} rate limit reached (HTTP 429). Retry shortly.") from exc
            raise RuntimeError(f"{self.provider_name.title()} API returned HTTP {code}.") from exc
        text = data["choices"][0]["message"]["content"]
        tokens = (data.get("usage") or {}).get("total_tokens")
        return LLMGenerationResult(
            raw_text=text,
            provider=self.provider_name,
            model=selected,
            tokens_used=tokens,
        )


def get_llm_provider(provider_override: Optional[str] = None) -> LLMProvider:
    settings = get_settings()
    choice = (provider_override or settings.LLM_PROVIDER or "ollama").strip().lower()

    if choice == "ollama":
        return OllamaProvider(settings.OLLAMA_BASE_URL, settings.OLLAMA_MODEL)
    if choice == "groq":
        return OpenAICompatibleProvider(
            provider_name="groq",
            api_url="https://api.groq.com/openai/v1/chat/completions",
            api_key=settings.GROQ_API_KEY,
            default_model=settings.GROQ_MODEL,
        )

    raise ValueError(f"Unsupported LLM provider '{choice}'. Choose ollama or groq.")


def get_provider_status() -> dict:
    settings = get_settings()
    return {
        "active_provider": settings.LLM_PROVIDER,
        "providers": {
            "ollama": {"configured": True, "base_url": settings.OLLAMA_BASE_URL, "model": settings.OLLAMA_MODEL},
            "groq": {"configured": bool(settings.GROQ_API_KEY), "model": settings.GROQ_MODEL},
        },
    }
