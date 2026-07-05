"""Interview simulator agent — a LangGraph state machine.

The mock interview is a stateful, branching loop, which is exactly what
LangGraph models well. The graph has three nodes:

    generate_question -> (interrupt: await answer) -> score_answer -> decide_next
                                   ^                                      |
                                   +--------------- loop -----------------+

`interrupt_before=["score_answer"]` pauses the graph after a question is
generated so the HTTP layer can collect the candidate's answer, then resumes it
to score the answer and decide whether to ask another question or end. All
conversation history lives in the graph state (via a checkpointer keyed by
session id), so questions never repeat and follow-ups adapt to prior answers.

Question generation uses the fast/cheap model (`llama-3.1-8b-instant`) since it
is a high-frequency call, while STAR scoring uses the stronger reasoning model
(`llama-3.3-70b-versatile`). An independent scikit-learn answer-quality
classifier cross-checks the LLM's qualitative scoring.

Note: the checkpointer is an in-memory `MemorySaver`, so live sessions live for
the lifetime of the server process (fine for a single-instance deployment).
Every turn is also persisted to Postgres by the route layer for durability and
reporting.
"""

from __future__ import annotations

from typing import Optional, TypedDict

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph

from config import get_settings
from groq_client import GroqError, chat, chat_json
from ml.answer_quality_model import predict_quality

DEFAULT_MAX_TURNS = 5


class InterviewState(TypedDict, total=False):
    session_id: str
    target_role: str
    target_seniority: Optional[str]
    gap_summary: str
    jd_context: str
    questions: list[str]
    answers: list[str]
    turns: list[dict]
    pending_answer: Optional[str]
    current_question: Optional[str]
    turn_number: int
    max_turns: int
    done: bool


class InterviewError(RuntimeError):
    """Raised when an interview action cannot be completed."""


# ---------------------------------------------------------------------------
# Prompt construction
# ---------------------------------------------------------------------------
def _question_prompt(state: InterviewState) -> list[dict]:
    role = state.get("target_role", "the role")
    seniority = state.get("target_seniority") or "mid"
    history_lines = []
    for i, (q, a) in enumerate(zip(state.get("questions", []), state.get("answers", [])), 1):
        history_lines.append(f"Q{i}: {q}\nA{i}: {a}")
    history = "\n".join(history_lines) if history_lines else "(no questions asked yet)"

    system = (
        f"You are a senior technical interviewer for a {seniority}-level {role} position. "
        "Ask ONE focused interview question at a time. Ground your questions in the "
        "candidate's skill gaps and the job requirements provided. Do NOT repeat earlier "
        "questions; build on and probe the candidate's previous answers. Prefer behavioural "
        "or scenario questions that invite a STAR-style response. Return ONLY the question text."
    )
    user = (
        f"Job requirement context:\n{state.get('jd_context', '')[:1500]}\n\n"
        f"Candidate skill gaps to probe:\n{state.get('gap_summary', '')}\n\n"
        f"Interview so far:\n{history}\n\n"
        "Write the next interview question."
    )
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def _star_prompt(question: str, answer: str, role: str) -> list[dict]:
    system = (
        "You are an expert interview coach. Score the candidate's answer using the STAR "
        "framework (Situation, Task, Action, Result). Respond with a JSON object with keys "
        "'situation', 'task', 'action', 'result' — each an object with an integer 'score' from "
        "0 to 10 and a short 'feedback' string — plus an 'overall_feedback' string with one or "
        "two sentences of actionable advice."
    )
    user = f"Role: {role}\n\nQuestion: {question}\n\nCandidate answer: {answer}"
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


# ---------------------------------------------------------------------------
# STAR scoring (Groq) + normalisation
# ---------------------------------------------------------------------------
def _coerce_component(raw: dict | None) -> dict:
    raw = raw or {}
    try:
        score = int(round(float(raw.get("score", 0))))
    except (TypeError, ValueError):
        score = 0
    score = max(0, min(10, score))
    return {"score": score, "feedback": str(raw.get("feedback", "")).strip()}


def score_answer_star(question: str, answer: str, role: str) -> dict:
    """Ask Groq for a STAR breakdown and normalise it into a stable schema."""
    raw = chat_json(_star_prompt(question, answer, role), temperature=0.2, max_tokens=700)
    components = {key: _coerce_component(raw.get(key)) for key in ("situation", "task", "action", "result")}
    overall = round(sum(c["score"] for c in components.values()) / 4.0, 2)
    return {
        **components,
        "overall": overall,
        "overall_feedback": str(raw.get("overall_feedback", "")).strip(),
    }


# ---------------------------------------------------------------------------
# Graph nodes
# ---------------------------------------------------------------------------
def generate_question(state: InterviewState) -> dict:
    try:
        # Cheap/fast model — question generation is a high-frequency call.
        question = chat(
            _question_prompt(state),
            model=get_settings().groq_model_fast,
            temperature=0.8,
            max_tokens=200,
        ).strip()
    except GroqError as exc:
        raise InterviewError(f"Could not generate a question: {exc}") from exc
    if not question:
        raise InterviewError("The question generator returned an empty question.")
    questions = list(state.get("questions", [])) + [question]
    return {"questions": questions, "current_question": question, "pending_answer": None}


