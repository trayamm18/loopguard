"""Embedding providers: Google Gemini API and local sentence-transformers."""

from __future__ import annotations

from typing import Protocol

from app.config import Settings, get_settings


class EmbeddingProvider(Protocol):
    """Protocol for computing fixed-dimension embeddings."""

    def embed(self, text: str) -> list[float]: ...


class GeminiEmbeddingProvider:
    """Google Gemini embedding provider with configurable output dimensionality."""

    def __init__(self, api_key: str, model: str, dim: int) -> None:
        if not api_key:
            raise ValueError(
                "GEMINI_API_KEY is required when EMBED_PROVIDER=gemini. "
                "Add it to .env or switch to EMBED_PROVIDER=local."
            )
        from google import genai

        self._client = genai.Client(api_key=api_key)
        self._model = model
        self._dim = dim

    def embed(self, text: str) -> list[float]:
        from google.genai import types

        resp = self._client.models.embed_content(
            model=self._model,
            contents=text,
            config=types.EmbedContentConfig(output_dimensionality=self._dim),
        )
        embeddings = getattr(resp, "embeddings", None) or []
        if not embeddings:
            raise RuntimeError("Empty embedding response from Gemini")
        return list(embeddings[0].values)


class LocalEmbeddingProvider:
    """Local sentence-transformers provider (all-MiniLM-L6-v2, 384-d padded to EMBED_DIM)."""

    def __init__(self, dim: int) -> None:
        from sentence_transformers import SentenceTransformer

        self._model = SentenceTransformer("all-MiniLM-L6-v2")
        self._dim = dim

    def embed(self, text: str) -> list[float]:
        values = [float(x) for x in self._model.encode(text, normalize_embeddings=True)]
        if len(values) < self._dim:
            values.extend([0.0] * (self._dim - len(values)))
        elif len(values) > self._dim:
            values = values[: self._dim]
        return values


def get_embedding_provider(settings: Settings | None = None) -> EmbeddingProvider:
    """Instantiate real embedding provider from settings (fails loudly if unconfigured)."""
    cfg = settings or get_settings()
    if cfg.embed_provider == "gemini":
        return GeminiEmbeddingProvider(
            api_key=cfg.gemini_api_key,
            model=cfg.embed_model,
            dim=cfg.embed_dim,
        )
    if cfg.embed_provider == "local":
        return LocalEmbeddingProvider(dim=cfg.embed_dim)
    raise ValueError(f"Unsupported EMBED_PROVIDER: {cfg.embed_provider}")
