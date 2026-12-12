/**
 * Схема роборуки: вид сбоку (наклон + клешня) и компас поворота базы.
 *
 * Ориентиры из прошивки Yahboom: при 180° рука стоит вертикально,
 * уменьшение угла 7/8 уводит её вниз, уменьшение угла 9 раскрывает клешню.
 *
 * Сплошная линия — фактические углы (читаются из /CurrentAngle),
 * пунктир — цель, которую только что отправили оператором.
 */

interface Props {
  target: Record<number, number>
  actual: Record<number, number>
}

const L1 = 58          // длина первого звена, px
const L2 = 46          // длина второго звена, px
const BASE_X = 78
const BASE_Y = 168
const MAST = 26

function point(x: number, y: number) {
  return `${x.toFixed(1)},${y.toFixed(1)}`
}

function armPath(a8: number) {
  const pivot = { x: BASE_X, y: BASE_Y - MAST }
  const elbow = { x: pivot.x, y: pivot.y - L1 }
  const theta = ((180 - a8) * Math.PI) / 180
  const dir = { x: Math.sin(theta), y: -Math.cos(theta) }
  const tip = { x: elbow.x + L2 * dir.x, y: elbow.y + L2 * dir.y }
  return { pivot, elbow, tip, dir }
}

export default function ArmScheme({ target, actual }: Props) {
  const a7 = actual[7] ?? target[7] ?? 180
  const a8 = actual[8] ?? target[8] ?? 180
  const a9 = actual[9] ?? target[9] ?? 90

  const t7 = target[7] ?? a7
  const t8 = target[8] ?? a8
  const t9 = target[9] ?? a9

  const now = armPath(a8)
  const want = armPath(t8)

  // раскрытие клешни: при 180° закрыта, при 30° максимально раскрыта
  const open = Math.max(0, Math.min(1, (180 - a9) / 150))
  const openWant = Math.max(0, Math.min(1, (180 - t9) / 150))

  const jaw = (tip: { x: number; y: number }, dir: { x: number; y: number }, spread: number) => {
    const perp = { x: -dir.y, y: dir.x }
    const len = 13
    const half = 4 + spread * 12
    const left = {
      x: tip.x + perp.x * half,
      y: tip.y + perp.y * half,
    }
    const right = {
      x: tip.x - perp.x * half,
      y: tip.y - perp.y * half,
    }
    return {
      left: [point(left.x, left.y), point(left.x + dir.x * len, left.y + dir.y * len)],
      right: [point(right.x, right.y), point(right.x + dir.x * len, right.y + dir.y * len)],
    }
  }

  const jawNow = jaw(now.tip, now.dir, open)
  const jawWant = jaw(want.tip, want.dir, openWant)

  // компас поворота базы: 180° — вперёд
  const yaw = ((a7 - 180) * Math.PI) / 180
  const yawWant = ((t7 - 180) * Math.PI) / 180
  const CX = 214
  const CY = 82
  const R = 34

  return (
    <svg className="arm-scheme" viewBox="0 0 280 190" role="img" aria-label="Схема руки">
      {/* земля */}
      <line x1="20" y1={BASE_Y} x2="150" y2={BASE_Y} className="scheme-ground" />

      {/* основание и стойка */}
      <rect x={BASE_X - 14} y={BASE_Y - 12} width="28" height="12" rx="3" className="scheme-base" />
      <line x1={BASE_X} y1={BASE_Y - 12} x2={BASE_X} y2={BASE_Y - MAST} className="scheme-link" />

      {/* цель — пунктиром */}
      <polyline
        className="scheme-target"
        points={[
          point(want.pivot.x, want.pivot.y),
          point(want.elbow.x, want.elbow.y),
          point(want.tip.x, want.tip.y),
        ].join(' ')}
      />
      <polyline className="scheme-target" points={jawWant.left.join(' ')} />
      <polyline className="scheme-target" points={jawWant.right.join(' ')} />

      {/* факт — сплошной */}
      <polyline
        className="scheme-link"
        points={[
          point(now.pivot.x, now.pivot.y),
          point(now.elbow.x, now.elbow.y),
          point(now.tip.x, now.tip.y),
        ].join(' ')}
      />
      <polyline className="scheme-jaw" points={jawNow.left.join(' ')} />
      <polyline className="scheme-jaw" points={jawNow.right.join(' ')} />

      {/* шарниры */}
      <circle cx={now.pivot.x} cy={now.pivot.y} r="4" className="scheme-joint" />
      <circle cx={now.elbow.x} cy={now.elbow.y} r="3.5" className="scheme-joint" />

      {/* поворот базы */}
      <circle cx={CX} cy={CY} r={R} className="scheme-dial" />
      <line x1={CX - R} y1={CY} x2={CX + R} y2={CY} className="scheme-dial-axis" />
      <line x1={CX} y1={CY - R} x2={CX} y2={CY + R} className="scheme-dial-axis" />
      <line
        className="scheme-target"
        x1={CX}
        y1={CY}
        x2={CX + Math.sin(yawWant) * R}
        y2={CY - Math.cos(yawWant) * R}
      />
      <line
        className="scheme-needle"
        x1={CX}
        y1={CY}
        x2={CX + Math.sin(yaw) * R}
        y2={CY - Math.cos(yaw) * R}
      />
      <circle cx={CX} cy={CY} r="3" className="scheme-joint" />
      <text x={CX} y={CY + R + 14} className="scheme-label" textAnchor="middle">
        поворот {a7.toFixed(0)}°
      </text>

      <text x={BASE_X} y={BASE_Y + 16} className="scheme-label" textAnchor="middle">
        наклон {a8.toFixed(0)}° · захват {a9.toFixed(0)}°
      </text>
    </svg>
  )
}
