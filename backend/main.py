"""FastAPI application entry point.

Run locally (from the `backend/` directory) with:
    uvicorn main:app --reload

Heavy resources (the sentence-transformers model, spaCy pipeline, and the
trained scikit-learn models) are loaded lazily on first use rather than at
import time, so the server starts fast and only pays the cost for features
that are actually exercised.
"""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from config import get_settings

settings = get_settings()

app = FastAPI(
    title="Resume Analyser + Interview Prep Agent",
    description=(
        "RAG + classical ML + LangGraph agents for resume gap analysis and "
        "interview simulation."
    ),
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    # Explicit origins come from the FRONTEND_ORIGINS env var (e.g. a custom domain).
    allow_origins=settings.cors_origins,
    # The regex additionally allows, with no config changes:
    #   * any localhost / 127.0.0.1 port (Vite may pick 5174 if 5173 is taken),
    #   * every Vercel deployment (production + preview URLs), and
    #   * every Netlify deployment.
    allow_origin_regex=(
        r"https?://(localhost|127\.0\.0\.1)(:\d+)?"
        r"|https://([a-z0-9-]+\.)*vercel\.app"
        r"|https://([a-z0-9-]+\.)*netlify\.app"
    ),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health", tags=["system"])
def health() -> dict[str, str]:
    """Liveness probe used by the frontend and by the hosting platform."""
    return {"status": "ok"}


# --- HTTP routers --------------------------------------------------------
from routes import gap_analysis, interview, resume  # noqa: E402  (imported after app init)

app.include_router(resume.router)
app.include_router(gap_analysis.router)
app.include_router(interview.router)
