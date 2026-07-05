import {
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
  ZAxis,
} from 'recharts'

import type { SkillPoint } from '../lib/types'
import { usePrefersReducedMotion } from './ui'

export const CLUSTER_COLORS = ['#3FA694', '#E6A537', '#C76B7E', '#7FB5A8', '#D9B36A', '#B98CA0']

function PointTooltip({ active, payload }: any) {
  if (!active || !payload?.length) return null
  const p = payload[0].payload
  return (
    <div className="rounded-lg border border-line bg-surface px-3 py-2 text-xs shadow-panel">
      <div className="font-medium text-ink">{p.skill}</div>
      <div className="font-mono text-[11px] text-ink-faint">group {p.cluster + 1}</div>
    </div>
  )
}

/**
 * 2D PCA scatter of the candidate's skills, coloured by KMeans cluster. Shows
 * how the ML grouped the resume's skills without any hardcoded taxonomy.
 */
export function ClusterScatterPlot({ points }: { points: SkillPoint[] }) {
  const reduced = usePrefersReducedMotion()
  if (!points.length) {
    return <div className="grid h-64 place-items-center text-sm text-ink-faint">No skills to plot.</div>
  }

  const data = points.map((p) => ({ x: p.x, y: p.y, skill: p.skill, cluster: p.cluster_id }))

  return (
    <ResponsiveContainer width="100%" height={340}>
      <ScatterChart margin={{ top: 12, right: 16, bottom: 12, left: 0 }}>
        <CartesianGrid strokeDasharray="3 3" stroke="#232B34" />
        <XAxis type="number" dataKey="x" name="PC1" tick={{ fontSize: 10, fill: '#5C6773' }} axisLine={{ stroke: '#2A323C' }} tickLine={false} />
        <YAxis type="number" dataKey="y" name="PC2" tick={{ fontSize: 10, fill: '#5C6773' }} axisLine={{ stroke: '#2A323C' }} tickLine={false} />
        <ZAxis range={[130, 130]} />
        <Tooltip cursor={{ strokeDasharray: '3 3', stroke: '#3A4552' }} content={<PointTooltip />} />
        <Scatter data={data} fillOpacity={0.9} isAnimationActive={!reduced} animationDuration={700}>
          {data.map((d, i) => (
            <Cell key={i} fill={CLUSTER_COLORS[d.cluster % CLUSTER_COLORS.length]} stroke="#0F1418" strokeWidth={1.5} />
          ))}
        </Scatter>
      </ScatterChart>
    </ResponsiveContainer>
  )
}
