import { useEffect, useState } from 'react'
import type { ReactNode } from 'react'

/** Join truthy class names. */
export function cn(...parts: Array<string | false | null | undefined>): string {
  return parts.filter(Boolean).join(' ')
}

export type Tone = 'signal' | 'matched' | 'gap' | 'neutral'

const toneChip: Record<Tone, string> = {
  signal: 'bg-signal-soft text-signal',
  matched: 'bg-matched-soft text-matched',
  gap: 'bg-gap-soft text-gap',
  neutral: 'bg-surface2 text-ink-muted',
}

const toneBadge: Record<Tone, string> = {
  signal: 'bg-signal-soft text-signal ring-1 ring-inset ring-signal/30',
  matched: 'bg-matched-soft text-matched ring-1 ring-inset ring-matched/30',
  gap: 'bg-gap-soft text-gap ring-1 ring-inset ring-gap/30',
  neutral: 'bg-surface2 text-ink-muted ring-1 ring-inset ring-line',
}

const toneBar: Record<Tone, string> = {
  signal: 'bg-signal',
  matched: 'bg-matched',
  gap: 'bg-gap',
  neutral: 'bg-ink-faint',
}

// ---------------------------------------------------------------------------
// Motion helpers (respect prefers-reduced-motion)
// ---------------------------------------------------------------------------
export function usePrefersReducedMotion(): boolean {
  const [reduced, setReduced] = useState<boolean>(
    () => typeof window !== 'undefined' && window.matchMedia?.('(prefers-reduced-motion: reduce)').matches,
  )
  useEffect(() => {
    if (typeof window === 'undefined') return
    const mq = window.matchMedia('(prefers-reduced-motion: reduce)')
    const handler = () => setReduced(mq.matches)
    mq.addEventListener?.('change', handler)
    return () => mq.removeEventListener?.('change', handler)
  }, [])
  return reduced
}

/** Ease a number from 0 to `target` on mount (jumps instantly if reduced-motion). */
export function useCountUp(target: number, duration = 900): number {
  const reduced = usePrefersReducedMotion()
  const [value, setValue] = useState(reduced ? target : 0)
  useEffect(() => {
    if (reduced) {
      setValue(target)
      return
    }
    let raf = 0
    const start = performance.now()
    const tick = (now: number) => {
      const t = Math.min(1, (now - start) / duration)
      setValue(target * (1 - Math.pow(1 - t, 3)))
      if (t < 1) raf = requestAnimationFrame(tick)
    }
    raf = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(raf)
  }, [target, duration, reduced])
  return value
}

// ---------------------------------------------------------------------------
// Icons (inline SVG, stroke = currentColor)
// ---------------------------------------------------------------------------
type IconProps = { className?: string }
const svg = (path: ReactNode) => ({ className = 'h-5 w-5' }: IconProps) => (
  <svg
    className={className}
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    strokeWidth="1.7"
    strokeLinecap="round"
    strokeLinejoin="round"
  >
    {path}
  </svg>
)

export const IconGauge = svg(
  <>
    <path d="M12 13a2 2 0 1 0 0-4 2 2 0 0 0 0 4Z" />
    <path d="M12 5a9 9 0 0 0-8 13.3" />
    <path d="M12 5a9 9 0 0 1 8 13.3" />
    <path d="m13.4 10.6 3.1-3.1" />
  </>,
)
export const IconTarget = svg(
  <>
    <circle cx="12" cy="12" r="8" />
    <circle cx="12" cy="12" r="4" />
    <circle cx="12" cy="12" r="1" />
  </>,
)
export const IconCheck = svg(<path d="M20 6 9 17l-5-5" />)
export const IconAlert = svg(
  <>
    <path d="M12 9v4" />
    <path d="M12 17h.01" />
    <path d="M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0Z" />
  </>,
)
export const IconLayers = svg(
  <>
    <path d="m12 2 9 5-9 5-9-5 9-5Z" />
    <path d="m3 12 9 5 9-5" />
    <path d="m3 17 9 5 9-5" />
  </>,
)
export const IconTrend = svg(
  <>
    <path d="M3 17l6-6 4 4 8-8" />
    <path d="M17 7h4v4" />
  </>,
)
export const IconBriefcase = svg(
  <>
    <rect x="2" y="7" width="20" height="14" rx="2" />
    <path d="M16 7V5a2 2 0 0 0-2-2h-4a2 2 0 0 0-2 2v2" />
  </>,
)
export const IconShield = svg(
  <>
    <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10Z" />
    <path d="m9 12 2 2 4-4" />
  </>,
)
export const IconSparkles = svg(
  <>
    <path d="M12 3v4M12 17v4M3 12h4M17 12h4" />
    <path d="M12 8l1.5 2.5L16 12l-2.5 1.5L12 16l-1.5-2.5L8 12l2.5-1.5L12 8Z" />
  </>,
)
export const IconDownload = svg(
  <>
    <path d="M12 3v12" />
    <path d="m7 10 5 5 5-5" />
    <path d="M5 21h14" />
  </>,
)
export const IconArrowRight = svg(
  <>
    <path d="M5 12h14" />
    <path d="m12 5 7 7-7 7" />
  </>,
)

