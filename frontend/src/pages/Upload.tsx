import { useCallback, useRef, useState } from 'react'
import type { DragEvent } from 'react'
import { useNavigate } from 'react-router-dom'

import { Card, IconArrowRight, IconBriefcase, IconGauge, IconSparkles } from '../components/ui'
import { ApiError } from '../lib/api'
import { SEEDED_ROLES } from '../lib/types'
import { useAuth } from '../hooks/useAuth'
import { useAnalyzeGaps } from '../hooks/useGapAnalysis'
import { useResumeUpload } from '../hooks/useResumeUpload'

const STEPS = [
  { icon: <IconBriefcase className="h-5 w-5" />, title: 'Upload & parse', desc: 'PDF/DOCX → skills, experience, education via spaCy.' },
  { icon: <IconGauge className="h-5 w-5" />, title: 'RAG + ML gap report', desc: 'Retrieve real JDs, score fit, cluster skills, flag anomalies.' },
  { icon: <IconSparkles className="h-5 w-5" />, title: 'Mock interview', desc: 'A LangGraph agent quizzes you and scores answers on STAR.' },
]

export default function Upload() {
  const [file, setFile] = useState<File | null>(null)
  const [role, setRole] = useState<string>(SEEDED_ROLES[0])
  const [dragging, setDragging] = useState(false)
  const inputRef = useRef<HTMLInputElement>(null)
  const navigate = useNavigate()
  const { user } = useAuth()

  const upload = useResumeUpload()
  const analyze = useAnalyzeGaps()
  const busy = upload.isPending || analyze.isPending
  const error = (upload.error ?? analyze.error) as ApiError | null

  const pickFile = useCallback((f: File | null) => {
    if (!f) return
    if (!/\.(pdf|docx)$/i.test(f.name)) {
      alert('Please choose a PDF or DOCX file.')
      return
    }
    setFile(f)
  }, [])

  const onDrop = useCallback(
    (e: DragEvent) => {
      e.preventDefault()
      setDragging(false)
      pickFile(e.dataTransfer.files?.[0] ?? null)
    },
    [pickFile],
  )

  async function onSubmit() {
    if (!file || busy) return
    try {
      const uploaded = await upload.mutateAsync({ file, userId: user?.id })
      const report = await analyze.mutateAsync({ resumeId: uploaded.resume_id, targetRole: role })
      if (report.id) navigate(`/dashboard/${report.id}`)
    } catch {
      /* surfaced via mutation error state below */
    }
  }

  return (
    <div className="mx-auto max-w-2xl animate-fade-in">
      <div className="mb-6 text-center">
        <span className="font-mono text-[11px] uppercase tracking-[0.2em] text-ink-faint">Intake</span>
        <h1 className="mt-2 font-display text-3xl font-bold tracking-tight text-ink">Analyse your resume</h1>
        <p className="mx-auto mt-2 max-w-xl text-ink-muted">
          Upload a resume and pick a target role. We retrieve real job-description context, run
          classical ML for a skills-gap report, then let you practise a grounded mock interview.
        </p>
      </div>

      <Card>
        <div
          onDragOver={(e) => {
            e.preventDefault()
            setDragging(true)
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={onDrop}
          onClick={() => inputRef.current?.click()}
          role="button"
          tabIndex={0}
          onKeyDown={(e) => {
            if (e.key === 'Enter' || e.key === ' ') inputRef.current?.click()
          }}
          className={`cursor-pointer rounded-xl border-2 border-dashed p-10 text-center transition ${
            dragging ? 'border-signal bg-signal-soft' : 'border-line bg-surface2/40 hover:border-signal/50'
          }`}
        >
          <input
            ref={inputRef}
            type="file"
            accept=".pdf,.docx"
            className="hidden"
            onChange={(e) => pickFile(e.target.files?.[0] ?? null)}
          />
          <div className="mx-auto grid h-14 w-14 place-items-center rounded-xl bg-signal-soft text-signal">
            <svg className="h-7 w-7" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
              <path d="M12 16V4" />
              <path d="m7 9 5-5 5 5" />
              <path d="M5 20h14" />
            </svg>
          </div>
          {file ? (
            <p className="mt-3 font-medium text-ink">{file.name}</p>
          ) : (
            <>
              <p className="mt-3 font-medium text-ink">Drag &amp; drop your resume here</p>
              <p className="mt-0.5 font-mono text-xs text-ink-faint">or click to browse — PDF or DOCX</p>
            </>
          )}
        </div>

        <label className="mt-6 block text-sm font-medium text-ink-muted">Target role</label>
        <select
          value={role}
          onChange={(e) => setRole(e.target.value)}
          className="mt-1.5 w-full rounded-lg border border-line bg-surface2 px-3 py-2.5 text-ink transition focus:border-signal/50 focus:outline-none"
        >
          {SEEDED_ROLES.map((r) => (
            <option key={r} value={r} className="bg-surface">
              {r}
            </option>
          ))}
        </select>

        {error && (
          <div className="mt-4 rounded-lg border border-gap/40 bg-gap-soft px-4 py-3 text-sm text-gap">
            {error.message}
          </div>
        )}

        <button
          onClick={onSubmit}
          disabled={!file || busy}
          className="mt-6 flex w-full items-center justify-center gap-2 rounded-lg bg-signal px-4 py-3 font-semibold text-canvas shadow-sm transition hover:bg-signal-hi disabled:cursor-not-allowed disabled:opacity-50"
        >
          {busy && (
            <span className="h-4 w-4 animate-spin rounded-full border-2 border-canvas/40 border-t-canvas" />
          )}
          {upload.isPending ? 'Parsing resume…' : analyze.isPending ? 'Analysing gaps…' : 'Analyse resume'}
          {!busy && <IconArrowRight className="h-4 w-4" />}
        </button>
        {busy && (
          <p className="mt-2 text-center font-mono text-xs text-ink-faint">
            First run loads the ML models — this can take a few seconds.
          </p>
        )}
      </Card>

      <div className="mt-6 grid gap-3 sm:grid-cols-3">
        {STEPS.map((s, i) => (
          <div key={s.title} className="rounded-lg border border-line bg-surface/60 p-4">
            <div className="flex items-center gap-2">
              <span className="grid h-8 w-8 place-items-center rounded-md bg-signal-soft text-signal">{s.icon}</span>
              <span className="font-mono text-[10px] uppercase tracking-wider text-ink-faint">Step {i + 1}</span>
            </div>
            <p className="mt-2 font-display text-sm font-semibold text-ink">{s.title}</p>
            <p className="mt-0.5 text-xs text-ink-muted">{s.desc}</p>
          </div>
        ))}
      </div>
    </div>
  )
}
