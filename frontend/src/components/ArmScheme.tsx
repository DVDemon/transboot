/**
 * Схема роборуки: двухзвенник в вертикальной плоскости + клешня.
 *
 * Фактическая механика этой платформы: горизонтального поворота у руки нет,
 * работают два сочленения в вертикальной плоскости и захват:
 *   7 — плечо, 8 — локоть, 9 — клешня.
 *
 * Семантика прошивки: при 180° рука вытянута вверх, уменьшение 7/8 уводит
 * звено вниз-вперёд, уменьшение 9 раскрывает клешню.
 *
 * Сплошная линия — фактические углы (/CurrentAngle), пунктир — цель из UI.
 */

interface Props {
  target: Record<number, number>
  actual: Record<number, number>
}

const L1 = 66          // плечо, px
const L2 = 58          // локоть, px
const BASE_X = 140
const BASE_Y = 172
const PEDESTAL = 16

/**
 * Поправка монтажа: кронштейн руки прикручен к передней планке под углом,
 * поэтому «180° на сервоприводе» — это не строго вертикаль.
 * Подобрано по фото робота: при плече 127° первое звено стоит ~20° от
 * вертикали, при локте 80° второе уходит вниз-вперёд.
 * Уточняется калибровкой (см. ops/arm-calibration.md).
 */
const MOUNT_OFFSET = -33

const rad = (deg: number) => (deg * Math.PI) / 180

function jointsFor(a7: number, a8: number) {
  const pivot = { x: BASE_X, y: BASE_Y - PEDESTAL }
  const t1 = rad(180 - a7 + MOUNT_OFFSET)  // плечо от вертикали
  const d1 = { x: Math.sin(t1), y: -Math.cos(t1) }
  const elbow = { x: pivot.x + L1 * d1.x, y: pivot.y + L1 * d1.y }

  const t2 = t1 + rad(180 - a8)            // локоть относительно плеча
  const d2 = { x: Math.sin(t2), y: -Math.cos(t2) }
  const tip = { x: elbow.x + L2 * d2.x, y: elbow.y + L2 * d2.y }

  return { pivot, elbow, tip, d2 }
}

export default function ArmScheme({ target, actual }: Props) {
  const a7 = actual[7] ?? target[7] ?? 180
  const a8 = actual[8] ?? target[8] ?? 180
  const a9 = actual[9] ?? target[9] ?? 90

  const t7 = target[7] ?? a7
  const t8 = target[8] ?? a8
  const t9 = target[9] ?? a9

  const now = jointsFor(a7, a8)
  const want = jointsFor(t7, t8)

  const openOf = (angle: number) => Math.max(0, Math.min(1, (180 - angle) / 150))

  const jaw = (tip: { x: number; y: number }, dir: { x: number; y: number }, open: number) => {
    const perp = { x: -dir.y, y: dir.x }
    const len = 14
    const half = 3 + open * 11
    const a = { x: tip.x + perp.x * half, y: tip.y + perp.y * half }
    const b = { x: tip.x - perp.x * half, y: tip.y - perp.y * half }
    return {
      left: `${a.x.toFixed(1)},${a.y.toFixed(1)} ${(a.x + dir.x * len).toFixed(1)},${(a.y + dir.y * len).toFixed(1)}`,
      right: `${b.x.toFixed(1)},${b.y.toFixed(1)} ${(b.x + dir.x * len).toFixed(1)},${(b.y + dir.y * len).toFixed(1)}`,
    }
  }

  const jawNow = jaw(now.tip, now.d2, openOf(a9))
  const jawWant = jaw(want.tip, want.d2, openOf(t9))

  return (
    <div className="arm-scheme-wrap">
    <svg className="arm-scheme" viewBox="0 0 280 190" role="img" aria-label="Схема руки">
      {/* земля и основание */}
      <line x1={BASE_X - 52} y1={BASE_Y} x2={BASE_X + 52} y2={BASE_Y} className="scheme-ground" />
      <rect x={BASE_X - 18} y={BASE_Y - 10} width="36" height="10" rx="3" className="scheme-base" />
      <line x1={BASE_X} y1={BASE_Y - 10} x2={BASE_X} y2={BASE_Y - PEDESTAL} className="scheme-link" />

      {/* цель — пунктиром */}
      <polyline
        className="scheme-target"
        points={`${want.pivot.x},${want.pivot.y} ${want.elbow.x},${want.elbow.y} ${want.tip.x},${want.tip.y}`}
      />
      <polyline className="scheme-target" points={jawWant.left} />
      <polyline className="scheme-target" points={jawWant.right} />

      {/* факт — сплошным */}
      <polyline
        className="scheme-link"
        points={`${now.pivot.x},${now.pivot.y} ${now.elbow.x},${now.elbow.y} ${now.tip.x},${now.tip.y}`}
      />
      <polyline className="scheme-jaw" points={jawNow.left} />
      <polyline className="scheme-jaw" points={jawNow.right} />

      {/* шарниры */}
      <circle cx={now.pivot.x} cy={now.pivot.y} r="4.5" className="scheme-joint" />
      <circle cx={now.elbow.x} cy={now.elbow.y} r="4" className="scheme-joint" />
    </svg>

      <div className="scheme-caption">
        плечо {a7.toFixed(0)}° · локоть {a8.toFixed(0)}° · захват {a9.toFixed(0)}°
      </div>
    </div>
  )
}
