"""Gap-analysis + JD-corpus insight endpoints."""

from __future__ import annotations

from collections import Counter

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from agents.gap_analyzer_agent import (
    GapAnalysisError,
    GapReport,
    analyze_gaps,
    gap_report_from_row,
)
from db.supabase_client import get_supabase
from ml.topic_model import fit_topic_model
from rag.retriever import RetrievalError

router = APIRouter(tags=["gap-analysis"])


class AnalyzeGapsRequest(BaseModel):
    resume_id: str
    target_role: str


class TrendingSkill(BaseModel):
    skill: str
    weight: float


class RoleCount(BaseModel):
    role_title: str
    seniority: str | None = None
    count: int


class CorpusStats(BaseModel):
    total_jds: int
    total_chunks: int
    topics: dict[int, list[str]]
    trending_skills: list[TrendingSkill]
    roles: list[RoleCount]


@router.post("/analyze-gaps", response_model=GapReport)
def analyze_gaps_route(body: AnalyzeGapsRequest) -> GapReport:
    """Run the gap analyzer agent for a stored resume against a target role."""
    try:
        return analyze_gaps(body.resume_id, body.target_role)
    except GapAnalysisError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RetrievalError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except RuntimeError as exc:  # missing Supabase credentials, etc.
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.get("/gap-report/{report_id}", response_model=GapReport)
def get_gap_report(report_id: str) -> GapReport:
    """Fetch a previously computed gap report by id."""
    try:
        client = get_supabase()
        rows = client.table("gap_reports").select("*").eq("id", report_id).limit(1).execute().data
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    if not rows:
        raise HTTPException(status_code=404, detail="Gap report not found.")
    return gap_report_from_row(rows[0])


@router.get("/jd-corpus/stats", response_model=CorpusStats)
def jd_corpus_stats() -> CorpusStats:
    """Topic clusters + trending skills across the whole JD corpus (dashboard)."""
    from parsers.resume_parser import extract_skills

    try:
        client = get_supabase()
        corpus = client.table("jd_corpus").select("role_title, seniority").execute().data or []
        chunks = client.table("jd_chunks").select("chunk_text").execute().data or []
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    chunk_texts = [c["chunk_text"] for c in chunks if (c.get("chunk_text") or "").strip()]

    # Topics (guard against a tiny corpus).
    topics: dict[int, list[str]] = {}
    if len(chunk_texts) >= 2:
        try:
            topics, _labels = fit_topic_model(chunk_texts, n_topics=5, method="nmf")
        except Exception:  # noqa: BLE001 - topics are best-effort
            topics = {}

    # Trending skills = frequency of gazetteer skills across chunks.
    skill_counter: Counter = Counter()
    for text in chunk_texts:
        for skill in set(extract_skills(text)):
            skill_counter[skill] += 1
    denom = max(1, len(chunk_texts))
    trending = [
        TrendingSkill(skill=skill, weight=round(count / denom, 3))
        for skill, count in skill_counter.most_common(15)
    ]

    # Role distribution.
    role_counter: Counter = Counter()
    for row in corpus:
        role_counter[(row.get("role_title", ""), row.get("seniority"))] += 1
    roles = [
        RoleCount(role_title=rt, seniority=sen, count=count)
        for (rt, sen), count in role_counter.most_common()
    ]

    return CorpusStats(
        total_jds=len(corpus),
        total_chunks=len(chunk_texts),
        topics=topics,
        trending_skills=trending,
        roles=roles,
    )
