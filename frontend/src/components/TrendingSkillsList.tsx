import type { WeightedSkill } from '../lib/types'

/** A ranked list of skills with proportional weight bars. */
export function TrendingSkillsList({
  skills,
  title = 'Trending skills',
  emptyText = 'No skills to show.',
}: {
  skills: WeightedSkill[]
  title?: string
  emptyText?: string
}) {
  const max = skills.reduce((m, s) => Math.max(m, s.weight), 0) || 1
  return (
    <div>
      {title && <h3 className="mb-3 font-display text-sm font-semibold text-ink">{title}</h3>}
      {skills.length === 0 ? (
        <p className="text-sm text-ink-faint">{emptyText}</p>
      ) : (
        <ul className="space-y-2.5">
          {skills.map((s) => (
            <li key={s.skill}>
              <div className="mb-1 flex items-center justify-between text-xs">
                <span className="font-medium text-ink">{s.skill}</span>
                <span className="font-mono tabular-nums text-ink-faint">{Math.round(s.weight * 100)}%</span>
              </div>
              <div className="h-1.5 w-full overflow-hidden rounded-full bg-surface2">
                <div className="h-full rounded-full bg-signal/80" style={{ width: `${(s.weight / max) * 100}%` }} />
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
