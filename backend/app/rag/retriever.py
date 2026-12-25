"""Hybrid Search Retriever: PostgreSQL pgvector (cosine) + PostgreSQL FTS/BM25
combined via Reciprocal Rank Fusion (RRF) and token-overlap reranking,
with strict vendor isolation.
"""

import re
from typing import Literal

from app.db.database import db_cursor
from app.rag.embeddings import embed_query


STOPWORDS_ID = {
    "yang", "dan", "di", "ke", "dari", "untuk", "pada", "dengan", "adalah",
    "ini", "itu", "atau", "jika", "apakah", "bagaimana", "berapa", "saya",
    "kami", "mereka", "akan", "sudah", "belum", "tidak", "bisa", "ada",
}


def _extract_keywords(query: str) -> list[str]:
    tokens = re.findall(r"[a-z0-9]+", query.lower())
    return [t for t in tokens if len(t) >= 2 and t not in STOPWORDS_ID]


def _build_or_tsquery(query: str) -> str:
    keywords = _extract_keywords(query)
    if not keywords:
        return ""
    return " | ".join(keywords[:12])


def _rerank_score(query: str, section_title: str, content: str, base_rrf: float) -> float:
    """Lightweight deterministic cross-feature reranker boosting exact phrase/clause overlap."""
    keywords = _extract_keywords(query)
    if not keywords:
        return base_rrf

    haystack = f"{section_title} {content}".lower()
    title_lower = section_title.lower()

    matched = sum(1 for kw in keywords if kw in haystack)
    title_hits = sum(1 for kw in keywords if kw in title_lower)
    coverage = matched / len(keywords)
    title_bonus = min(title_hits * 0.012, 0.04)

    return round(base_rrf + (coverage * 0.035) + title_bonus, 6)


def hybrid_search(
    query: str,
    vendor_id: str | None = None,
    doc_type: str | None = None,
    top_k: int = 4,
    mode: Literal["hybrid", "vector_only", "fts_only"] = "hybrid",
    rrf_k: int = 60,
) -> list[dict]:
    """Retrieve grounded chunks with inline citation metadata.

    Security Guarantee:
      If `vendor_id` is provided, only returns global documents (`vendor_id IS NULL`, e.g., SOP)
      or documents belonging strictly to that `vendor_id`. Never leaks another vendor's contract.
    """
    query_vec, embed_mode = embed_query(query)
    or_tsquery = _build_or_tsquery(query)

    where_clauses = []
    base_params: list = []

    if vendor_id is not None:
        where_clauses.append("(vendor_id IS NULL OR vendor_id = %s)")
        base_params.append(vendor_id)
    if doc_type is not None:
        where_clauses.append("doc_type = %s")
        base_params.append(doc_type)

    where_sql = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""
    candidate_limit = max(top_k * 4, 12)

    vector_rows: list[dict] = []
    fts_rows: list[dict] = []

    with db_cursor() as cur:
        if mode in ("hybrid", "vector_only"):
            cur.execute(
                f"""
                SELECT id, doc_name, doc_type, vendor_id, page_number, section_title, content,
                       (1 - (embedding <=> %s::vector)) AS vector_score
                FROM knowledge_chunks
                {where_sql}
                ORDER BY embedding <=> %s::vector
                LIMIT %s;
                """,
                [query_vec, *base_params, query_vec, candidate_limit],
            )
            vector_rows = list(cur.fetchall())

        if mode in ("hybrid", "fts_only") and or_tsquery:
            fts_where = f"{where_sql} {'AND' if where_sql else 'WHERE'} tsv @@ to_tsquery('simple', %s)"
            cur.execute(
                f"""
                SELECT id, doc_name, doc_type, vendor_id, page_number, section_title, content,
                       ts_rank_cd(tsv, to_tsquery('simple', %s)) AS fts_score
                FROM knowledge_chunks
                {fts_where}
                ORDER BY fts_score DESC
                LIMIT %s;
                """,
                [or_tsquery, *base_params, or_tsquery, candidate_limit],
            )
            fts_rows = list(cur.fetchall())

    # Merge via Reciprocal Rank Fusion (RRF)
    merged: dict[int, dict] = {}
    for rank, row in enumerate(vector_rows, start=1):
        cid = row["id"]
        merged[cid] = {
            **row,
            "vector_rank": rank,
            "vector_score": round(float(row["vector_score"]), 4),
            "fts_rank": None,
            "fts_score": 0.0,
            "rrf_score": 1.0 / (rrf_k + rank),
        }

    for rank, row in enumerate(fts_rows, start=1):
        cid = row["id"]
        fts_contrib = 1.0 / (rrf_k + rank)
        if cid in merged:
            merged[cid]["fts_rank"] = rank
            merged[cid]["fts_score"] = round(float(row["fts_score"]), 4)
            merged[cid]["rrf_score"] += fts_contrib
        else:
            merged[cid] = {
                **row,
                "vector_rank": None,
                "vector_score": 0.0,
                "fts_rank": rank,
                "fts_score": round(float(row["fts_score"]), 4),
                "rrf_score": fts_contrib,
            }

    results = []
    for item in merged.values():
        final_score = (
            _rerank_score(query, item["section_title"], item["content"], item["rrf_score"])
            if mode == "hybrid"
            else round(item["rrf_score"], 6)
        )
        results.append(
            {
                "chunk_id": item["id"],
                "doc_name": item["doc_name"],
                "doc_type": item["doc_type"],
                "vendor_id": item["vendor_id"],
                "page_number": item["page_number"],
                "section_title": item["section_title"],
                "content": item["content"],
                "citation": f"{item['doc_name']} (Hal. {item['page_number']} — {item['section_title']})",
                "vector_score": item["vector_score"],
                "fts_score": item["fts_score"],
                "final_score": final_score,
                "retrieval_mode": mode,
                "embedding_mode": embed_mode,
            }
        )

    results.sort(key=lambda x: x["final_score"], reverse=True)
    return results[:top_k]
