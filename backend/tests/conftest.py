"""Shared pytest fixtures using an isolated SQLite database and test-only fakes."""

from __future__ import annotations

from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.auth import hash_password, login_rate_limiter
from app.config import Settings
from app.db.models import Base, User
from app.db.session import get_db
from app.main import create_app
from seed.seed import load_runbooks_into_db
from tests.fakes import HashEmbeddingProvider


@pytest.fixture()
def test_settings() -> Settings:
    return Settings(
        APP_ENV="test",
        DATABASE_URL="sqlite:///:memory:",
        JWT_SECRET="test-jwt-secret-with-plenty-of-length-1234",
        WEBHOOK_SECRET="test-webhook-secret",
        APPROVAL_TOKEN_SECRET="test-approval-secret",
        LLM_PROVIDER="gemini",
        LLM_MODEL="gemini-2.5-flash",
        GEMINI_API_KEY="test-fake-key-for-unit-tests",
        LLM_DAILY_BUDGET=200,
        EMBED_PROVIDER="gemini",
        EMBED_DIM=64,
        AUTO_THRESHOLD=0.70,
        MIN_SIM=0.45,
        EMBEDDED_WORKER=False,
    )


@pytest.fixture()
def db_session(
    test_settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> Generator[Session, None, None]:
    fake_embedder = HashEmbeddingProvider(dim=test_settings.embed_dim)
    monkeypatch.setattr(
        "app.agent.retrieve.get_embedding_provider",
        lambda _cfg=None: fake_embedder,
    )
    monkeypatch.setattr(
        "app.agent.learn.get_embedding_provider",
        lambda _cfg=None: fake_embedder,
    )
    monkeypatch.setattr(
        "app.api.system.get_embedding_provider",
        lambda _cfg=None: fake_embedder,
    )

    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    with TestingSession() as db:
        db.add(
            User(
                email="admin@loopguard.local",
                role="admin",
                password_hash=hash_password("admin-pass"),
            )
        )
        db.add(
            User(
                email="reviewer@loopguard.local",
                role="reviewer",
                password_hash=hash_password("reviewer-pass"),
            )
        )
        db.commit()
        load_runbooks_into_db(
            db,
            embedder=fake_embedder,
            settings=test_settings,
        )
        yield db
    engine.dispose()


@pytest.fixture()
def client(db_session: Session, test_settings: Settings) -> Generator[TestClient, None, None]:
    login_rate_limiter.reset()
    app = create_app()

    def _override_db() -> Generator[Session, None, None]:
        yield db_session

    from app.config import get_settings

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_settings] = lambda: test_settings

    with TestClient(app) as tc:
        yield tc
