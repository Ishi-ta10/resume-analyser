import {
  PolarAngleAxis,
  PolarGrid,
  PolarRadiusAxis,
  Radar,
  RadarChart,
  ResponsiveContainer,
  Tooltip,
} from 'recharts'

import type { WeightedSkill } from '../lib/types'
import { usePrefersReducedMotion } from './ui'

const TOOLTIP_STYLE = {
  background: '#191F27',
  border: '1px solid #2A323C',
  borderRadius: 8,
  color: '#E7ECF2',
  fontSize: 12,
  fontFamily: 'IBM Plex Mono, monospace',
}

/**
 * Radar comparing the role's requirement envelope ("Role needs") against what
 * the candidate has ("You have"). Where the teal area falls short of the outer
 * envelope, that's a gap.
 */
export function SkillRadarChart({
  matched,
  missing,
}: {
  matched: WeightedSkill[]
  missing: WeightedSkill[]
}) {
  const reduced = usePrefersReducedMotion()
  const combined = [
    ...matched.map((s) => ({ ...s, has: true })),
    ...missing.map((s) => ({ ...s, has: false })),
  ]
    .sort((a, b) => b.weight - a.weight)
    .slice(0, 8)

  const data = combined.map((s) => ({
    skill: s.skill,
    'Role needs': Math.round(s.weight * 100),
    'You have': s.has ? Math.round(s.weight * 100) : 0,
  }))

  if (data.length < 3) {
    return (
      <div className="grid h-64 place-items-center text-sm text-ink-faint">
        Not enough skills to render a radar.
      </div>
    )
  }

  return (
    <ResponsiveContainer width="100%" height={300}>
      <RadarChart data={data} outerRadius="72%">
        <PolarGrid stroke="#2A323C" />
        <PolarAngleAxis dataKey="skill" tick={{ fontSize: 11, fill: '#93A0AE' }} />
        <PolarRadiusAxis domain={[0, 100]} tick={false} axisLine={false} />
        <Radar name="Role needs" dataKey="Role needs" stroke="#5C6773" fill="#93A0AE" fillOpacity={0.08} isAnimationActive={!reduced} />
        <Radar name="You have" dataKey="You have" stroke="#3FA694" fill="#3FA694" fillOpacity={0.34} isAnimationActive={!reduced} />
        <Tooltip contentStyle={TOOLTIP_STYLE} itemStyle={{ color: '#E7ECF2' }} labelStyle={{ color: '#93A0AE' }} cursor={false} />
      </RadarChart>
    </ResponsiveContainer>
  )
}
