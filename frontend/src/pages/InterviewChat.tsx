import { useEffect, useRef, useState } from 'react'
import { useLocation, useNavigate, useParams } from 'react-router-dom'

import { ChatBubble } from '../components/ChatBubble'
import { STARScoreCard } from '../components/STARScoreCard'
import { Badge, IconAlert, IconArrowRight, IconCheck, ProgressBar, StatusPanel } from '../components/ui'
import { ApiError } from '../lib/api'
import type { StarScores } from '../lib/types'
import { useSubmitAnswer } from '../hooks/useInterviewSession'

const TOTAL_TURNS = 5

type Message =
  | { kind: 'question'; text: string }
  | { kind: 'answer'; text: string }
  | { kind: 'star'; star: StarScores; mlLabel: string | null }

export default function InterviewChat() {
  const { sessionId } = useParams()
  const location = useLocation()
  const navigate = useNavigate()
  const firstQuestion = (location.state as { question?: string } | null)?.question

  const [messages, setMessages] = useState<Message[]>(
    firstQuestion ? [{ kind: 'question', text: firstQuestion }] : [],
  )
  const [answer, setAnswer] = useState('')
  const [done, setDone] = useState(false)
  const submit = useSubmitAnswer()
  const bottomRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, submit.isPending])

  const answered = messages.filter((m) => m.kind === 'answer').length
  const progress = Math.min(100, (answered / TOTAL_TURNS) * 100)

  async function send() {
    const text = answer.trim()
    if (!text || submit.isPending || done || !sessionId) return
    setMessages((m) => [...m, { kind: 'answer', text }])
    setAnswer('')
    try {
      const res = await submit.mutateAsync({ sessionId, answer: text })
      if (res.star_scores) {
        setMessages((m) => [...m, { kind: 'star', star: res.star_scores!, mlLabel: res.ml_quality_label }])
      }
      if (res.done) {
        setDone(true)
      } else if (res.next_question) {
        setMessages((m) => [...m, { kind: 'question', text: res.next_question! }])
      }
    } catch {
      /* error surfaced below */
    }
  }

  const error = submit.error as ApiError | null

  return (
    <div className="mx-auto max-w-3xl animate-fade-in">
      <div className="mb-4 flex flex-wrap items-start justify-between gap-3">
        <div>
          <span className="font-mono text-[11px] uppercase tracking-[0.2em] text-ink-faint">Simulation</span>
          <h1 className="mt-1 font-display text-2xl font-bold tracking-tight text-ink">Mock interview</h1>
          <p className="mt-1 text-sm text-ink-muted">
            Questions come from the LangGraph agent, grounded in your gap report. Each answer is
            scored on STAR plus an independent ML quality check.
          </p>
        </div>
        {!done && messages.length > 0 && (
          <Badge tone="signal">
            <span className="font-mono">Turn {Math.min(answered + 1, TOTAL_TURNS)} / {TOTAL_TURNS}</span>
          </Badge>
        )}
      </div>

      <div className="mb-6">
        <ProgressBar value={progress} tone={done ? 'matched' : 'signal'} />
      </div>

      {messages.length === 0 ? (
        <StatusPanel
          tone="neutral"
          icon={<IconAlert className="h-6 w-6" />}
          title="No active question"
          action={
            <button onClick={() => navigate('/')} className="rounded-lg bg-signal px-4 py-2 text-sm font-semibold text-canvas hover:bg-signal-hi">
              Start a new analysis
            </button>
          }
        >
          This interview session isn't active here — the page may have been refreshed. Run a gap
          analysis and start a fresh interview from the dashboard.
        </StatusPanel>
      ) : (
        <>
          <div className="space-y-4">
            {messages.map((m, i) =>
              m.kind === 'star' ? (
                <STARScoreCard key={i} star={m.star} mlLabel={m.mlLabel} />
              ) : (
                <ChatBubble key={i} role={m.kind}>
                  {m.text}
                </ChatBubble>
              ),
            )}
            {submit.isPending && (
              <div className="flex items-center gap-2 text-sm text-ink-faint">
                <span className="flex gap-1">
                  <span className="h-2 w-2 animate-bounce rounded-full bg-signal [animation-delay:-0.2s]" />
                  <span className="h-2 w-2 animate-bounce rounded-full bg-signal [animation-delay:-0.1s]" />
                  <span className="h-2 w-2 animate-bounce rounded-full bg-signal" />
                </span>
                Scoring your answer &amp; preparing the next question…
              </div>
            )}
            <div ref={bottomRef} />
          </div>

          {error && (
            <div className="mt-4 rounded-xl border border-gap/40 bg-gap-soft px-4 py-3 text-sm text-gap">
              {error.message}
            </div>
          )}

          {done ? (
            <div className="no-print mt-6 rounded-xl border border-matched/30 bg-matched-soft p-6 text-center">
              <div className="mx-auto grid h-12 w-12 place-items-center rounded-full bg-matched/15 text-matched">
                <IconCheck className="h-6 w-6" />
              </div>
              <p className="mt-3 font-display text-lg font-semibold text-ink">Interview complete</p>
              <p className="text-sm text-ink-muted">Review your full STAR breakdown and averages.</p>
              <button
                onClick={() => navigate(`/report/${sessionId}`)}
                className="mt-4 inline-flex items-center gap-2 rounded-lg bg-signal px-5 py-2.5 font-semibold text-canvas shadow-sm hover:bg-signal-hi"
              >
                View report summary <IconArrowRight className="h-4 w-4" />
              </button>
            </div>
          ) : (
            <div className="no-print sticky bottom-4 mt-6 flex items-end gap-3 rounded-xl border border-line bg-surface/90 p-3 shadow-panel backdrop-blur">
              <textarea
                value={answer}
                onChange={(e) => setAnswer(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' && (e.metaKey || e.ctrlKey)) send()
                }}
                rows={3}
                placeholder="Type your answer… (Ctrl/⌘ + Enter to send)"
                className="flex-1 resize-none rounded-lg border border-line bg-surface2 px-3 py-2 text-sm text-ink placeholder:text-ink-faint focus:border-signal/50 focus:outline-none"
              />
              <button
                onClick={send}
                disabled={!answer.trim() || submit.isPending}
                className="rounded-lg bg-signal px-5 py-2.5 font-semibold text-canvas transition hover:bg-signal-hi disabled:opacity-50"
              >
                Send
              </button>
            </div>
          )}
        </>
      )}
    </div>
  )
}
