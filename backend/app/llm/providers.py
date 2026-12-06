"""LLM provider abstractions: Gemini (Google AI Studio) and Ollama (local)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol

import httpx
from pydantic import BaseModel

from app.config import Settings


class TransientLLMError(Exception):
    """Retryable upstream error (429, 5xx, timeout, connection error)."""


@dataclass(frozen=True)
class ProviderResponse:
    """Raw structured response from an LLM provider."""

    raw_text: str
    model: str
    tokens_in: int
    tokens_out: int


class LLMProvider(Protocol):
    """Protocol implemented by every LLM backend provider."""

    def generate_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        schema: type[BaseModel],
        model: str,
        timeout_s: float,
    ) -> ProviderResponse: ...


class GeminiProvider:
    """Google Gemini API provider using google-genai structured output mode."""

    def __init__(self, api_key: str) -> None:
        if not api_key:
            raise ValueError(
                "GEMINI_API_KEY is required when LLM_PROVIDER=gemini. "
                "Add it to .env or switch to LLM_PROVIDER=ollama."
            )
        from google import genai

        self._client = genai.Client(api_key=api_key)

    def generate_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        schema: type[BaseModel],
        model: str,
        timeout_s: float,
    ) -> ProviderResponse:
        from google.genai import errors as genai_errors
        from google.genai import types

        try:
            config = types.GenerateContentConfig(
                system_instruction=system_prompt or None,
                response_mime_type="application/json",
                response_schema=schema,
                temperature=0.1,
                http_options=types.HttpOptions(timeout=int(timeout_s * 1000)),
            )
            response = self._client.models.generate_content(
                model=model,
                contents=user_prompt,
                config=config,
            )
        except genai_errors.APIError as exc:
            status = getattr(exc, "code", None) or getattr(exc, "status_code", None)
            if status in (429, 500, 502, 503, 504):
                raise TransientLLMError(f"Gemini transient API error {status}: {exc}") from exc
            raise
        except (TimeoutError, httpx.TimeoutException, httpx.TransportError) as exc:
            raise TransientLLMError(f"Gemini network/timeout error: {exc}") from exc

        usage = getattr(response, "usage_metadata", None)
        tokens_in = int(getattr(usage, "prompt_token_count", 0) or 0)
        tokens_out = int(getattr(usage, "candidates_token_count", 0) or 0)
        raw_text = getattr(response, "text", None) or ""
        return ProviderResponse(
            raw_text=raw_text,
            model=model,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
        )


class OllamaProvider:
    """Local Ollama provider using /api/chat with JSON schema enforcement."""

    def __init__(self, base_url: str) -> None:
        self._base_url = base_url.rstrip("/")

    def generate_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        schema: type[BaseModel],
        model: str,
        timeout_s: float,
    ) -> ProviderResponse:
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": user_prompt})
        payload: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "stream": False,
            "format": schema.model_json_schema(),
            "options": {"temperature": 0.1},
        }
        try:
            with httpx.Client(timeout=timeout_s) as client:
                resp = client.post(f"{self._base_url}/api/chat", json=payload)
        except (httpx.TimeoutException, httpx.TransportError) as exc:
            raise TransientLLMError(f"Ollama transport/timeout error: {exc}") from exc

        if resp.status_code in (429, 500, 502, 503, 504):
            raise TransientLLMError(f"Ollama transient HTTP {resp.status_code}")
        resp.raise_for_status()
        data = resp.json()
        raw_text = data.get("message", {}).get("content", "")
        return ProviderResponse(
            raw_text=raw_text,
            model=model,
            tokens_in=int(data.get("prompt_eval_count", 0) or 0),
            tokens_out=int(data.get("eval_count", 0) or 0),
        )


def build_llm_provider(settings: Settings) -> LLMProvider:
    """Instantiate the configured real LLM provider."""
    if settings.llm_provider == "gemini":
        return GeminiProvider(api_key=settings.gemini_api_key)
    if settings.llm_provider == "ollama":
        return OllamaProvider(base_url=settings.ollama_base_url)
    raise ValueError(f"Unsupported LLM_PROVIDER: {settings.llm_provider}")
