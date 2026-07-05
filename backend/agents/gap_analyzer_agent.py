"""Gap analyzer agent.

Orchestrates the full resume-vs-role analysis by composing the RAG retriever
and the classical-ML modules into one structured report:

    parse resume (already done upstream)
        -> retrieve JD context (RAG)
        -> matched vs missing skills (frequency-weighted over retrieved chunks)
        -> predict seniority + fit score (ML)
        -> cluster + project the resume's skills (ML)
        -> resume anomaly detection (ML)
        -> GapReport (persisted to `gap_reports`)

The heavy lifting is split into `analyze_gaps_core` (pure orchestration over
inputs, no I/O — easy to test) and `analyze_gaps` (fetches the resume, runs
retrieval, and persists the result).
"""

from __future__ import annotations

from collections import Counter

import numpy as np
from pydantic import BaseModel

from db.supabase_client import get_supabase
from ml.anomaly_detector import AnomalyReport, detect_anomalies
from ml.fit_score_model import compute_features, predict_fit_score
from ml.seniority_classifier import predict_seniority
from ml.skill_clustering import ClusterSummary, SkillPoint, cluster_skills
from parsers.resume_parser import ParsedResume
from rag.retriever import RetrievedChunk, retrieve_jd_chunks


class WeightedSkill(BaseModel):
    """A skill and how central it is to the target role (0-1 frequency)."""

    skill: str
    weight: float


class GapReport(BaseModel):
    """Full structured output of the gap analysis."""

    id: str | None = None
    resume_id: str | None = None
    target_role: str
    target_seniority: str | None = None
    predicted_seniority: str | None = None
    fit_score: float
    matched_skills: list[WeightedSkill]
    missing_skills: list[WeightedSkill]
    skill_points: list[SkillPoint]
    skill_clusters: list[ClusterSummary]
    anomaly: AnomalyReport
    retrieved_chunks: int
    avg_similarity: float
    trending_skills: list[WeightedSkill] = []


class GapAnalysisError(RuntimeError):
    """Raised when the gap analysis cannot be completed."""


def _skill_frequencies(chunks: list[RetrievedChunk]) -> Counter:
    """Count, per skill, how many retrieved chunks mention it."""
    from parsers.resume_parser import extract_skills

    counter: Counter = Counter()
    for chunk in chunks:
        for skill in set(extract_skills(chunk.chunk_text or "")):
            counter[skill] += 1
    return counter


def _dominant_seniority(chunks: list[RetrievedChunk]) -> str | None:
    labels = [c.seniority for c in chunks if c.seniority]
    if not labels:
        return None
    return Counter(labels).most_common(1)[0][0]


def analyze_gaps_core(
    parsed: ParsedResume,
    target_role: str,
    jd_chunks: list[RetrievedChunk],
    target_seniority: str | None = None,
    resume_id: str | None = None,
) -> GapReport:
    """Run the full analysis given an already-parsed resume and JD chunks.

    This function performs no network I/O, so it is deterministic and testable.
    """
    if not jd_chunks:
        raise GapAnalysisError(
            f"No job-description context was retrieved for '{target_role}'. "
            "The corpus may not contain this role, or retrieval returned nothing."
        )

    resume_skills = list(parsed.skills)
    resume_lower = {s.lower() for s in resume_skills}

    # --- matched vs missing skills (frequency-weighted over retrieved chunks) ---
    freqs = _skill_frequencies(jd_chunks)
    n_chunks = max(1, len(jd_chunks))
    matched: list[WeightedSkill] = []
    missing: list[WeightedSkill] = []
    for skill, count in freqs.most_common():
        weighted = WeightedSkill(skill=skill, weight=round(count / n_chunks, 3))
        if skill.lower() in resume_lower:
            matched.append(weighted)
        else:
            missing.append(weighted)

    # --- seniority prediction + fit score ---
    # The seniority classifier trains from the DB on first use; if that is not
    # possible (no DB / no artifact) we degrade gracefully rather than failing
    # the whole analysis — the fit-score model just falls back to a neutral
    # seniority_match feature.
    predicted_seniority: str | None = None
    if parsed.raw_text:
        try:
            predicted_seniority = predict_seniority(parsed.raw_text)
        except Exception:  # noqa: BLE001 - degrade gracefully on any training/IO error
            predicted_seniority = None
    target_seniority = target_seniority or _dominant_seniority(jd_chunks)
    features = compute_features(
        resume_skills=resume_skills,
        jd_chunks=jd_chunks,
        resume_seniority=predicted_seniority,
        target_seniority=target_seniority,
    )
    fit_score = predict_fit_score(features)

    # --- skill clustering / PCA projection ---
    skill_points, skill_clusters = cluster_skills(resume_skills, n_clusters=4)

    # --- anomaly detection ---
    anomaly = detect_anomalies(parsed)

    sims = [c.similarity for c in jd_chunks if c.similarity is not None]
    avg_similarity = round(float(np.clip(np.mean(sims), 0.0, 1.0)), 4) if sims else 0.0

    # Top JD skills act as the "trending skills for this role" panel.
    trending = [WeightedSkill(skill=s, weight=round(c / n_chunks, 3)) for s, c in freqs.most_common(12)]

    return GapReport(
        resume_id=resume_id,
        target_role=target_role,
        target_seniority=target_seniority,
        predicted_seniority=predicted_seniority,
        fit_score=fit_score,
        matched_skills=matched,
        missing_skills=missing,
        skill_points=skill_points,
        skill_clusters=skill_clusters,
        anomaly=anomaly,
        retrieved_chunks=len(jd_chunks),
        avg_similarity=avg_similarity,
        trending_skills=trending,
    )