// ---------------------------------------------------------------------------
// Building blocks
// ---------------------------------------------------------------------------
export function SectionLabel({ children }: { children: ReactNode }) {
  return <span className="font-mono text-[10px] uppercase tracking-[0.18em] text-ink-faint">{children}</span>
}

export function Card({
  title,
  subtitle,
  action,
  children,
  className,
  bodyClassName,
}: {
  title?: ReactNode
  subtitle?: ReactNode
  action?: ReactNode
  children: ReactNode
  className?: string
  bodyClassName?: string
}) {
  return (
    <section className={cn('rounded-xl border border-line bg-surface shadow-panel', className)}>
      {(title || action) && (
        <header className="flex items-start justify-between gap-3 border-b border-line/70 px-5 py-3.5">
          <div>
            {title && <h3 className="font-display text-sm font-semibold tracking-tight text-ink">{title}</h3>}
            {subtitle && <p className="mt-0.5 text-xs text-ink-muted">{subtitle}</p>}
          </div>
          {action}
        </header>
      )}
      <div className={cn('p-5', bodyClassName)}>{children}</div>
    </section>
  )
}

export function StatCard({
  label,
  value,
  hint,
  icon,
  tone = 'neutral',
}: {
  label: string
  value: ReactNode
  hint?: ReactNode
  icon?: ReactNode
  tone?: Tone
}) {
  return (
    <div className="rounded-lg border border-line bg-surface p-4 transition-colors hover:border-signal/25">
      <div className="flex items-center justify-between">
        <span className="font-mono text-[10px] uppercase tracking-[0.14em] text-ink-faint">{label}</span>
        {icon && <span className={cn('grid h-7 w-7 place-items-center rounded-md', toneChip[tone])}>{icon}</span>}
      </div>
      <div className="mt-2.5 font-mono text-2xl font-semibold tabular-nums text-ink">{value}</div>
      {hint && <div className="mt-0.5 text-xs text-ink-muted">{hint}</div>}
    </div>
  )
}

export function Badge({ tone = 'neutral', children }: { tone?: Tone; children: ReactNode }) {
  return (
    <span className={cn('inline-flex items-center gap-1 rounded-md px-2 py-0.5 text-xs font-medium', toneBadge[tone])}>
      {children}
    </span>
  )
}

export function ProgressBar({ value, tone = 'signal' }: { value: number; tone?: Tone }) {
  const pct = Math.max(0, Math.min(100, value))
  return (
    <div className="h-1.5 w-full overflow-hidden rounded-full bg-surface2">
      <div className={cn('h-full rounded-full transition-all duration-700 ease-out', toneBar[tone])} style={{ width: `${pct}%` }} />
    </div>
  )
}

export function Skeleton({ className }: { className?: string }) {
  return <div className={cn('animate-pulse rounded-md bg-surface2', className)} />
}

export function EmptyState({ children }: { children: ReactNode }) {
  return <div className="grid place-items-center py-10 text-center text-sm text-ink-faint">{children}</div>
}

/** A designed empty / error / info state written in the tool's analytical voice. */
export function StatusPanel({
  tone = 'neutral',
  icon,
  title,
  children,
  action,
}: {
  tone?: Tone
  icon?: ReactNode
  title: string
  children?: ReactNode
  action?: ReactNode
}) {
  return (
    <div className="animate-fade-in rounded-xl border border-line bg-surface p-8 text-center shadow-panel">
      {icon && <div className={cn('mx-auto grid h-12 w-12 place-items-center rounded-xl', toneChip[tone])}>{icon}</div>}
      <h3 className="mt-4 font-display text-lg font-semibold text-ink">{title}</h3>
      {children && <p className="mx-auto mt-1.5 max-w-md text-sm leading-relaxed text-ink-muted">{children}</p>}
      {action && <div className="mt-5 flex justify-center">{action}</div>}
    </div>
  )
}

/** Map a 0-100 fit score to a verdict label + chip tone. */
export function scoreBand(score: number): { tone: Tone; label: string } {
  if (score >= 75) return { tone: 'matched', label: 'Strong match' }
  if (score >= 55) return { tone: 'signal', label: 'Good match' }
  if (score >= 35) return { tone: 'neutral', label: 'Developing' }
  return { tone: 'gap', label: 'Needs work' }
}
