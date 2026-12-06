"""Compute retrieval hit@1 and hit@3 on seed/tickets.jsonl."""

from __future__ import annotations

import json
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.agent.retrieve import hybrid_search
from app.config import Settings, get_settings
from app.db.models import Base
from app.llm.embeddings import EmbeddingProvider, get_embedding_provider
from seed.seed import load_runbooks_into_db

TICKETS_PATH = Path(__file__).resolve().parent.parent / "seed" / "tickets.jsonl"


def evaluate_hit_at_k(
    *,
    embedder: EmbeddingProvider | None = None,
    settings: Settings | None = None,
) -> dict[str, float | int]:
    """Run hybrid retrieval over labeled tickets with expected_runbook != null."""
    cfg = settings or get_settings()
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    provider = embedder or get_embedding_provider(cfg)

    with SessionLocal() as db:
        load_runbooks_into_db(db, embedder=provider, settings=cfg)

        rows = [
            json.loads(line)
            for line in TICKETS_PATH.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        labeled = [r for r in rows if r.get("expected_runbook")]
        hit1 = 0
        hit3 = 0
        for row in labeled:
            mod_hint = row.get("module") if row.get("module") != "OTHER" else None
            results = hybrid_search(
                db,
                row["text"],
                module=mod_hint,
                doc_type="runbook",
                top_k=3,
                embedder=provider,
                settings=cfg,
            )
            codes = [r.doc_code for r in results]
            if codes and codes[0] == row["expected_runbook"]:
                hit1 += 1
            if row["expected_runbook"] in codes[:3]:
                hit3 += 1

    total = len(labeled)
    return {
        "total": total,
        "hit1": hit1,
        "hit3": hit3,
        "hit1_rate": round(hit1 / total, 4) if total else 0.0,
        "hit3_rate": round(hit3 / total, 4) if total else 0.0,
    }


def main() -> None:
    res = evaluate_hit_at_k()
    print(
        f"Retrieval Eval ({res['total']} labeled tickets): "
        f"hit@1={res['hit1']}/{res['total']} ({res['hit1_rate']:.1%}), "
        f"hit@3={res['hit3']}/{res['total']} ({res['hit3_rate']:.1%})"
    )


if __name__ == "__main__":
    main()
