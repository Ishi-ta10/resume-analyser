import type { StarComponent, StarScores } from '../lib/types'
import { Badge, type Tone } from './ui'

const COMPONENTS: Array<{ letter: string; name: string; key: keyof StarScores }> = [
  { letter: 'S', name: 'Situation', key: 'situation' },
  { letter: 'T', name: 'Task', key: 'task' },
  { letter: 'A', name: 'Action', key: 'action' },
  { letter: 'R', name: 'Result', key: 'result' },
]

function toneFor(score: number): Tone {
  return score >= 7 ? 'matched' : score >= 4 ? 'signal' : 'gap'
}
const FILL: Record<Tone, string> = { matched: '#3FA694', signal: '#E6A537', gap: '#C76B7E', neutral: '#5C6773' }

/** One vertical instrument meter (VU-style) for a STAR dimension. */
function Meter({ letter, comp, index }: { letter: string; comp: StarComponent; index: number }) {
  const height = Math.max(0, Math.min(10, comp.score)) * 10
  const tone = toneFor(comp.score)
  return (
    <div className="flex animate-rise-in flex-col items-center gap-1.5" style={{ animationDelay: `${index * 110}ms` }}>
      <span className="font-mono text-sm font-semibold tabular-nums text-ink">{comp.score}</span>
      <div className="relative h-24 w-2.5 overflow-hidden rounded-full bg-line">
        <div
          className="absolute bottom-0 left-0 w-full rounded-full transition-[height] duration-700 ease-out"
          style={{ height: `${height}%`, background: FILL[tone] }}
        />
      </div>
      <span className="font-mono text-xs font-semibold text-ink-muted">{letter}</span>
    </div>
  )
}

/** STAR breakdown as four instrument meters + feedback + ML cross-check. */
export function STARScoreCard({ star, mlLabel }: { star: StarScores; mlLabel?: string | null }) {
  return (
    <div className="rounded-xl border border-line bg-surface2/50 p-4">
      <div className="flex items-center justify-between">
        <h4 className="font-display text-sm font-semibold text-ink">STAR breakdown</h4>
        <Badge tone={toneFor(star.overall)}>
          <span className="font-mono tabular-nums">overall {star.overall}/10</span>
        </Badge>
      </div>

      <div className="mt-4 flex items-end justify-center gap-7">
        {COMPONENTS.map((c, i) => (
          <Meter key={c.key} letter={c.letter} comp={star[c.key] as StarComponent} index={i} />
        ))}
      </div>

      {star.overall_feedback && (
        <p className="mt-4 text-sm leading-relaxed text-ink-muted">{star.overall_feedback}</p>
      )}

      <div className="mt-3 grid gap-2 sm:grid-cols-2">
        {COMPONENTS.map((c) => {
          const comp = star[c.key] as StarComponent
          if (!comp?.feedback) return null
          return (
            <div key={c.key} className="flex gap-2 text-xs">
              <span className="font-mono font-semibold text-ink-faint">{c.letter}</span>
              <span className="text-ink-muted">{comp.feedback}</span>
            </div>
          )
        })}
      </div>

      {mlLabel && (
        <div className="mt-3 flex items-center gap-2 border-t border-line pt-3 text-xs">
          <span className="font-mono uppercase tracking-wider text-ink-faint">ML cross-check</span>
          <Badge tone={mlLabel === 'strong' ? 'matched' : 'gap'}>{mlLabel}</Badge>
        </div>
      )}
    </div>
  )
}
