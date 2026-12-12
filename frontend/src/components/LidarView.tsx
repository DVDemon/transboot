import { useEffect, useRef, useState } from 'react'

interface ScanFrame {
  angle_min: number
  angle_increment: number
  ranges: (number | null)[]
}

const SIZE = 360
const CENTER = SIZE / 2
const PAD = 16

export default function LidarView() {
  const canvasRef = useRef<HTMLCanvasElement | null>(null)
  const [hz, setHz] = useState<number>(0)
  const [age, setAge] = useState<number | null>(null)
  const [range, setRange] = useState(6)          // метров в радиусе экрана
  const rangeRef = useRef(range)
  rangeRef.current = range

  useEffect(() => {
    let alive = true
    let timer = 0

    async function tick() {
      try {
        const res = await fetch('/api/scan')
        if (!res.ok) throw new Error(String(res.status))
        const scan = (await res.json()) as ScanFrame
        if (!alive) return
        draw(canvasRef.current, scan, rangeRef.current)
        setAge(0)
      } catch {
        // молча ждём следующего кадра
      }
    }

    tick()
    timer = window.setInterval(tick, 250)

    const hzTimer = window.setInterval(async () => {
      try {
        const res = await fetch('/api/state')
        const state = await res.json()
        if (!alive) return
        setHz(state.scan_hz ?? 0)
        setAge(state.scan_age ?? null)
      } catch {
        /* ignore */
      }
    }, 1000)

    return () => {
      alive = false
      window.clearInterval(timer)
      window.clearInterval(hzTimer)
    }
  }, [])

  return (
    <div className="lidar">
      <div className="stream-head">
        <span>Лидар</span>
        <span className="tag">
          {hz.toFixed(1)} Гц{age !== null && age > 2 ? ' · устарело' : ''}
        </span>
      </div>
      <canvas ref={canvasRef} width={SIZE} height={SIZE} />
      <div className="joint" style={{ marginTop: 10 }}>
        <div className="joint-head">
          <span>Обзор</span>
          <span className="joint-value">{range} м</span>
        </div>
        <input
          type="range"
          min={2}
          max={15}
          step={1}
          value={range}
          onChange={(e) => setRange(Number(e.target.value))}
        />
      </div>
    </div>
  )
}

function draw(canvas: HTMLCanvasElement | null, scan: ScanFrame, range: number) {
  if (!canvas) return
  const ctx = canvas.getContext('2d')
  if (!ctx) return

  ctx.clearRect(0, 0, SIZE, SIZE)

  const vars = getComputedStyle(document.documentElement)
  const colorGrid = vars.getPropertyValue('--grid').trim() || '#d9e4f2'
  const colorScan = vars.getPropertyValue('--scan').trim() || '#0271ff'
  const colorRobot = vars.getPropertyValue('--green').trim() || '#15803d'
  const colorMuted = vars.getPropertyValue('--muted').trim() || '#5b7184'

  const scale = (CENTER - PAD) / range

  // сетка дальности + подписи
  const step = range <= 4 ? 1 : range <= 8 ? 2 : 5
  ctx.strokeStyle = colorGrid
  ctx.lineWidth = 1
  ctx.font = '10px system-ui, sans-serif'
  ctx.fillStyle = colorMuted
  ctx.textAlign = 'left'
  ctx.textBaseline = 'middle'

  for (let r = step; r <= range; r += step) {
    const radius = r * scale
    ctx.beginPath()
    ctx.arc(CENTER, CENTER, radius, 0, Math.PI * 2)
    ctx.stroke()
    // подпись у вертикальной оси, чуть выше кольца
    ctx.fillText(`${r} м`, CENTER + 4, CENTER - radius + 7)
  }

  // оси
  ctx.beginPath()
  ctx.moveTo(CENTER, PAD - 4)
  ctx.lineTo(CENTER, SIZE - PAD + 4)
  ctx.moveTo(PAD - 4, CENTER)
  ctx.lineTo(SIZE - PAD + 4, CENTER)
  ctx.stroke()

  // точки скана
  ctx.fillStyle = colorScan
  const { angle_min, angle_increment, ranges } = scan
  for (let i = 0; i < ranges.length; i += 1) {
    const distance = ranges[i]
    if (distance === null || distance <= 0 || distance > range) continue
    const angle = angle_min + i * angle_increment
    const x = CENTER + Math.cos(angle) * distance * scale
    const y = CENTER - Math.sin(angle) * distance * scale
    ctx.fillRect(x - 1, y - 1, 2, 2)
  }

  // робот: нос смотрит влево — так лидар ориентирован на корпусе
  // (нулевой угол скана направлен назад, поэтому передняя точка карты слева)
  ctx.fillStyle = colorRobot
  ctx.beginPath()
  ctx.moveTo(CENTER - 8, CENTER)
  ctx.lineTo(CENTER + 6, CENTER - 6)
  ctx.lineTo(CENTER + 6, CENTER + 6)
  ctx.closePath()
  ctx.fill()
}
