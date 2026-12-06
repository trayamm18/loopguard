"""Single unified LLM client with cache, retry/backoff, budget, validation, and logging."""

from __future__ import annotations

import hashlib
import json
import logging
import random
import time
from collections.abc import Callable
from datetime import datetime, timezone
from typing import TypeVar

from pydantic import BaseModel, ValidationError
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.db.models import AgentStep, LLMCache, LLMDailyUsage
from app.llm.providers import LLMProvider, ProviderResponse, TransientLLMError, build_llm_provider

logger = logging.getLogger("loopguard.llm")

SchemaT = TypeVar("SchemaT", bound=BaseModel)


class LLMBudgetExceededError(Exception):
    """Raised when the daily LLM call budget has been exhausted."""


class LLMOutputValidationError(Exception):
    """Raised when LLM output fails schema or semantic validation after retry."""


def _today_utc_str() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def compute_hash(text: str) -> str:
    """Compute stable SHA-256 hex digest."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class LLMClient:
    """Centralized LLM gateway enforcing cache, retries, daily budget, and validation."""

    def __init__(
        self,
        settings: Settings | None = None,
        provider: LLMProvider | None = None,
    ) -> None:
        self._settings = settings or get_settings()
        self._provider = provider or build_llm_provider(self._settings)

    @property
    def active_model(self) -> str:
        if self._settings.llm_provider == "ollama":
            return self._settings.ollama_model or self._settings.llm_model
        return self._settings.llm_model

    def is_budget_exhausted(self, db: Session) -> bool:
        """Return True if today's LLM call budget is exhausted."""
        usage = db.get(LLMDailyUsage, _today_utc_str())
        if usage is None:
            return False
        return usage.calls_count >= self._settings.llm_daily_budget

    def get_budget_status(self, db: Session) -> dict[str, int | bool | str]:
        """Return current daily LLM usage and budget status."""
        today = _today_utc_str()
        usage = db.get(LLMDailyUsage, today)
        used = usage.calls_count if usage else 0
        limit = self._settings.llm_daily_budget
        return {
            "date": today,
            "calls_used": used,
            "daily_budget": limit,
            "paused": used >= limit,
        }

    def _increment_budget(self, db: Session, tokens_in: int, tokens_out: int) -> None:
        today = _today_utc_str()
        usage = db.get(LLMDailyUsage, today)
        if usage is None:
            usage = LLMDailyUsage(
                usage_date=today,
                calls_count=1,
                tokens_in=tokens_in,
                tokens_out=tokens_out,
            )
            db.add(usage)
        else:
            usage.calls_count += 1
            usage.tokens_in += tokens_in
            usage.tokens_out += tokens_out
        db.flush()

    def _call_with_retry(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        schema: type[SchemaT],
    ) -> ProviderResponse:
        max_attempts = max(1, self._settings.llm_max_retries)
        last_exc: Exception | None = None
        for attempt in range(max_attempts):
            try:
                return self._provider.generate_json(
                    system_prompt=system_prompt,
                    user_prompt=user_prompt,
                    schema=schema,
                    model=self.active_model,
                    timeout_s=self._settings.llm_timeout_s,
                )
            except TransientLLMError as exc:
                last_exc = exc
                if attempt + 1 >= max_attempts:
                    break
                delay = (0.5 * (2**attempt)) + random.uniform(0.0, 0.25)
                time.sleep(delay)
        assert last_exc is not None
        raise last_exc

    def generate_structured(
        self,
        *,
        db: Session,
        step_name: str,
        prompt_version: str,
        system_prompt: str,
        user_prompt: str,
        schema: type[SchemaT],
        incident_id: int | None = None,
        extra_validator: Callable[[SchemaT], None] | None = None,
    ) -> tuple[SchemaT, dict[str, object]]:
        """Call LLM (or cache), validate against Pydantic schema, and log agent_step.

        Invalid output is retried once; if still invalid, raises LLMOutputValidationError.
        """
        cache_material = (
            f"{prompt_version}|{self.active_model}|{schema.__name__}|{system_prompt}|{user_prompt}"
        )
        cache_key = compute_hash(cache_material)
        input_hash = compute_hash(user_prompt)

        cached_row = db.query(LLMCache).filter(LLMCache.cache_key == cache_key).one_or_none()
        if cached_row is not None:
            try:
                validated = schema.model_validate(cached_row.response_json)
                if extra_validator is not None:
                    extra_validator(validated)
                meta = {
                    "model": cached_row.model,
                    "tokens_in": cached_row.tokens_in,
                    "tokens_out": cached_row.tokens_out,
                    "latency_ms": 0,
                    "cached": True,
                }
                self._record_step(
                    db=db,
                    incident_id=incident_id,
                    step_name=step_name,
                    prompt_version=prompt_version,
                    input_hash=input_hash,
                    output=validated.model_dump(),
                    model=cached_row.model,
                    tokens_in=cached_row.tokens_in,
                    tokens_out=cached_row.tokens_out,
                    latency_ms=0,
                    cached=True,
                    error=None,
                )
                return validated, meta
            except (ValidationError, ValueError):
                # Corrupt or incompatible cache entry; ignore and recompute
                db.delete(cached_row)
                db.flush()

        if self.is_budget_exhausted(db):
            err_msg = "Daily LLM call budget exhausted"
            self._record_step(
                db=db,
                incident_id=incident_id,
                step_name=step_name,
                prompt_version=prompt_version,
                input_hash=input_hash,
                output={},
                model=self.active_model,
                tokens_in=0,
                tokens_out=0,
                latency_ms=0,
                cached=False,
                error=err_msg,
            )
            raise LLMBudgetExceededError(err_msg)

        started = time.perf_counter()
        last_validation_err = ""
        total_in = 0
        total_out = 0
        used_model = self.active_model

        for parse_attempt in range(2):  # initial attempt + 1 schema validation retry
            if self.is_budget_exhausted(db):
                raise LLMBudgetExceededError("Daily LLM call budget exhausted during retry")

            attempt_prompt = user_prompt
            if parse_attempt == 1 and last_validation_err:
                attempt_prompt = (
                    f"{user_prompt}\n\n"
                    f"Previous output failed validation ({last_validation_err}). "
                    f"Return ONLY valid JSON matching the schema."
                )

            resp = self._call_with_retry(
                system_prompt=system_prompt,
                user_prompt=attempt_prompt,
                schema=schema,
            )
            used_model = resp.model
            total_in += resp.tokens_in
            total_out += resp.tokens_out
            self._increment_budget(db, resp.tokens_in, resp.tokens_out)

            try:
                parsed = json.loads(resp.raw_text)
                validated = schema.model_validate(parsed)
                if extra_validator is not None:
                    extra_validator(validated)
            except (json.JSONDecodeError, ValidationError, ValueError) as exc:
                last_validation_err = str(exc)
                logger.warning(
                    "LLM output validation failed",
                    extra={
                        "incident_id": incident_id,
                        "step": step_name,
                        "attempt": parse_attempt + 1,
                        "error": last_validation_err,
                    },
                )
                continue

            latency_ms = int((time.perf_counter() - started) * 1000)
            db.add(
                LLMCache(
                    cache_key=cache_key,
                    prompt_version=prompt_version,
                    model=used_model,
                    response_json=validated.model_dump(),
                    tokens_in=total_in,
                    tokens_out=total_out,
                )
            )
            db.flush()
            self._record_step(
                db=db,
                incident_id=incident_id,
                step_name=step_name,
                prompt_version=prompt_version,
                input_hash=input_hash,
                output=validated.model_dump(),
                model=used_model,
                tokens_in=total_in,
                tokens_out=total_out,
                latency_ms=latency_ms,
                cached=False,
                error=None,
            )
            return validated, {
                "model": used_model,
                "tokens_in": total_in,
                "tokens_out": total_out,
                "latency_ms": latency_ms,
                "cached": False,
            }

        latency_ms = int((time.perf_counter() - started) * 1000)
        self._record_step(
            db=db,
            incident_id=incident_id,
            step_name=step_name,
            prompt_version=prompt_version,
            input_hash=input_hash,
            output={},
            model=used_model,
            tokens_in=total_in,
            tokens_out=total_out,
            latency_ms=latency_ms,
            cached=False,
            error=last_validation_err,
        )
        raise LLMOutputValidationError(
            f"LLM output failed validation after retry: {last_validation_err}"
        )

    def _record_step(
        self,
        *,
        db: Session,
        incident_id: int | None,
        step_name: str,
        prompt_version: str,
        input_hash: str,
        output: dict[str, object],
        model: str,
        tokens_in: int,
        tokens_out: int,
        latency_ms: int,
        cached: bool,
        error: str | None,
    ) -> None:
        if incident_id is None:
            return
        db.add(
            AgentStep(
                incident_id=incident_id,
                step_name=step_name,
                prompt_version=prompt_version,
                input_hash=input_hash,
                output=output,
                model=model,
                tokens_in=tokens_in,
                tokens_out=tokens_out,
                latency_ms=latency_ms,
                cached=cached,
                error=error,
            )
        )
        db.flush()
