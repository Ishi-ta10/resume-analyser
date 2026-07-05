import { useNavigate, useParams } from 'react-router-dom'

import { CLUSTER_COLORS, ClusterScatterPlot } from '../components/ClusterScatterPlot'
import { FitScoreGauge } from '../components/FitScoreGauge'
import { SkillRadarChart } from '../components/SkillRadarChart'
import { TrendingSkillsList } from '../components/TrendingSkillsList'
import {
  Badge,
  Card,
  EmptyState,
  IconAlert,
  IconArrowRight,
  IconBriefcase,
  IconCheck,
  IconDownload,
  IconGauge,
  IconLayers,
  IconShield,
  IconTarget,
  IconTrend,
  ProgressBar,
  Skeleton,
  StatCard,
  StatusPanel,
  scoreBand,
  type Tone,
} from '../components/ui'
import { ApiError } from '../lib/api'
import { useCorpusStats, useGapReport } from '../hooks/useGapAnalysis'
import { useStartInterview } from '../hooks/useInterviewSession'

function DashboardSkeleton() {
  return (
    <div className="space-y-6">
      <Skeleton className="h-10 w-64" />
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-5">
        {Array.from({ length: 5 }).map((_, i) => (
          <Skeleton key={i} className="h-24" />
        ))}
      </div>
      <div className="grid gap-6 lg:grid-cols-3">
        <Skeleton className="h-72" />
        <Skeleton className="h-72 lg:col-span-2" />
      </div>
    </div>
  )
}

