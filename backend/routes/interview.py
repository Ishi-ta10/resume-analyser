"""Interview simulator endpoints (backed by the LangGraph agent)."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from agents.gap_analyzer_agent import gap_report_from_row
from agents.interview_agent import InterviewError, start_session, submit_answer
from db.supabase_client import get_supabase
from rag.retriever import RetrievalError, retrieve_jd_chunks

router = APIRouter(tags=["interview"])

MAX_TURNS = 5


class StartInterviewRequest(BaseModel):
    resume_id: str
    gap_report_id: str


class StartInterviewResponse(BaseModel):
    session_id: str
    question: str
    turn_number: int


class SubmitAnswerRequest(BaseModel):
    session_id: str
    answer: str


class SubmitAnswerResponse(BaseModel):
    turn_number: int | None = None
    star_scores: dict | None = None
    ml_quality_label: str | None = None
    feedback: str | None = None
    done: bool = False
    next_question: str | None = None


class TurnSummary(BaseModel):
    turn_number: int | None = None
    question: str | None = None
    answer: str | None = None
    star_scores: dict | None = None
    ml_quality_label: str | None = None
    feedback: str | None = None


class InterviewReport(BaseModel):
    session_id: str
    status: str
    target_role: str | None = None
    num_turns: int
    average_star: dict
    turns: list[TurnSummary]


def _build_gap_summary(gap) -> str:
    matched = ", ".join(s.skill for s in gap.matched_skills[:8]) or "none detected"
    missing = ", ".join(s.skill for s in gap.missing_skills[:10]) or "none detected"
    return (
        f"Target role: {gap.target_role} ({gap.target_seniority or 'mid'}). "
        f"Fit score: {gap.fit_score}/100. "
        f"Matched skills: {matched}. Missing/weak skills to probe: {missing}."
    )


@router.post("/start-interview", response_model=StartInterviewResponse)
def start_interview(body: StartInterviewRequest) -> StartInterviewResponse:
    """Create a session and return the first (grounded) interview question."""
    try:
        client = get_supabase()
        rows = client.table("gap_reports").select("*").eq("id", body.gap_report_id).limit(1).execute().data
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    if not rows:
        raise HTTPException(status_code=404, detail="Gap report not found.")

    gap = gap_report_from_row(rows[0])
    gap_summary = _build_gap_summary(gap)

    # Ground the interview in retrieved JD context for the target role.
    query = ", ".join(
        [s.skill for s in gap.missing_skills[:8]] + [s.skill for s in gap.matched_skills[:4]]
    ) or gap.target_role
    try:
        chunks = retrieve_jd_chunks(query, target_role=gap.target_role, match_count=6)
    except RetrievalError:
        chunks = []
    jd_context = "\n".join(c.chunk_text for c in chunks)

    # Create the session row first so we have a stable id to key the graph on.
    try:
        session_rows = (
            client.table("interview_sessions")
            .insert(
                {
                    "resume_id": body.resume_id,
                    "gap_report_id": body.gap_report_id,
                    "status": "active",
                }
            )
            .execute()
            .data
        )
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=503, detail=f"Could not create interview session: {exc}") from exc
    if not session_rows:
        raise HTTPException(status_code=500, detail="Failed to create interview session.")
    session_id = session_rows[0]["id"]

    try:
        first = start_session(
            session_id=session_id,
            target_role=gap.target_role,
            target_seniority=gap.target_seniority,
            gap_summary=gap_summary,
            jd_context=jd_context,
            max_turns=MAX_TURNS,
        )
    except InterviewError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    return StartInterviewResponse(
        session_id=session_id,
        question=first["question"] or "",
        turn_number=first["turn_number"],
    )


@router.post("/submit-answer", response_model=SubmitAnswerResponse)
def submit_answer_route(body: SubmitAnswerRequest) -> SubmitAnswerResponse:
    """Score an answer, persist the turn, and return feedback + next question."""
    if not body.answer or not body.answer.strip():
        raise HTTPException(status_code=400, detail="Answer must not be empty.")

    try:
        result = submit_answer(body.session_id, body.answer)
    except InterviewError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    # Persist the completed turn.
    try:
        client = get_supabase()
        client.table("interview_turns").insert(
            {
                "session_id": body.session_id,
                "question": result.get("question"),
                "answer": result.get("answer"),
                "star_scores": result.get("star_scores"),
                "ml_quality_label": result.get("ml_quality_label"),
                "feedback": result.get("feedback"),
                "turn_number": result.get("turn_number"),
            }
        ).execute()
        if result.get("done"):
            client.table("interview_sessions").update({"status": "completed"}).eq("id", body.session_id).execute()
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=503, detail=f"Could not persist interview turn: {exc}") from exc

    return SubmitAnswerResponse(
        turn_number=result.get("turn_number"),
        star_scores=result.get("star_scores"),
        ml_quality_label=result.get("ml_quality_label"),
        feedback=result.get("feedback"),
        done=bool(result.get("done")),
        next_question=result.get("next_question"),
    )


@router.get("/interview-report/{session_id}", response_model=InterviewReport)
def interview_report(session_id: str) -> InterviewReport:
    """Full session recap with per-turn STAR scores and averages."""
    try:
        client = get_supabase()
        sessions = client.table("interview_sessions").select("*").eq("id", session_id).limit(1).execute().data
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    if not sessions:
        raise HTTPException(status_code=404, detail="Interview session not found.")
    session = sessions[0]

    turns_rows = (
        client.table("interview_turns")
        .select("*")
        .eq("session_id", session_id)
        .order("turn_number")
        .execute()
        .data
        or []
    )

    # Resolve the target role via the linked gap report (best-effort).
    target_role = None
    if session.get("gap_report_id"):
        gap_rows = (
            client.table("gap_reports").select("target_role").eq("id", session["gap_report_id"]).limit(1).execute().data
        )
        if gap_rows:
            target_role = gap_rows[0].get("target_role")

    # Average STAR scores across turns.
    components = ["situation", "task", "action", "result"]
    sums = {c: 0.0 for c in components}
    overall_sum = 0.0
    counted = 0
    turns: list[TurnSummary] = []
    for row in turns_rows:
        star = row.get("star_scores") or {}
        if star:
            counted += 1
            for c in components:
                comp = star.get(c) or {}
                sums[c] += float(comp.get("score", 0) or 0)
            overall_sum += float(star.get("overall", 0) or 0)
        turns.append(
            TurnSummary(
                turn_number=row.get("turn_number"),
                question=row.get("question"),
                answer=row.get("answer"),
                star_scores=star,
                ml_quality_label=row.get("ml_quality_label"),
                feedback=row.get("feedback"),
            )
        )

    average_star = {c: round(sums[c] / counted, 2) for c in components} if counted else {}
    if counted:
        average_star["overall"] = round(overall_sum / counted, 2)

    return InterviewReport(
        session_id=session_id,
        status=session.get("status", "unknown"),
        target_role=target_role,
        num_turns=len(turns),
        average_star=average_star,
        turns=turns,
    )
