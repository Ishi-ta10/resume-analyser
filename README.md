# Resume Analyser + Interview Prep Agent

An end-to-end AI/ML application that analyses a resume against real job
descriptions, produces a skills-gap report, and then runs an adaptive,
multi-turn mock interview grounded in that report.

This is deliberately **not** a thin LLM wrapper. It combines three distinct
techniques, each used where it is genuinely the right tool:

- **RAG** (Retrieval-Augmented Generation) over a corpus of job descriptions,
- **Classical machine learning** (scikit-learn) for structured scoring and
  clustering, and
- **Agent orchestration** (LangGraph) for the stateful interview loop.

---

## Architecture

```
                         ┌──────────────────────────────────────────┐
                         │                Frontend                  │
                         │        React + Vite + TS + Tailwind       │
                         │  Upload → GapDashboard → Interview → Recap │
                         └───────────────┬──────────────────────────┘
                                         │  REST (TanStack Query)
                                         ▼
        ┌────────────────────────────────────────────────────────────────┐
        │                          FastAPI backend                        │
        │                                                                 │
        │   routes/  ─────────────────────────────────────────────────┐  │
        │                                                              │  │
        │   ┌───────────────┐   ┌──────────────────┐   ┌────────────┐ │  │
        │   │ resume_parser │   │  gap_analyzer     │   │ interview  │ │  │
        │   │ pdfplumber /  │   │  agent            │   │ agent      │ │  │
        │   │ docx / spaCy  │   │  (orchestrator)   │   │ (LangGraph)│ │  │
        │   └──────┬────────┘   └───────┬──────────┘   └─────┬──────┘ │  │
        │          │                    │                    │        │  │
        │          ▼                    ▼                    ▼        │  │
        │   ┌──────────────┐   ┌──────────────────┐   ┌────────────┐ │  │
        │   │  rag/        │   │  ml/             │   │  Groq LLM  │ │  │
        │   │  embedder +  │   │  topic model,    │   │ llama-3.3  │ │  │
        │   │  retriever   │   │  seniority clf,  │   │ / 3.1-8b   │ │  │
        │   │              │   │  clustering,     │   └────────────┘ │  │
        │   │              │   │  fit score,      │                  │  │
        │   │              │   │  answer quality, │                  │  │
        │   │              │   │  anomaly detect  │                  │  │
        │   └──────┬───────┘   └───────┬──────────┘                  │  │
        └──────────┼───────────────────┼─────────────────────────────┘  │
                   │                   │                                 │
                   ▼                   ▼                                 │
        ┌────────────────────────────────────────────────────────────────┐
        │                     Supabase (Postgres + pgvector)              │
        │  jd_corpus · jd_chunks (+ match_jd_chunks RPC)                   │
        │  resumes · gap_reports · interview_sessions · interview_turns   │
        └────────────────────────────────────────────────────────────────┘
```

---

## Why each technique is used where it is

**RAG over the JD corpus (retrieval, not fine-tuning).**
Job requirements change constantly and are role-specific. Rather than baking
knowledge into a model, we embed job-description chunks with
`all-MiniLM-L6-v2` and retrieve the most relevant ones for a target role at
query time via Supabase pgvector (`match_jd_chunks`). This keeps the "ground
truth" of what a role requires in data we can update, and it grounds both the
gap analysis and the interview questions in real postings — reducing
hallucination and making every claim traceable to a source chunk.

**Classical ML for anything structured, scored, or explainable.**
LLMs are weak at consistent numeric scoring and give you no model to inspect.
So the structured work is done with scikit-learn:

- **Topic modeling (LDA/NMF)** discovers latent skill themes across the corpus
  without a hand-written taxonomy.
- **Seniority classifier (LogisticRegression on TF-IDF)** predicts mid vs
  senior from text — a cheap, explainable signal reused as a fit-score feature.
- **Skill clustering (KMeans + PCA)** groups a resume's skills into families
  and projects them to 2D for visualization — again, no hardcoded categories.
- **Fit-score model (Ridge / GradientBoosting regression)** turns engineered
  features (skill overlap, seniority match, retrieval similarity, keyword
  density) into a calibrated 0–100 score that is reproducible and debuggable.
- **Answer-quality classifier (LogisticRegression)** cross-checks the LLM's
  qualitative STAR scoring with an independent, feature-based strong/weak label.
- **Anomaly detector (IsolationForest)** flags resume red flags (employment
  gaps, date inconsistencies) statistically rather than by prompt.

**Agents (LangGraph) for the one genuinely stateful, branching workflow.**
The mock interview is a loop with memory: generate a question, wait for the
answer, score it, then decide whether to follow up or move on — never
repeating and adapting to prior answers. That is a state machine, which is
exactly what LangGraph models cleanly. The Groq LLM
(`llama-3.3-70b-versatile`) does the language-heavy generation and qualitative
scoring inside those nodes, while the graph owns the control flow and state.

---

## Repository layout

```
resume-analyser/
├── backend/                 # FastAPI + LangGraph + scikit-learn + Supabase
│   ├── main.py              # app entry point (CORS, routers, /health)
│   ├── config.py            # env-driven settings (pydantic-settings)
│   ├── requirements.txt
│   ├── .env.example
│   ├── agents/              # jd_ingestion, gap_analyzer, interview (LangGraph)
│   ├── ml/                  # topic, seniority, clustering, fit, answer, anomaly
│   ├── rag/                 # embedder + retriever (match_jd_chunks wrapper)
│   ├── parsers/             # resume_parser (pdf/docx/spaCy), jd_scraper
│   ├── routes/              # resume, gap_analysis, interview HTTP endpoints
│   ├── db/                  # supabase_client
│   └── schema/new_tables.sql
└── frontend/                # React + Vite + TS + Tailwind + TanStack Query
    └── src/{pages,components,hooks,lib}
```

---

## Setup

### Prerequisites
- Python **3.11+**
- Node **18+**
- A Supabase project with `jd_corpus`, `jd_chunks`, and the `match_jd_chunks`
  RPC already provisioned (seeded with the dummy JD data).
- A free Groq API key: <https://console.groq.com/keys>

### 1. Database
Open the Supabase SQL editor and run
[`backend/schema/new_tables.sql`](backend/schema/new_tables.sql) to create the
`resumes`, `gap_reports`, `interview_sessions`, and `interview_turns` tables.

### 2. Backend
```bash
cd backend
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS/Linux:
# source .venv/bin/activate

pip install -r requirements.txt
python -m spacy download en_core_web_sm

copy .env.example .env      # then edit .env with your real keys
uvicorn main:app --reload
```
The API will be available at <http://localhost:8000> (docs at `/docs`).

### 3. Frontend
```bash
cd frontend
npm install
copy .env.example .env      # set VITE_API_URL etc.
npm run dev
```
The app will be available at <http://localhost:5173>.

---

## Deployment

The project is structured to deploy the **backend to Render** and the
**frontend to Vercel**. All configuration is via environment variables:

| Backend (Render)            | Frontend (Vercel)          |
| --------------------------- | -------------------------- |
| `SUPABASE_URL`              | `VITE_API_URL`             |
| `SUPABASE_KEY`              | `VITE_SUPABASE_URL`        |
| `GROQ_API_KEY`              | `VITE_SUPABASE_ANON_KEY`   |
| `FRONTEND_ORIGINS`          |                            |

Add the deployed Vercel URL to `FRONTEND_ORIGINS` so CORS allows it.

---

## Build status

This project is built in phases. See progress in the sections above; each
module includes a runnable `if __name__ == "__main__":` demo where applicable.
