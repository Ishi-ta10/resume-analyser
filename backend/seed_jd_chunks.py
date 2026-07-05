"""One-time seeding: populate `jd_chunks` from `jd_corpus`.

Run this if `jd_chunks` is empty (chunks + embeddings were never seeded):
    python seed_jd_chunks.py

It chunks each job description's raw_text, embeds each chunk locally with
all-MiniLM-L6-v2 (384-dim), and inserts the rows (with the pgvector embedding)
so the `match_jd_chunks` RPC has data to search. It does NOT deduplicate, so
only run it against an empty `jd_chunks` table.
"""

from __future__ import annotations

from agents.jd_ingestion_agent import chunk_text
from db.supabase_client import get_supabase
from rag.embedder import get_embedder


def seed() -> None:
    client = get_supabase()
    corpus = (
        client.table("jd_corpus")
        .select("id, raw_text, role_title, seniority")
        .execute()
        .data
        or []
    )
    existing = len(client.table("jd_chunks").select("id").execute().data or [])
    if existing:
        print(f"jd_chunks already has {existing} rows — aborting to avoid duplicates.")
        return

    embedder = get_embedder()
    total = 0
    for row in corpus:
        raw = row.get("raw_text") or ""
        chunks = chunk_text(raw, max_chars=500)
        print(f"  {row.get('role_title')} ({row.get('seniority')}): raw_len={len(raw)} -> {len(chunks)} chunks")
        if not chunks:
            continue
        embeddings = embedder.embed(chunks)
        rows = [
            {
                "jd_id": row["id"],
                "chunk_text": chunk,
                "section_label": None,
                "embedding": embeddings[i].tolist(),
            }
            for i, chunk in enumerate(chunks)
        ]
        client.table("jd_chunks").insert(rows).execute()
        total += len(rows)

    print(f"DONE — inserted {total} chunks across {len(corpus)} job descriptions.")


if __name__ == "__main__":
    seed()
