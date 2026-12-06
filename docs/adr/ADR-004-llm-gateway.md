# ADR-004: Single LLM Gateway with Cache, Budget, and Provider Abstraction

- **Status:** Accepted
- **Context:** Free-tier LLM APIs (Google Gemini) have strict RPM/RPD limits, and regulated customers may require on-premise models (Ollama) for data residency.
- **Decision:** Route every LLM call through `app/llm/client.py` (`LLMClient`) with provider adapters (`GeminiProvider`, `OllamaProvider`, `MockLLMProvider`), persistent DB response caching, retry with exponential backoff + jitter, daily call budget (`LLM_DAILY_BUDGET`), and single-retry Pydantic validation.
- **Consequences:** Repeat inputs consume zero quota, quota exhaustion degrades gracefully to queued waiting ("AI paused"), and switching providers is a config-only change.
