"""Application configuration loaded exclusively from environment variables."""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings for LoopGuard API, worker, and evals."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = Field(default="dev", alias="APP_ENV")
    database_url: str = Field(
        default="postgresql+psycopg://loopguard:loopguard@localhost:5432/loopguard",
        alias="DATABASE_URL",
    )

    jwt_secret: str = Field(default="dev-only-jwt-secret-change-me-32chars", alias="JWT_SECRET")
    jwt_expire_minutes: int = Field(default=60, alias="JWT_EXPIRE_MINUTES")
    webhook_secret: str = Field(default="dev-only-webhook-secret", alias="WEBHOOK_SECRET")

    llm_provider: Literal["gemini", "ollama"] = Field(
        default="gemini",
        alias="LLM_PROVIDER",
    )
    llm_model: str = Field(default="gemini-2.5-flash", alias="LLM_MODEL")
    gemini_api_key: str = Field(default="", alias="GEMINI_API_KEY")
    ollama_base_url: str = Field(default="http://localhost:11434", alias="OLLAMA_BASE_URL")
    ollama_model: str = Field(default="llama3.2", alias="OLLAMA_MODEL")
    llm_timeout_s: float = Field(default=30.0, alias="LLM_TIMEOUT_S")
    llm_max_retries: int = Field(default=3, alias="LLM_MAX_RETRIES")
    llm_daily_budget: int = Field(default=200, alias="LLM_DAILY_BUDGET")

    embed_provider: Literal["gemini", "local"] = Field(
        default="gemini",
        alias="EMBED_PROVIDER",
    )
    embed_model: str = Field(default="gemini-embedding-001", alias="EMBED_MODEL")
    embed_dim: int = Field(default=768, alias="EMBED_DIM")

    auto_threshold: float = Field(default=0.80, alias="AUTO_THRESHOLD")
    min_sim: float = Field(default=0.55, alias="MIN_SIM")
    manual_minutes_per_ticket: int = Field(default=12, alias="MANUAL_MINUTES_PER_TICKET")

    approval_token_secret: str = Field(
        default="dev-only-approval-secret-change-me",
        alias="APPROVAL_TOKEN_SECRET",
    )
    approval_token_ttl_min: int = Field(default=30, alias="APPROVAL_TOKEN_TTL_MIN")
    public_api_base_url: str = Field(default="http://localhost:8000", alias="PUBLIC_API_BASE_URL")
    ntfy_base_url: str = Field(default="https://ntfy.sh", alias="NTFY_BASE_URL")
    ntfy_topic: str = Field(default="", alias="NTFY_TOPIC")

    github_token: str = Field(default="", alias="GITHUB_TOKEN")
    github_repo: str = Field(default="", alias="GITHUB_REPO")

    seed_admin_email: str = Field(default="admin@loopguard.local", alias="SEED_ADMIN_EMAIL")
    seed_admin_password: str = Field(default="admin-dev-pass", alias="SEED_ADMIN_PASSWORD")
    seed_reviewer_email: str = Field(
        default="reviewer@loopguard.local",
        alias="SEED_REVIEWER_EMAIL",
    )
    seed_reviewer_password: str = Field(
        default="reviewer-dev-pass",
        alias="SEED_REVIEWER_PASSWORD",
    )

    cors_origins: str = Field(
        default="http://localhost:5173,http://localhost:3000",
        alias="CORS_ORIGINS",
    )

    tool_max_calls_per_incident: int = Field(default=4, alias="TOOL_MAX_CALLS_PER_INCIDENT")
    tool_max_seconds_per_incident: float = Field(
        default=30.0,
        alias="TOOL_MAX_SECONDS_PER_INCIDENT",
    )
    worker_poll_interval_s: float = Field(default=1.5, alias="WORKER_POLL_INTERVAL_S")
    job_max_attempts: int = Field(default=5, alias="JOB_MAX_ATTEMPTS")
    embedded_worker: bool = Field(default=False, alias="EMBEDDED_WORKER")

    @model_validator(mode="after")
    def _reject_default_secrets_in_production(self) -> Settings:
        if self.app_env.strip().lower() in ("production", "prod"):
            insecure: dict[str, tuple[str, set[str]]] = {
                "jwt_secret": (
                    "JWT_SECRET",
                    {
                        "",
                        "dev-only-jwt-secret-change-me-32chars",
                        "change-me-in-dev-use-32-plus-chars",
                    },
                ),
                "webhook_secret": (
                    "WEBHOOK_SECRET",
                    {"", "dev-only-webhook-secret", "change-me-webhook-secret"},
                ),
                "approval_token_secret": (
                    "APPROVAL_TOKEN_SECRET",
                    {"", "dev-only-approval-secret-change-me", "change-me-approval-secret"},
                ),
                "seed_admin_password": ("SEED_ADMIN_PASSWORD", {"", "admin-dev-pass"}),
                "seed_reviewer_password": ("SEED_REVIEWER_PASSWORD", {"", "reviewer-dev-pass"}),
            }
            bad = [
                env_name
                for attr, (env_name, defaults) in insecure.items()
                if getattr(self, attr) in defaults
            ]
            if bad:
                raise ValueError(
                    "Refusing to start with APP_ENV=production using default/empty secrets: "
                    + ", ".join(bad)
                )
        return self

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
