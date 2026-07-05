import { useNavigate, useParams } from 'react-router-dom'

import { STARScoreCard } from '../components/STARScoreCard'
import { Badge, Card, IconAlert, IconBriefcase, IconDownload, Skeleton, StatusPanel, scoreBand } from '../components/ui'
import { ApiError } from '../lib/api'
import { useInterviewReport } from '../hooks/useInterviewSession'

const STAR_KEYS = ['situation', 'task', 'action', 'result', 'overall'] as const

export default function ReportSummary() {
  const { sessionId } = useParams()
  const navigate = useNavigate()
  const { data: report, isLoading, error } = useInterviewReport(sessionId)

  if (isLoading)
    return (
      <div className="mx-auto max-w-3xl space-y-6">
        <Skeleton className="h-10 w-64" />
        <Skeleton className="h-28" />
        <Skeleton className="h-48" />
      </div>
    )
  if (error)
    return (
      <StatusPanel
        tone="gap"
        icon={<IconAlert className="h-6 w-6" />}
        title="Couldn't load this summary"
        action={
          <button onClick={() => navigate('/')} className="rounded-lg bg-signal px-4 py-2 text-sm font-semibold text-canvas hover:bg-signal-hi">
            Back to start
          </button>
        }
      >
        {(error as ApiError).message}
      </StatusPanel>
    )
  if (!report) return <StatusPanel tone="neutral" title="No summary found">This interview record could not be located.</StatusPanel>

  const overall = report.average_star.overall ?? 0
  const band = scoreBand(overall * 10) // STAR overall is 0-10 → reuse the 0-100 banding

  return (
    <div className="mx-auto max-w-3xl animate-fade-in space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <span className="font-mono text-[11px] uppercase tracking-[0.2em] text-ink-faint">Performance record</span>
          <div className="mt-1 flex items-center gap-3">
            <h1 className="font-display text-2xl font-bold tracking-tight text-ink">Interview summary</h1>
            {report.average_star.overall != null && <Badge tone={band.tone}>{band.label}</Badge>}
          </div>
          <div className="mt-2 flex flex-wrap items-center gap-2 text-sm text-ink-muted">
            {report.target_role && (
              <Badge tone="signal">
                <IconBriefcase className="h-3.5 w-3.5" /> {report.target_role}
              </Badge>
            )}
            <Badge tone={report.status === 'completed' ? 'matched' : 'neutral'}>{report.status}</Badge>
            <span className="font-mono text-ink-faint">{report.num_turns} questions</span>
          </div>
        </div>
        <button
          onClick={() => window.print()}
          className="no-print inline-flex items-center gap-2 rounded-lg border border-line bg-surface px-4 py-2.5 text-sm font-medium text-ink-muted transition hover:border-signal/30 hover:text-ink"
        >
          <IconDownload className="h-4 w-4" /> Print / save PDF
        </button>
      </div>

      {Object.keys(report.average_star).length > 0 && (
        <div className="print-block overflow-hidden rounded-xl border border-line bg-surface shadow-panel">
          <div className="border-t-2 border-signal/70 px-5 py-3.5">
            <h3 className="font-display text-sm font-semibold text-ink">Average STAR scores</h3>
            <p className="mt-0.5 text-xs text-ink-muted">Mean across all answered questions</p>
          </div>
          <div className="grid grid-cols-2 gap-3 px-5 pb-5 sm:grid-cols-5">
            {STAR_KEYS.map((k) => {
              const val = report.average_star[k]
              const isOverall = k === 'overall'
              return (
                <div
                  key={k}
                  className={`rounded-lg border py-4 text-center ${isOverall ? 'border-signal/40 bg-signal-soft' : 'border-line bg-surface2/50'}`}
                >
                  <div className={`font-mono text-2xl font-semibold tabular-nums ${isOverall ? 'text-signal' : 'text-ink'}`}>
                    {val != null ? val.toFixed(1) : '—'}
                  </div>
                  <div className="mt-0.5 font-mono text-[10px] uppercase capitalize tracking-wider text-ink-faint">{k}</div>
                </div>
              )
            })}
          </div>
        </div>
      )}

      <div className="space-y-5">
        {report.turns.map((turn, i) => (
          <Card key={i} className="print-block">
            <div className="mb-1 font-mono text-[10px] uppercase tracking-[0.16em] text-signal">
              Question {(turn.turn_number ?? i) + 1}
            </div>
            <p className="font-medium text-ink">{turn.question}</p>
            <p className="mt-2 whitespace-pre-wrap rounded-lg border border-line bg-surface2/50 p-3 text-sm text-ink-muted">
              {turn.answer}
            </p>
            {turn.star_scores && (
              <div className="mt-3">
                <STARScoreCard star={turn.star_scores} mlLabel={turn.ml_quality_label} />
              </div>
            )}
          </Card>
        ))}
        {report.turns.length === 0 && <p className="text-ink-faint">No turns recorded for this session.</p>}
      </div>
    </div>
  )
}