def score_answer(state: InterviewState) -> dict:
    answer = (state.get("pending_answer") or "").strip()
    question = state.get("current_question") or ""
    role = state.get("target_role", "the role")

    if not answer:
        raise InterviewError("No answer was provided to score.")

    star = score_answer_star(question, answer, role)

    # Independent ML cross-check of answer quality.
    try:
        quality = predict_quality(answer)
        ml_label = quality.label
        ml_confidence = quality.confidence
    except Exception:  # noqa: BLE001 - never fail the interview on the cross-check
        ml_label = "unknown"
        ml_confidence = 0.0

    feedback = star.get("overall_feedback", "")
    turn_record = {
        "turn_number": len(state.get("turns", [])),
        "question": question,
        "answer": answer,
        "star_scores": star,
        "ml_quality_label": ml_label,
        "ml_confidence": ml_confidence,
        "feedback": feedback,
    }
    turns = list(state.get("turns", [])) + [turn_record]
    answers = list(state.get("answers", [])) + [answer]
    return {"turns": turns, "answers": answers, "pending_answer": None}


def decide_next(state: InterviewState) -> dict:
    turn_number = state.get("turn_number", 0) + 1
    done = turn_number >= state.get("max_turns", DEFAULT_MAX_TURNS)
    return {"turn_number": turn_number, "done": done}


def _route_after_decide(state: InterviewState) -> str:
    return "end" if state.get("done") else "continue"


# ---------------------------------------------------------------------------
# Compiled graph (module singleton with in-memory checkpointer)
# ---------------------------------------------------------------------------
def build_graph():
    builder = StateGraph(InterviewState)
    builder.add_node("generate_question", generate_question)
    builder.add_node("score_answer", score_answer)
    builder.add_node("decide_next", decide_next)

    builder.add_edge(START, "generate_question")
    builder.add_edge("generate_question", "score_answer")
    builder.add_edge("score_answer", "decide_next")
    builder.add_conditional_edges(
        "decide_next", _route_after_decide, {"continue": "generate_question", "end": END}
    )
    # Pause after a question is generated, before scoring, to await the answer.
    return builder.compile(checkpointer=MemorySaver(), interrupt_before=["score_answer"])


_graph = build_graph()


def _config(session_id: str) -> dict:
    return {"configurable": {"thread_id": session_id}}


# ---------------------------------------------------------------------------
# Public API used by the routes
# ---------------------------------------------------------------------------
def start_session(
    session_id: str,
    target_role: str,
    target_seniority: str | None,
    gap_summary: str,
    jd_context: str,
    max_turns: int = DEFAULT_MAX_TURNS,
) -> dict:
    """Kick off a session; runs the graph up to the first question."""
    config = _config(session_id)
    initial: InterviewState = {
        "session_id": session_id,
        "target_role": target_role,
        "target_seniority": target_seniority,
        "gap_summary": gap_summary,
        "jd_context": jd_context,
        "questions": [],
        "answers": [],
        "turns": [],
        "pending_answer": None,
        "current_question": None,
        "turn_number": 0,
        "max_turns": max_turns,
        "done": False,
    }
    _graph.invoke(initial, config)
    state = _graph.get_state(config).values
    return {"question": state.get("current_question"), "turn_number": state.get("turn_number", 0)}


def submit_answer(session_id: str, answer: str) -> dict:
    """Score an answer and advance the graph; returns feedback + next question."""
    config = _config(session_id)
    snapshot = _graph.get_state(config)
    if not snapshot.values:
        raise InterviewError(
            "Interview session not found or has expired. Please start a new interview."
        )

    _graph.update_state(config, {"pending_answer": answer})
    _graph.invoke(None, config)
    state = _graph.get_state(config).values

    last_turn = state.get("turns", [])[-1] if state.get("turns") else {}
    done = bool(state.get("done"))
    return {
        "turn_number": last_turn.get("turn_number"),
        "question": last_turn.get("question"),
        "answer": last_turn.get("answer"),
        "star_scores": last_turn.get("star_scores"),
        "ml_quality_label": last_turn.get("ml_quality_label"),
        "ml_confidence": last_turn.get("ml_confidence"),
        "feedback": last_turn.get("feedback"),
        "done": done,
        "next_question": None if done else state.get("current_question"),
    }


if __name__ == "__main__":
    # Smoke test — requires GROQ_API_KEY. Runs a tiny 2-turn interview.
    #   python -m agents.interview_agent
    try:
        first = start_session(
            session_id="demo-session",
            target_role="Data Scientist",
            target_seniority="mid",
            gap_summary="Missing: MLOps, Spark, A/B testing, model monitoring.",
            jd_context="Build and deploy ML models; run experiments; monitor models in production.",
            max_turns=2,
        )
        print("Q1:", first["question"])
        step = submit_answer(
            "demo-session",
            "At my last job I built a churn model in scikit-learn, deployed it with Docker, "
            "and it reduced churn by 15% over two quarters.",
        )
        print(f"STAR overall: {step['star_scores']['overall']} | ML label: {step['ml_quality_label']}")
        print("Feedback:", step["feedback"])
        print("Q2:", step["next_question"])
    except InterviewError as exc:
        print("Interview demo skipped:", exc)
