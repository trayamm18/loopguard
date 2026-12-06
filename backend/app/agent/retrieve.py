"""Hybrid retrieval (vector cosine + full-text merged via Reciprocal Rank Fusion)."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.db.models import KBDoc
from app.llm.embeddings import EmbeddingProvider, get_embedding_provider

TOKEN_RE = re.compile(r"[a-z0-9_]+")
STOPWORDS = frozenset(
    {
        "the",
        "and",
        "for",
        "that",
        "this",
        "with",
        "from",
        "are",
        "was",
        "were",
        "not",
        "but",
        "can",
        "how",
        "what",
        "when",
        "where",
        "why",
        "please",
        "help",
        "user",
        "system",
        "error",
        "into",
        "has",
        "have",
        "had",
        "did",
        "does",
        "got",
        "get",
        "you",
        "your",
        "our",
        "she",
        "his",
        "her",
        "they",
        "been",
    }
)


@dataclass(frozen=True)
class RetrievedDoc:
    """Single retrieved KB document with similarity and fusion scores."""

    id: int
    doc_code: str | None
    type: str
    title: str
    module: str
    risk: str
    action_type: str | None
    snippet: str
    vector_score: float
    fts_score: float
    rrf_score: float
    similarity: float


def _cosine_similarity(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0.0 or nb == 0.0:
        return 0.0
    return max(0.0, min(1.0, dot / (na * nb)))


def _tokenize_content(text_val: str) -> set[str]:
    return {t for t in TOKEN_RE.findall(text_val.lower()) if len(t) >= 2 and t not in STOPWORDS}


def _lexical_overlap_score(query_tokens: set[str], doc: KBDoc) -> float:
    if not query_tokens:
        return 0.0
    doc_text = f"{doc.title} {' '.join(doc.tags or [])} {doc.content}"
    doc_tokens = _tokenize_content(doc_text)
    title_tag_tokens = _tokenize_content(f"{doc.title} {' '.join(doc.tags or [])}")
    if not doc_tokens:
        return 0.0
    matched = query_tokens & doc_tokens
    title_matched = query_tokens & title_tag_tokens
    base = len(matched) / len(query_tokens)
    bonus = 0.25 * (len(title_matched) / max(1, len(query_tokens)))
    return min(1.0, base + bonus)


def _snippet(content: str, max_len: int = 420) -> str:
    clean = " ".join(content.split())
    if len(clean) <= max_len:
        return clean
    return clean[: max_len - 3] + "..."


def _compute_rrf_and_merge(
    *,
    docs_by_id: dict[int, KBDoc],
    vec_scores: dict[int, float],
    fts_scores: dict[int, float],
    query_tokens: set[str],
    top_k: int,
    module_hint: str | None,
) -> list[RetrievedDoc]:
    vec_ranked = sorted(vec_scores.items(), key=lambda item: item[1], reverse=True)
    fts_ranked = sorted(
        [(doc_id, score) for doc_id, score in fts_scores.items() if score > 0],
        key=lambda item: item[1],
        reverse=True,
    )

    vec_rank_map = {doc_id: rank + 1 for rank, (doc_id, _) in enumerate(vec_ranked)}
    fts_rank_map = {doc_id: rank + 1 for rank, (doc_id, _) in enumerate(fts_ranked)}

    rrf_k = 60.0
    candidate_ids = set(vec_rank_map) | set(fts_rank_map)
    results: list[RetrievedDoc] = []

    for doc_id in candidate_ids:
        doc = docs_by_id[doc_id]
        rrf = 0.0
        if doc_id in vec_rank_map:
            rrf += 1.0 / (rrf_k + vec_rank_map[doc_id])
        if doc_id in fts_rank_map:
            rrf += 1.0 / (rrf_k + fts_rank_map[doc_id])
        if module_hint and doc.module == module_hint:
            rrf += 0.004

        v_score = vec_scores.get(doc_id, 0.0)
        f_score = fts_scores.get(doc_id, 0.0)
        lex_sim = _lexical_overlap_score(query_tokens, doc)
        similarity = min(1.0, max(v_score, 0.5 * v_score + 0.5 * lex_sim))

        results.append(
            RetrievedDoc(
                id=doc.id,
                doc_code=doc.doc_code,
                type=doc.type,
                title=doc.title,
                module=doc.module,
                risk=doc.risk,
                action_type=doc.action_type,
                snippet=_snippet(doc.content),
                vector_score=round(v_score, 4),
                fts_score=round(f_score, 4),
                rrf_score=round(rrf, 6),
                similarity=round(similarity, 4),
            )
        )

    results.sort(key=lambda r: (r.rrf_score, r.similarity), reverse=True)
    return results[:top_k]


def hybrid_search(
    db: Session,
    query: str,
    *,
    module: str | None = None,
    doc_type: str | None = None,
    top_k: int = 5,
    embedder: EmbeddingProvider | None = None,
    settings: Settings | None = None,
) -> list[RetrievedDoc]:
    """Hybrid search combining pgvector cosine + full-text via Reciprocal Rank Fusion."""
    cfg = settings or get_settings()
    provider = embedder or get_embedding_provider(cfg)
    query_vec = provider.embed(query)
    query_tokens = _tokenize_content(query)

    dialect_name = db.bind.dialect.name if db.bind is not None else "sqlite"

    base_q = db.query(KBDoc).filter(KBDoc.status == "active")
    if doc_type:
        base_q = base_q.filter(KBDoc.type == doc_type)
    docs = base_q.all()
    if not docs:
        return []

    docs_by_id = {d.id: d for d in docs}
    vec_scores: dict[int, float] = {}
    fts_scores: dict[int, float] = {}

    if dialect_name == "postgresql":
        # Use pgvector cosine distance and tsvector ts_rank_cd natively in Postgres
        vec_literal = "[" + ",".join(f"{v:.8f}" for v in query_vec) + "]"
        type_filter = "AND type = :doc_type" if doc_type else ""
        vec_sql = text(
            f"""
            SELECT id, 1 - (embedding <=> CAST(:qvec AS vector)) AS sim
            FROM kb_docs
            WHERE status = 'active' AND embedding IS NOT NULL {type_filter}
            ORDER BY embedding <=> CAST(:qvec AS vector)
            LIMIT :lim
            """
        )
        params: dict[str, object] = {"qvec": vec_literal, "lim": max(top_k * 3, 15)}
        if doc_type:
            params["doc_type"] = doc_type
        for row in db.execute(vec_sql, params):
            if row.id in docs_by_id:
                vec_scores[int(row.id)] = max(0.0, min(1.0, float(row.sim or 0.0)))

        fts_sql = text(
            f"""
            SELECT id, ts_rank_cd(tsv, plainto_tsquery('english', :q)) AS rank
            FROM kb_docs
            WHERE status = 'active'
              AND tsv @@ plainto_tsquery('english', :q)
              {type_filter}
            ORDER BY rank DESC
            LIMIT :lim
            """
        )
        fts_params: dict[str, object] = {"q": query, "lim": max(top_k * 3, 15)}
        if doc_type:
            fts_params["doc_type"] = doc_type
        for row in db.execute(fts_sql, fts_params):
            if row.id in docs_by_id:
                fts_scores[int(row.id)] = float(row.rank or 0.0)

    # Fill any missing scores (also handles SQLite dialect cleanly)
    for doc in docs:
        if doc.id not in vec_scores:
            doc_vec = list(doc.embedding) if doc.embedding is not None else []
            vec_scores[doc.id] = _cosine_similarity(query_vec, doc_vec) if doc_vec else 0.0
        if doc.id not in fts_scores:
            fts_scores[doc.id] = _lexical_overlap_score(query_tokens, doc)

    return _compute_rrf_and_merge(
        docs_by_id=docs_by_id,
        vec_scores=vec_scores,
        fts_scores=fts_scores,
        query_tokens=query_tokens,
        top_k=top_k,
        module_hint=module if module and module != "OTHER" else None,
    )


def reindex_kb_docs(
    db: Session,
    *,
    embedder: EmbeddingProvider | None = None,
    settings: Settings | None = None,
) -> int:
    """Recompute embeddings (and tsvector on Postgres) for all KB documents."""
    cfg = settings or get_settings()
    provider = embedder or get_embedding_provider(cfg)
    docs = db.query(KBDoc).all()
    dialect_name = db.bind.dialect.name if db.bind is not None else "sqlite"

    for doc in docs:
        full_text = f"{doc.title}\n{' '.join(doc.tags or [])}\n{doc.content}"
        doc.embedding = provider.embed(full_text)
        if dialect_name != "postgresql":
            doc.tsv = full_text.lower()

    db.flush()
    if dialect_name == "postgresql":
        db.execute(
            text(
                "UPDATE kb_docs SET tsv = to_tsvector('english', "
                "coalesce(title, '') || ' ' || coalesce(content, ''))"
            )
        )
    db.commit()
    return len(docs)
