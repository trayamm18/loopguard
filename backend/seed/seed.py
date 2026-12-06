"""Idempotent database seed loader: users, 12 SAP-style runbooks, and ERP sandbox objects."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.agent.learn import record_decision_and_learn
from app.agent.orchestrator import process_incident
from app.auth import hash_password
from app.config import Settings, get_settings
from app.db.models import Base, ConfigAudit, Incident, KBDoc, MockErpObject, User
from app.db.session import get_engine, get_session_factory
from app.llm.client import LLMClient
from app.llm.embeddings import EmbeddingProvider, get_embedding_provider
from app.llm.pii import mask_pii

SEED_DIR = Path(__file__).resolve().parent
RUNBOOKS_DIR = SEED_DIR / "runbooks"
TICKETS_PATH = SEED_DIR / "tickets.jsonl"


def parse_runbook_markdown(raw: str) -> tuple[dict[str, object], str]:
    """Parse YAML-like frontmatter and markdown body without external YAML deps."""
    lines = raw.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, raw
    meta: dict[str, object] = {}
    end_idx = 1
    for i in range(1, len(lines)):
        line = lines[i].strip()
        if line == "---":
            end_idx = i + 1
            break
        if ":" not in line:
            continue
        key, val = line.split(":", 1)
        key = key.strip()
        val = val.strip()
        if val.startswith("[") and val.endswith("]"):
            inner = val[1:-1].strip()
            meta[key] = [item.strip().strip("\"'") for item in inner.split(",") if item.strip()]
        else:
            meta[key] = val.strip("\"'")
    body = "\n".join(lines[end_idx:]).strip()
    return meta, body


def load_runbooks_into_db(
    db: Session,
    *,
    embedder: EmbeddingProvider | None = None,
    settings: Settings | None = None,
) -> list[KBDoc]:
    """Load or update all runbooks from backend/seed/runbooks/*.md."""
    cfg = settings or get_settings()
    provider = embedder or get_embedding_provider(cfg)
    dialect_name = db.bind.dialect.name if db.bind is not None else "sqlite"
    loaded: list[KBDoc] = []

    for md_path in sorted(RUNBOOKS_DIR.glob("*.md")):
        meta, body = parse_runbook_markdown(md_path.read_text(encoding="utf-8"))
        doc_code = str(meta.get("id") or md_path.stem)
        title = str(meta.get("title") or md_path.stem)
        module = str(meta.get("module") or "OTHER")
        risk = str(meta.get("risk") or "medium")
        action_type = str(meta.get("action_type") or "") or None
        raw_kw = meta.get("keywords")
        keywords = list(raw_kw) if isinstance(raw_kw, list) else []

        full_text = f"{title}\n{' '.join(keywords)}\n{body}"
        vector = provider.embed(full_text)

        doc = db.query(KBDoc).filter(KBDoc.doc_code == doc_code).one_or_none()
        if doc is None:
            doc = KBDoc(
                doc_code=doc_code,
                type="runbook",
                title=title,
                module=module,
                risk=risk,
                action_type=action_type,
                content=body,
                tags=[str(k) for k in keywords],
                embedding=vector,
                tsv=full_text.lower() if dialect_name != "postgresql" else None,
                status="active",
            )
            db.add(doc)
        else:
            doc.title = title
            doc.module = module
            doc.risk = risk
            doc.action_type = action_type
            doc.content = body
            doc.tags = [str(k) for k in keywords]
            doc.embedding = vector
            if dialect_name != "postgresql":
                doc.tsv = full_text.lower()
            doc.status = "active"
        loaded.append(doc)

    db.flush()
    if dialect_name == "postgresql":
        db.execute(
            text(
                "UPDATE kb_docs SET tsv = to_tsvector('english', "
                "coalesce(title, '') || ' ' || coalesce(content, ''))"
            )
        )
    db.commit()
    return loaded


def seed_users(db: Session, settings: Settings) -> tuple[User, User]:
    """Create default admin and reviewer users if absent."""
    admin = db.query(User).filter(User.email == settings.seed_admin_email.lower()).one_or_none()
    if admin is None:
        admin = User(
            email=settings.seed_admin_email.lower(),
            role="admin",
            password_hash=hash_password(settings.seed_admin_password),
        )
        db.add(admin)

    reviewer = (
        db.query(User).filter(User.email == settings.seed_reviewer_email.lower()).one_or_none()
    )
    if reviewer is None:
        reviewer = User(
            email=settings.seed_reviewer_email.lower(),
            role="reviewer",
            password_hash=hash_password(settings.seed_reviewer_password),
        )
        db.add(reviewer)

    db.commit()
    db.refresh(admin)
    db.refresh(reviewer)
    return admin, reviewer


def seed_erp_and_audits(db: Session) -> None:
    """Seed initial SAP-style ERP sandbox targets and config drift baselines."""
    if db.query(MockErpObject).count() == 0:
        initial_erp = [
            (
                "job",
                "Z_NIGHTLY_STOCK",
                {"job_name": "Z_NIGHTLY_STOCK", "status": "Cancelled", "restart_count": 0},
            ),
            (
                "idoc",
                "000000491827",
                {"idoc_no": "000000491827", "status": "51", "reprocess_count": 0},
            ),
            (
                "posting_period",
                "1000",
                {"company_code": "1000", "open_period": "2026-12", "status": "closed_for_nov"},
            ),
            (
                "user_access",
                "jsmith",
                {"user_id": "jsmith", "roles": ["Z_ERP_BASE_DISPLAY"]},
            ),
        ]
        for obj_type, obj_key, state in initial_erp:
            db.add(MockErpObject(object_type=obj_type, object_key=obj_key, state=state))

    if db.query(ConfigAudit).count() == 0:
        demos = [
            (
                "FI Posting Period Controls (OB52)",
                {"require_dual_control": True, "open_periods_max": 2, "sap_all": False},
                {"require_dual_control": False, "open_periods_max": 2, "sap_all": False},
                [
                    {
                        "key": "require_dual_control",
                        "type": "drift",
                        "expected": True,
                        "actual": False,
                    }
                ],
                "Detected drift on 'require_dual_control' (expected=True, actual=False).",
            ),
            (
                "MM Tolerance Keys (OMR6)",
                {"pp_variance_pct": 5, "dq_qty_check": True},
                {"pp_variance_pct": 5},
                [{"key": "dq_qty_check", "type": "missing", "expected": True, "actual": None}],
                "Detected missing on 'dq_qty_check' (expected=True, actual=None).",
            ),
            (
                "Basis Security Baseline",
                {"audit_log_enabled": True, "sap_all": False},
                {"audit_log_enabled": True, "sap_all": True},
                [{"key": "sap_all", "type": "forbidden_value", "expected": False, "actual": True}],
                "Detected forbidden_value on 'sap_all' (expected=False, actual=True).",
            ),
        ]
        for name, base, snap, findings, expl in demos:
            db.add(
                ConfigAudit(
                    name=name,
                    baseline_json=base,
                    snapshot_json=snap,
                    findings_json=findings,
                    explanation=expl,
                    status="awaiting_approval",
                )
            )
    db.commit()


def seed_live_sample_tickets(
    db: Session,
    *,
    reviewer: User,
    settings: Settings,
    limit: int = 5,
) -> int:
    """Process initial tickets using the REAL configured LLMClient (never fake)."""
    if db.query(Incident).count() > 0:
        return 0
    raw_lines = TICKETS_PATH.read_text(encoding="utf-8").splitlines()
    sample_tickets = [json.loads(line) for line in raw_lines[:limit] if line.strip()]
    client = LLMClient(settings=settings)
    created = 0
    for idx, row in enumerate(sample_tickets):
        masked = mask_pii(row["text"])
        inc = Incident(
            source="seed",
            external_id=f"seed-ticket-{row['id']}",
            raw_text=row["text"],
            masked_text=masked.masked_text,
            status="new",
        )
        db.add(inc)
        db.flush()
        prop = process_incident(db, inc.id, llm_client=client, settings=settings)
        if prop.route == "approval" and idx == 0:
            record_decision_and_learn(
                db,
                incident=inc,
                proposal=prop,
                decision="approved",
                actor_label=reviewer.email,
                reviewer_id=reviewer.id,
                comment="Verified and approved via seed.",
                settings=settings,
            )
        created += 1
    db.commit()
    return created


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed LoopGuard DB with runbooks and users.")
    parser.add_argument(
        "--with-samples",
        action="store_true",
        help="Also process 5 sample tickets through the real configured LLM provider.",
    )
    args = parser.parse_args()

    cfg = get_settings()
    engine = get_engine()
    Base.metadata.create_all(bind=engine)
    factory = get_session_factory()
    with factory() as db:
        _, reviewer = seed_users(db, cfg)
        docs = load_runbooks_into_db(db, settings=cfg)
        seed_erp_and_audits(db)
        inc_count = (
            seed_live_sample_tickets(db, reviewer=reviewer, settings=cfg)
            if args.with_samples
            else 0
        )
        print(
            f"Seed complete: {len(docs)} runbooks embedded ({cfg.embed_provider}), "
            f"{inc_count} live tickets processed."
        )


if __name__ == "__main__":
    main()
