import { Badge, scoreBand, useCountUp } from './ui'

const CX = 120
const CY = 120
const R = 92
const SW = 12
const C = 2 * Math.PI * R
const ARC = C * 0.75 // 270° sweep, gap at the bottom

/**
 * Signature element: a precision fit-score gauge rendered like a calibrated
 * instrument — a 270° dial with tick marks, an amber value sweep, and a
 * tabular-mono readout that counts up on load (respecting reduced-motion).
 */
export function FitScoreGauge({ score }: { score: number }) {
  const clamped = Math.max(0, Math.min(100, score))
  const n = useCountUp(clamped)
  const fraction = n / 100
  const band = scoreBand(clamped)

  const ticks = Array.from({ length: 11 }, (_, i) => {
    const rad = ((135 + i * 27) * Math.PI) / 180
    const major = i % 5 === 0
    const rIn = major ? R + 3 : R + 6
    const rOut = R + 13
    return {
      x1: CX + rIn * Math.cos(rad),
      y1: CY + rIn * Math.sin(rad),
      x2: CX + rOut * Math.cos(rad),
      y2: CY + rOut * Math.sin(rad),
      major,
    }
  })

  return (
    <div className="relative grid place-items-center">
      <svg width="220" height="220" viewBox="0 0 240 240" role="img" aria-label={`Fit score ${Math.round(clamped)} of 100`}>
        {ticks.map((t, i) => (
          <line
            key={i}
            x1={t.x1}
            y1={t.y1}
            x2={t.x2}
            y2={t.y2}
            stroke={t.major ? '#93A0AE' : '#2A323C'}
            strokeWidth={t.major ? 2 : 1.5}
            strokeLinecap="round"
          />
        ))}
        {/* Track */}
        <circle
          cx={CX}
          cy={CY}
          r={R}
          fill="none"
          stroke="#232B34"
          strokeWidth={SW}
          strokeLinecap="round"
          strokeDasharray={`${ARC} ${C}`}
          transform={`rotate(135 ${CX} ${CY})`}
        />
        {/* Value sweep */}
        <circle
          cx={CX}
          cy={CY}
          r={R}
          fill="none"
          stroke="#E6A537"
          strokeWidth={SW}
          strokeLinecap="round"
          strokeDasharray={`${ARC * fraction} ${C}`}
          transform={`rotate(135 ${CX} ${CY})`}
          style={{ filter: 'drop-shadow(0 0 6px rgba(230,165,55,0.35))' }}
        />
      </svg>
      <div className="absolute flex flex-col items-center">
        <span className="font-mono text-[10px] uppercase tracking-[0.2em] text-ink-faint">Fit score</span>
        <span className="mt-1 font-mono text-6xl font-semibold leading-none tabular-nums text-signal">
          {Math.round(n)}
        </span>
        <span className="mt-1 font-mono text-xs text-ink-faint">/ 100</span>
        <div className="mt-2.5">
          <Badge tone={band.tone}>{band.label}</Badge>
        </div>
      </div>
    </div>
  )
}


