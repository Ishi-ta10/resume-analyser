---
title: Resume Analyser API
emoji: 📄
colorFrom: indigo
colorTo: blue
sdk: docker
app_port: 7860
pinned: false
---

# Resume Analyser + Interview Prep — Backend API

FastAPI service powering the Resume Analyser + Interview Prep Agent. It combines
Retrieval-Augmented Generation over a job-description corpus, classical
scikit-learn models for scoring, and a LangGraph agent for the mock interview
loop.

This Space hosts **only the backend**. The React frontend is deployed separately
(e.g. on Vercel) and talks to this API.

## Endpoints

- `GET  /health` — liveness probe
- `POST /upload-resume` — parse a PDF/DOCX resume
- `POST /analyze-gaps` — produce a skills-gap report
- `POST /start-interview` / `POST /submit-answer` — run the mock interview
- Interactive docs at `/docs`

## Configuration

Set these as **Space secrets** (Settings → Variables and secrets):

| Name | Description |
|------|-------------|
| `SUPABASE_URL` | Supabase project URL |
| `SUPABASE_KEY` | Supabase `service_role` key |
| `GROQ_API_KEY` | Groq API key |
| `FRONTEND_ORIGINS` | Comma-separated allowed origins (your Vercel URL) |