# ---------------------------------------------------------------------------
# Database-backed entry point
# ---------------------------------------------------------------------------
def fetch_parsed_resume(resume_id: str) -> ParsedResume:
    client = get_supabase()
    rows = client.table("resumes").select("parsed_json, raw_text").eq("id", resume_id).limit(1).execute().data
    if not rows:
        raise GapAnalysisError(f"Resume {resume_id} not found.")
    row = rows[0]
    parsed_json = row.get("parsed_json") or {}
    if not parsed_json:
        # Fall back to a minimal object if only raw text was stored.
        return ParsedResume(raw_text=row.get("raw_text") or "")
    return ParsedResume(**parsed_json)


def _to_db_row(report: GapReport) -> dict:
    return {
        "resume_id": report.resume_id,
        "target_role": report.target_role,
        "matched_skills": [ws.model_dump() for ws in report.matched_skills],
        "missing_skills": [ws.model_dump() for ws in report.missing_skills],
        "fit_score": report.fit_score,
        "cluster_breakdown": {
            "points": [p.model_dump() for p in report.skill_points],
            "clusters": [c.model_dump() for c in report.skill_clusters],
            "anomaly": report.anomaly.model_dump(),
            "trending_skills": [ws.model_dump() for ws in report.trending_skills],
            "meta": {
                "predicted_seniority": report.predicted_seniority,
                "target_seniority": report.target_seniority,
                "retrieved_chunks": report.retrieved_chunks,
                "avg_similarity": report.avg_similarity,
            },
        },
    }


def gap_report_from_row(row: dict) -> GapReport:
    """Reconstruct a `GapReport` from a `gap_reports` table row."""
    breakdown = row.get("cluster_breakdown") or {}
    meta = breakdown.get("meta", {})
    anomaly = breakdown.get("anomaly") or {"is_anomaly": False, "score": 0.0, "reasons": [], "features": {}}
    return GapReport(
        id=row.get("id"),
        resume_id=row.get("resume_id"),
        target_role=row.get("target_role", ""),
        target_seniority=meta.get("target_seniority"),
        predicted_seniority=meta.get("predicted_seniority"),
        fit_score=row.get("fit_score") or 0.0,
        matched_skills=[WeightedSkill(**ws) for ws in (row.get("matched_skills") or [])],
        missing_skills=[WeightedSkill(**ws) for ws in (row.get("missing_skills") or [])],
        skill_points=[SkillPoint(**p) for p in breakdown.get("points", [])],
        skill_clusters=[ClusterSummary(**c) for c in breakdown.get("clusters", [])],
        anomaly=AnomalyReport(**anomaly),
        retrieved_chunks=meta.get("retrieved_chunks", 0),
        avg_similarity=meta.get("avg_similarity", 0.0),
        trending_skills=[WeightedSkill(**ws) for ws in breakdown.get("trending_skills", [])],
    )


def persist_gap_report(report: GapReport) -> str:
    client = get_supabase()
    inserted = client.table("gap_reports").insert(_to_db_row(report)).execute().data
    if not inserted:
        raise GapAnalysisError("Failed to persist gap report.")
    return inserted[0]["id"]


def analyze_gaps(
    resume_id: str,
    target_role: str,
    match_count: int = 8,
    persist: bool = True,
) -> GapReport:
    """Full DB-backed gap analysis for a stored resume and target role."""
    parsed = fetch_parsed_resume(resume_id)
    query_text = ", ".join(parsed.skills) if parsed.skills else parsed.raw_text[:2000]

    chunks = retrieve_jd_chunks(query_text, target_role=target_role, match_count=match_count)
    report = analyze_gaps_core(parsed, target_role, chunks, resume_id=resume_id)

    if persist:
        report.id = persist_gap_report(report)
    return report


if __name__ == "__main__":
    # Standalone demo of the ORCHESTRATION (real ML) using fixture JD chunks so
    # it runs without Supabase.  python -m agents.gap_analyzer_agent
    demo_resume = ParsedResume(
        raw_text=(
            "Data scientist with 4 years of experience building ML models in "
            "Python and scikit-learn, deploying with Docker on AWS."
        ),
        skills=["Python", "scikit-learn", "SQL", "Docker", "AWS", "statistics", "Pandas"],
        years_experience=4,
        education=["B.S. in Computer Science, 2019"],
        titles=["Data Scientist"],
        graduation_year=2019,
        detected_years=[2019, 2021, 2023],
    )
    fixture_chunks = [
        RetrievedChunk(chunk_text="Build ML models with Python, scikit-learn and PyTorch. Deploy with Docker and Kubernetes on AWS.", role_title="Data Scientist", seniority="mid", similarity=0.71),
        RetrievedChunk(chunk_text="Strong SQL, statistics and experimentation (A/B testing). Communication with stakeholders.", role_title="Data Scientist", seniority="mid", similarity=0.63),
        RetrievedChunk(chunk_text="Experience with Spark, Airflow data pipelines and MLOps model monitoring.", role_title="Data Scientist", seniority="mid", similarity=0.55),
    ]
    report = analyze_gaps_core(demo_resume, "Data Scientist", fixture_chunks)
    print(f"fit_score          : {report.fit_score}")
    print(f"predicted_seniority: {report.predicted_seniority} (target {report.target_seniority})")
    print(f"matched            : {[s.skill for s in report.matched_skills]}")
    print(f"missing            : {[s.skill for s in report.missing_skills]}")
    print(f"clusters           : {[(c.cluster_id, c.skills) for c in report.skill_clusters]}")
    print(f"anomaly            : {report.anomaly.is_anomaly} {report.anomaly.reasons}")
    print(f"avg_similarity     : {report.avg_similarity}")