export default function GapDashboard() {
  const { reportId } = useParams()
  const navigate = useNavigate()
  const { data: report, isLoading, error } = useGapReport(reportId)
  const { data: stats } = useCorpusStats()
  const startInterview = useStartInterview()

  async function onStartInterview() {
    if (!report?.id || !report.resume_id) return
    try {
      const session = await startInterview.mutateAsync({
        resumeId: report.resume_id,
        gapReportId: report.id,
      })
      navigate(`/interview/${session.session_id}`, {
        state: { question: session.question, resumeId: report.resume_id },
      })
    } catch {
      /* error shown below */
    }
  }

  if (isLoading) return <DashboardSkeleton />
  if (error)
    return (
      <StatusPanel
        tone="gap"
        icon={<IconAlert className="h-6 w-6" />}
        title="Couldn't load this report"
        action={
          <button onClick={() => navigate('/')} className="rounded-lg bg-signal px-4 py-2 text-sm font-semibold text-canvas hover:bg-signal-hi">
            Start a new analysis
          </button>
        }
      >
        {(error as ApiError).message}
      </StatusPanel>
    )
  if (!report)
    return (
      <StatusPanel
        tone="neutral"
        title="No report found"
        action={
          <button onClick={() => navigate('/')} className="rounded-lg bg-signal px-4 py-2 text-sm font-semibold text-canvas hover:bg-signal-hi">
            Back to upload
          </button>
        }
      >
        This gap report may have been removed, or the link is incorrect.
      </StatusPanel>
    )

  const startError = startInterview.error as ApiError | null
  const matched = report.matched_skills
  const missing = report.missing_skills
  const total = matched.length + missing.length
  const matchRate = total ? Math.round((matched.length / total) * 100) : 0
  const band = scoreBand(report.fit_score)
  const aligned = Boolean(
    report.predicted_seniority &&
      report.target_seniority &&
      report.predicted_seniority.toLowerCase() === report.target_seniority.toLowerCase(),
  )
  const priorityGaps = [...missing].sort((a, b) => b.weight - a.weight)
  const matchTone: Tone = matchRate >= 70 ? 'matched' : matchRate >= 40 ? 'signal' : 'gap'

  return (
    <div className="animate-fade-in space-y-6">
      {/* Header */}
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <div className="flex items-center gap-3">
            <h1 className="font-display text-2xl font-bold tracking-tight text-ink">Gap report</h1>
            <Badge tone={band.tone}>{band.label}</Badge>
          </div>
          <div className="mt-2 flex flex-wrap items-center gap-2 text-sm text-ink-muted">
            <Badge tone="signal">
              <IconBriefcase className="h-3.5 w-3.5" /> {report.target_role}
            </Badge>
            {report.target_seniority && <Badge tone="neutral">{report.target_seniority}</Badge>}
            <span className="font-mono text-ink-faint">{report.retrieved_chunks} chunks</span>
            <span className="text-ink-faint">·</span>
            <span className="font-mono text-ink-faint">sim {report.avg_similarity}</span>
          </div>
        </div>
        <div className="no-print flex items-center gap-2">
          <button
            onClick={() => window.print()}
            className="inline-flex items-center gap-2 rounded-lg border border-line bg-surface px-4 py-2.5 text-sm font-medium text-ink-muted transition hover:border-signal/30 hover:text-ink"
          >
            <IconDownload className="h-4 w-4" /> Export
          </button>
          <button
            onClick={onStartInterview}
            disabled={startInterview.isPending}
            className="inline-flex items-center gap-2 rounded-lg bg-signal px-5 py-2.5 text-sm font-semibold text-canvas shadow-sm transition hover:bg-signal-hi disabled:opacity-50"
          >
            {startInterview.isPending ? 'Starting…' : 'Start interview'}
            <IconArrowRight className="h-4 w-4" />
          </button>
        </div>
      </div>

      {startError && (
        <div className="rounded-xl border border-gap/40 bg-gap-soft px-4 py-3 text-sm text-gap">
          {startError.message}
        </div>
      )}

      {/* KPI row */}
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-5">
        <StatCard label="Fit score" value={Math.round(report.fit_score)} hint={band.label} tone={band.tone} icon={<IconGauge className="h-5 w-5" />} />
        <StatCard label="Match rate" value={`${matchRate}%`} hint={`${matched.length} of ${total} skills`} tone={matchTone} icon={<IconTarget className="h-5 w-5" />} />
        <StatCard label="Skills matched" value={matched.length} hint="found in resume" tone="matched" icon={<IconCheck className="h-5 w-5" />} />
        <StatCard label="Skills to develop" value={missing.length} hint="role gaps" tone={missing.length ? 'gap' : 'matched'} icon={<IconTrend className="h-5 w-5" />} />
        <StatCard
          label="Seniority"
          value={<span className="capitalize">{report.predicted_seniority ?? 'n/a'}</span>}
          hint={aligned ? 'Matches target' : `Target: ${report.target_seniority ?? 'n/a'}`}
          tone={aligned ? 'matched' : 'signal'}
          icon={<IconBriefcase className="h-5 w-5" />}
        />
      </div>

      {/* Row: fit + radar */}
      <div className="grid gap-6 lg:grid-cols-3">
        <Card title="Overall fit">
          <div className="flex flex-col items-center">
            <FitScoreGauge score={report.fit_score} />
            <div className="mt-4 w-full space-y-3">
              <div>
                <div className="mb-1 flex items-center justify-between text-xs">
                  <span className="font-medium text-ink-muted">Skill coverage</span>
                  <span className="font-mono text-ink-faint">{matchRate}%</span>
                </div>
                <ProgressBar value={matchRate} tone={matchTone} />
              </div>
              <div className="grid grid-cols-2 gap-3 pt-1">
                <div className="rounded-lg border border-line bg-surface2/50 p-3 text-center">
                  <div className="font-mono text-lg font-semibold tabular-nums text-ink">{report.retrieved_chunks}</div>
                  <div className="font-mono text-[10px] uppercase tracking-wider text-ink-faint">JD chunks</div>
                </div>
                <div className="rounded-lg border border-line bg-surface2/50 p-3 text-center">
                  <div className="font-mono text-lg font-semibold tabular-nums text-ink">{report.avg_similarity}</div>
                  <div className="font-mono text-[10px] uppercase tracking-wider text-ink-faint">avg similarity</div>
                </div>
              </div>
            </div>
          </div>
        </Card>

        <Card title="Skill coverage vs role" subtitle="Outer envelope = role demand · teal = your coverage" className="lg:col-span-2" bodyClassName="pt-2">
          <SkillRadarChart matched={matched} missing={missing} />
        </Card>
      </div>

      {/* Row: matched / priority gaps / trending */}
      <div className="grid gap-6 lg:grid-cols-3">
        <Card title="Matched skills" subtitle={`${matched.length} skills align with this role`}>
          <div className="flex flex-wrap gap-2">
            {matched.length === 0 && <EmptyState>No matched skills detected.</EmptyState>}
            {matched.map((s) => (
              <Badge key={s.skill} tone="matched">
                <IconCheck className="h-3.5 w-3.5" /> {s.skill}
              </Badge>
            ))}
          </div>
        </Card>

        <Card title="Priority skills to develop" subtitle="Ranked by how central they are to the role">
          {priorityGaps.length === 0 ? (
            <div className="rounded-lg border border-matched/30 bg-matched-soft p-4 text-center text-sm font-medium text-matched">
              Great coverage — no significant gaps.
            </div>
          ) : (
            <ul className="space-y-2.5">
              {priorityGaps.map((s, i) => (
                <li key={s.skill} className="flex items-center justify-between gap-2">
                  <span className="flex items-center gap-2 text-sm text-ink">
                    <span
                      className={`grid h-5 w-5 place-items-center rounded-md font-mono text-[11px] font-bold ${
                        i < 3 ? 'bg-gap-soft text-gap' : 'bg-surface2 text-ink-faint'
                      }`}
                    >
                      {i + 1}
                    </span>
                    {s.skill}
                  </span>
                  {i < 3 ? <Badge tone="gap">High priority</Badge> : <span className="font-mono text-xs text-ink-faint">{Math.round(s.weight * 100)}%</span>}
                </li>
              ))}
            </ul>
          )}
        </Card>

        <Card title="Trending skills for this role" subtitle="Frequency across retrieved job descriptions">
          <TrendingSkillsList skills={report.trending_skills} title="" emptyText="No trending data." />
        </Card>
      </div>

      {/* Row: cluster scatter + corpus topics */}
      <div className="grid gap-6 lg:grid-cols-3">
        <Card
          title="Your skills, clustered"
          subtitle="KMeans grouping + PCA projection — no hardcoded taxonomy"
          className="lg:col-span-2"
        >
          <ClusterScatterPlot points={report.skill_points} />
          <div className="mt-4 space-y-1.5">
            {report.skill_clusters.map((c) => (
              <div key={c.cluster_id} className="flex items-start gap-2 text-xs">
                <span
                  className="mt-0.5 h-3 w-3 flex-shrink-0 rounded-full"
                  style={{ backgroundColor: CLUSTER_COLORS[c.cluster_id % CLUSTER_COLORS.length] }}
                />
                <span className="text-ink-muted">
                  <span className="font-medium text-ink">Group {c.cluster_id + 1}:</span> {c.skills.join(', ')}
                </span>
              </div>
            ))}
          </div>
        </Card>

        <div className="space-y-6">
          <Card title="Resume integrity" subtitle="IsolationForest anomaly check">
            {report.anomaly?.is_anomaly ? (
              <div className="rounded-lg border border-gap/40 bg-gap-soft p-3">
                <div className="mb-1 flex items-center gap-2 text-sm font-semibold text-gap">
                  <IconShield className="h-4 w-4" /> Potential flags
                </div>
                <ul className="list-disc space-y-1 pl-5 text-xs text-gap/90">
                  {report.anomaly.reasons.map((r, i) => (
                    <li key={i}>{r}</li>
                  ))}
                </ul>
              </div>
            ) : (
              <div className="flex items-center gap-2 rounded-lg border border-matched/30 bg-matched-soft p-3 text-sm font-medium text-matched">
                <IconShield className="h-4 w-4" /> No anomalies — timeline looks consistent.
              </div>
            )}
          </Card>

          <Card title="Corpus topics" subtitle="NMF themes across the JD corpus">
            {stats ? (
              <ul className="space-y-2 text-xs text-ink-muted">
                {Object.entries(stats.topics).map(([id, keywords]) => (
                  <li key={id} className="flex items-start gap-2">
                    <IconLayers className="mt-0.5 h-3.5 w-3.5 flex-shrink-0 text-signal" />
                    <span>
                      <span className="font-medium text-ink">Topic {Number(id) + 1}:</span>{' '}
                      {keywords.slice(0, 6).join(', ')}
                    </span>
                  </li>
                ))}
                {Object.keys(stats.topics).length === 0 && <li className="text-ink-faint">No topics available.</li>}
              </ul>
            ) : (
              <div className="space-y-2">
                <Skeleton className="h-4 w-full" />
                <Skeleton className="h-4 w-5/6" />
                <Skeleton className="h-4 w-4/6" />
              </div>
            )}
          </Card>
        </div>
      </div>
    </div>
  )
}
