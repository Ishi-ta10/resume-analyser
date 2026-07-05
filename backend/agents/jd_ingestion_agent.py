"""JD ingestion agent.

Optional pipeline to grow the JD corpus: scrape postings (Adzuna) -> chunk ->
embed with the local MiniLM model -> insert into `jd_corpus` and `jd_chunks`.
The corpus is already seeded with sample data, so this is supplementary; it
fails gracefully if scraping credentials are absent.
"""

from __future__ import annotations

import re

from pydantic import BaseModel

from db.supabase_client import get_supabase
from parsers.jd_scraper import JDScrapeError, ScrapedJob, fetch_adzuna_jobs
from rag.embedder import get_embedder


class IngestionResult(BaseModel):
    jobs_ingested: int
    chunks_created: int


def chunk_text(text: str, max_chars: int = 500) -> list[str]:
    """Split a JD into reasonably sized chunks on sentence/paragraph boundaries."""
    text = (text or "").strip()
    if not text:
        return []
    # Split into sentences, then greedily pack into <= max_chars chunks.
    sentences = re.split(r"(?<=[.!?])\s+|\n+", text)
    chunks: list[str] = []
    buffer = ""
    for sentence in sentences:
        sentence = sentence.strip()
        if not sentence:
            continue
        if len(buffer) + len(sentence) + 1 <= max_chars:
            buffer = f"{buffer} {sentence}".strip()
        else:
            if buffer:
                chunks.append(buffer)
            buffer = sentence
    if buffer:
        chunks.append(buffer)
    return chunks


def ingest_job(job: ScrapedJob) -> int:
    """Insert one scraped job into jd_corpus + jd_chunks. Returns #chunks."""
    client = get_supabase()
    corpus_row = (
        client.table("jd_corpus")
        .insert(
            {
                "role_title": job.role_title,
                "seniority": job.seniority,
                "source": job.source,
                "raw_text": job.raw_text,
            }
        )
        .execute()
        .data
    )
    if not corpus_row:
        return 0
    jd_id = corpus_row[0]["id"]

    chunks = chunk_text(job.raw_text)
    if not chunks:
        return 0

    embeddings = get_embedder().embed(chunks)
    rows = [
        {
            "jd_id": jd_id,
            "chunk_text": chunk,
            "section_label": None,
            "embedding": embeddings[i].tolist(),
        }
        for i, chunk in enumerate(chunks)
    ]
    client.table("jd_chunks").insert(rows).execute()
    return len(rows)


def ingest_role(role: str, results_per_page: int = 10) -> IngestionResult:
    """Scrape and ingest postings for a role."""
    try:
        jobs = fetch_adzuna_jobs(role, results_per_page=results_per_page)
    except JDScrapeError as exc:
        raise JDScrapeError(f"Cannot ingest '{role}': {exc}") from exc

    total_chunks = 0
    ingested = 0
    for job in jobs:
        created = ingest_job(job)
        if created:
            ingested += 1
            total_chunks += created
    return IngestionResult(jobs_ingested=ingested, chunks_created=total_chunks)


if __name__ == "__main__":
    # Standalone demo. Chunking runs locally; ingestion needs DB + Adzuna creds.
    #   python -m agents.jd_ingestion_agent
    sample = (
        "We are hiring a Machine Learning Engineer. You will build and deploy models "
        "using Python and PyTorch. Responsibilities include designing data pipelines, "
        "running experiments, and monitoring models in production on AWS."
    )
    pieces = chunk_text(sample, max_chars=120)
    print(f"chunked sample into {len(pieces)} pieces:")
    for i, piece in enumerate(pieces, 1):
        print(f"  {i}. {piece}")

    try:
        result = ingest_role("data scientist", results_per_page=3)
        print(f"ingested {result.jobs_ingested} jobs, {result.chunks_created} chunks")
    except JDScrapeError as exc:
        print("Live ingestion skipped:", exc)
