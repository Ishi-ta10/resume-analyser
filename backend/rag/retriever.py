"""RAG retriever over the Supabase pgvector JD corpus.

Wraps the existing `match_jd_chunks(query_embedding, match_count)` RPC. Given a
piece of text (a resume, a set of skills, or an interview query) it embeds the
text with the same local model used to build the corpus and returns the most
semantically similar job-description chunks.

The RPC itself does not filter by role, so when a `target_role` is supplied we
over-fetch and filter client-side, falling back to the global top matches if
the role produces nothing (so retrieval never silently returns empty for a
typo in the role name).
"""

from __future__ import annotations

import json

import numpy as np
from pydantic import BaseModel

from db.supabase_client import get_supabase
from rag.embedder import get_embedder


class RetrievedChunk(BaseModel):
    """A single JD chunk returned from similarity search."""

    chunk_text: str
    section_label: str | None = None
    role_title: str | None = None
    seniority: str | None = None
    similarity: float = 0.0


class RetrievalError(RuntimeError):
    """Raised when the vector search RPC cannot be completed."""


def _local_similarity_search(
    query_vector: list[float],
    target_role: str | None,
    match_count: int,
) -> list[RetrievedChunk]:
    """Client-side cosine search fallback when the RPC returns nothing.

    The JD corpus is small, so scanning every chunk in Python is cheap. This
    keeps retrieval working even if the ``match_jd_chunks`` RPC is misconfigured
    (e.g. an internal similarity threshold that filters out every row).
    """
    client = get_supabase()
    chunk_rows = (
        client.table("jd_chunks")
        .select("chunk_text, section_label, jd_id, embedding")
        .execute()
        .data
        or []
    )
    if not chunk_rows:
        return []
    corpus_rows = client.table("jd_corpus").select("id, role_title, seniority").execute().data or []
    meta = {r["id"]: r for r in corpus_rows}

    q = np.asarray(query_vector, dtype=np.float32)
    q_norm = float(np.linalg.norm(q)) or 1.0

    scored: list[RetrievedChunk] = []
    for row in chunk_rows:
        embedding = row.get("embedding")
        if isinstance(embedding, str):  # pgvector serialises to a "[...]" string
            try:
                embedding = json.loads(embedding)
            except json.JSONDecodeError:
                continue
        if not embedding:
            continue
        v = np.asarray(embedding, dtype=np.float32)
        denom = (float(np.linalg.norm(v)) or 1.0) * q_norm
        similarity = float(np.dot(q, v) / denom)
        info = meta.get(row.get("jd_id"), {})
        scored.append(
            RetrievedChunk(
                chunk_text=row.get("chunk_text", ""),
                section_label=row.get("section_label"),
                role_title=info.get("role_title"),
                seniority=info.get("seniority"),
                similarity=similarity,
            )
        )

    scored.sort(key=lambda c: c.similarity, reverse=True)
    if target_role:
        role_norm = target_role.strip().lower()
        role_filtered = [c for c in scored if (c.role_title or "").strip().lower() == role_norm]
        scored = role_filtered or scored
    return scored[:match_count]


def retrieve_jd_chunks(
    query_text: str,
    target_role: str | None = None,
    match_count: int = 8,
    oversample: int = 4,
) -> list[RetrievedChunk]:
    """Retrieve the top-``match_count`` JD chunks most similar to ``query_text``.

    Args:
        query_text: Free text to embed and search with (e.g. resume skills).
        target_role: If given, prefer chunks whose ``role_title`` matches it.
        match_count: Number of chunks to return.
        oversample: When filtering by role, fetch this multiple of
            ``match_count`` first so filtering still leaves enough results.

    Raises:
        RetrievalError: if the Supabase RPC fails or credentials are missing.
    """
    if not query_text or not query_text.strip():
        return []

    query_embedding = get_embedder().embed_query(query_text)
    fetch_n = match_count * oversample if target_role else match_count

    try:
        client = get_supabase()
        response = client.rpc(
            "match_jd_chunks",
            {"query_embedding": query_embedding, "match_count": fetch_n},
        ).execute()
    except Exception as exc:  # supabase-py raises various error types
        raise RetrievalError(f"JD retrieval failed: {exc}") from exc

    rows = response.data or []
    chunks = [
        RetrievedChunk(
            chunk_text=row.get("chunk_text", ""),
            section_label=row.get("section_label"),
            role_title=row.get("role_title"),
            seniority=row.get("seniority"),
            similarity=float(row.get("similarity", 0.0) or 0.0),
        )
        for row in rows
    ]

    if target_role:
        role_norm = target_role.strip().lower()
        role_filtered = [c for c in chunks if (c.role_title or "").strip().lower() == role_norm]
        # Fall back to the unfiltered ranking if the role matched nothing.
        chunks = role_filtered or chunks

    chunks = chunks[:match_count]

    # The match_jd_chunks RPC can under-return (e.g. an internal similarity
    # threshold that filters out most rows), which would starve the downstream
    # gap analysis. Compute a local top-k as well and use whichever set is
    # richer, so retrieval is reliable regardless of the RPC's configuration.
    local_chunks = _local_similarity_search(query_embedding, target_role, match_count)
    return local_chunks if len(local_chunks) > len(chunks) else chunks


if __name__ == "__main__":
    # Standalone demo — requires a populated .env (SUPABASE_URL / SUPABASE_KEY).
    #   python -m rag.retriever
    demo_query = (
        "Python, machine learning, scikit-learn, model deployment, SQL, "
        "data pipelines, statistics, experimentation"
    )
    try:
        results = retrieve_jd_chunks(demo_query, target_role="Data Scientist", match_count=5)
    except RetrievalError as exc:
        print("Retrieval error (is your .env configured?):", exc)
    else:
        if not results:
            print("No chunks returned. Is the jd_chunks table populated?")
        for i, chunk in enumerate(results, 1):
            preview = chunk.chunk_text[:110].replace("\n", " ")
            print(
                f"{i}. [{chunk.role_title} / {chunk.seniority}] "
                f"sim={chunk.similarity:.3f}  {preview}..."
            )
