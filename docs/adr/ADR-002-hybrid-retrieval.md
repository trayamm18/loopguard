# ADR-002: Hybrid Retrieval (pgvector + Full-Text) with RRF

- **Status:** Accepted
- **Context:** ERP tickets combine natural-language symptoms ("nightly stock report failed") with exact codes (`SM37`, `F5201`, `PR00`, `SU53`, `OB52`). Pure dense vector search often misses exact transaction/error codes, while pure keyword search misses paraphrases.
- **Decision:** Combine pgvector cosine similarity (`HNSW` index) and PostgreSQL full-text search (`tsvector` + `GIN` index) using Reciprocal Rank Fusion (`1 / (60 + rank)`).
- **Consequences:** High recall on both exact SAP-style transaction codes and natural-language descriptions without needing a separate vector database.
