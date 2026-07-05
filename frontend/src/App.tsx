import { Link, Route, Routes } from 'react-router-dom'

import { IconSparkles } from './components/ui'
import { useAuth } from './hooks/useAuth'
import GapDashboard from './pages/GapDashboard'
import InterviewChat from './pages/InterviewChat'
import Login from './pages/Login'
import ReportSummary from './pages/ReportSummary'
import Upload from './pages/Upload'

const PILLS = ['RAG', 'Classical ML', 'LangGraph Agents']

function Header() {
  const { user, isConfigured, isGuest, signOut } = useAuth()
  return (
    <header className="no-print sticky top-0 z-20 border-b border-line bg-canvas/80 backdrop-blur-lg">
      <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-3">
        <Link to="/" className="flex items-center gap-3">
          <span className="grid h-9 w-9 place-items-center rounded-lg bg-gradient-to-br from-signal to-[#b9791f] text-canvas shadow-sm">
            <IconSparkles className="h-5 w-5" />
          </span>
          <span className="leading-tight">
            <span className="block font-display text-sm font-bold tracking-tight text-ink">Resume Analyser</span>
            <span className="block font-mono text-[10px] uppercase tracking-[0.16em] text-ink-faint">Interview Prep Agent</span>
          </span>
        </Link>
        <div className="flex items-center gap-3">
          <div className="hidden items-center gap-2 md:flex">
            {PILLS.map((p) => (
              <span
                key={p}
                className="rounded-md border border-line bg-surface px-2.5 py-1 font-mono text-[10px] uppercase tracking-wider text-ink-muted"
              >
                {p}
              </span>
            ))}
          </div>
          {isConfigured && user && (
            <div className="flex items-center gap-2">
              <span className="hidden max-w-[12rem] truncate text-xs text-ink-muted sm:block">{user.email}</span>
              <button
                onClick={() => signOut()}
                className="rounded-lg border border-line bg-surface px-3 py-1.5 text-xs font-medium text-ink-muted transition hover:border-signal/30 hover:text-ink"
              >
                Sign out
              </button>
            </div>
          )}
          {isConfigured && !user && isGuest && (
            <button
              onClick={() => signOut()}
              className="rounded-lg bg-signal px-3 py-1.5 text-xs font-semibold text-canvas transition hover:bg-signal-hi"
            >
              Sign in
            </button>
          )}
        </div>
      </div>
    </header>
  )
}

function Footer() {
  return (
    <footer className="no-print border-t border-line py-6">
      <div className="mx-auto flex max-w-6xl flex-col items-center justify-between gap-2 px-4 font-mono text-[11px] text-ink-faint sm:flex-row">
        <span>Resume Analyser + Interview Prep Agent</span>
        <span>FastAPI · LangGraph · scikit-learn · Supabase pgvector · Groq · React</span>
      </div>
    </footer>
  )
}

export default function App() {
  const { loading, isConfigured, user, isGuest } = useAuth()
  const gated = isConfigured && !user && !isGuest

  return (
    <div className="flex min-h-screen flex-col">
      <Header />
      <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-8">
        {loading ? (
          <div className="grid place-items-center py-24">
            <span className="h-8 w-8 animate-spin rounded-full border-2 border-line border-t-signal" />
          </div>
        ) : gated ? (
          <Login />
        ) : (
          <Routes>
            <Route path="/" element={<Upload />} />
            <Route path="/dashboard/:reportId" element={<GapDashboard />} />
            <Route path="/interview/:sessionId" element={<InterviewChat />} />
            <Route path="/report/:sessionId" element={<ReportSummary />} />
          </Routes>
        )}
      </main>
      <Footer />
    </div>
  )
}
