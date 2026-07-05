-- ===========================================================================
-- Resume Analyser + Interview Prep Agent — additional tables
-- ---------------------------------------------------------------------------
-- Run this in the Supabase SQL editor. It only creates the NEW tables that the
-- app needs; the jd_corpus / jd_chunks tables and the match_jd_chunks RPC are
-- assumed to already exist and are NOT touched here.
--
-- `if not exists` guards make this script safe to re-run.
-- ===========================================================================

-- Uploaded resumes: raw extracted text + structured parse output ------------
create table if not exists resumes (
    id          uuid primary key default gen_random_uuid(),
    user_id     uuid references auth.users(id),
    raw_text    text,
    parsed_json jsonb,
    uploaded_at timestamptz default now()
);

-- Gap analysis output for a (resume, target_role) pair ----------------------
create table if not exists gap_reports (
    id                uuid primary key default gen_random_uuid(),
    resume_id         uuid references resumes(id) on delete cascade,
    target_role       text,
    matched_skills    jsonb,
    missing_skills    jsonb,
    fit_score         float,
    cluster_breakdown jsonb,
    created_at        timestamptz default now()
);

-- One interview simulation session ------------------------------------------
create table if not exists interview_sessions (
    id            uuid primary key default gen_random_uuid(),
    resume_id     uuid references resumes(id) on delete cascade,
    gap_report_id uuid references gap_reports(id) on delete cascade,
    status        text default 'active',
    created_at    timestamptz default now()
);

-- Individual Q&A turns within a session -------------------------------------
create table if not exists interview_turns (
    id              uuid primary key default gen_random_uuid(),
    session_id      uuid references interview_sessions(id) on delete cascade,
    question        text,
    answer          text,
    star_scores     jsonb,
    ml_quality_label text,
    feedback        text,
    turn_number     int
);

-- Indexes on the foreign keys we filter/join on most often ------------------
create index if not exists idx_gap_reports_resume_id        on gap_reports(resume_id);
create index if not exists idx_interview_sessions_resume_id on interview_sessions(resume_id);
create index if not exists idx_interview_turns_session_id   on interview_turns(session_id);
create index if not exists idx_interview_turns_turn_number  on interview_turns(session_id, turn_number);
