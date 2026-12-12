import { useEffect, useRef, useState } from 'react'

interface ScanFrame {
  angle_min: number
  angle_increment: number
  ranges: (number | null)[]
}

const SIZE = 360
const CENTER = SIZE / 2

export default function LidarView() {
  const canvasRef = useRef<HTMLCanvasElement | null>(null)
  const [hz, setHz] = useState<number>(0)
  const [age, setAge] = useState<number | null>(null)

  useEffect(() => {
    let alive = true
    let timer = 0

    async function tick() {
      try {
        const res = await fetch('/api/scan')
        if (!res.ok) throw new Error(String(res.status))
        const scan = (await res.json()) as ScanFrame
        if (!alive) return
        draw(canvasRef.current, scan)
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
    </div>
  )
}

function draw(canvas: HTMLCanvasElement | null, scan: ScanFrame) {
  if (!canvas) return
  const ctx = canvas.getContext('2d')
  if (!ctx) return

  ctx.clearRect(0, 0, SIZE, SIZE)

  // цвета берём из CSS-переменных, чтобы canvas следовал теме
  const vars = getComputedStyle(document.documentElement)
  const colorGrid = vars.getPropertyValue('--grid').trim() || '#232b35'
  const colorScan = vars.getPropertyValue('--scan').trim() || '#4fc3f7'
  const colorRobot = vars.getPropertyValue('--ok').trim() || '#3fb950'

  // адаптивный масштаб: вписываем самый дальний видимый объект
  const valid = scan.ranges.filter((v): v is number => v !== null && v > 0.1 && v < 20)
  const maxRange = Math.min(20, Math.max(2, Math.ceil(Math.max(1, ...valid))))
  const scale = (CENTER - 12) / maxRange

  // сетка дальности
  ctx.strokeStyle = colorGrid
  ctx.lineWidth = 1
  const ringStep = maxRange <= 4 ? 1 : maxRange <= 10 ? 2 : 5
  for (let r = ringStep; r <= maxRange; r += ringStep) {
    ctx.beginPath()
    ctx.arc(CENTER, CENTER, r * scale, 0, Math.PI * 2)
    ctx.stroke()
  }
  ctx.beginPath()
  ctx.moveTo(CENTER, 0)
  ctx.lineTo(CENTER, SIZE)
  ctx.moveTo(0, CENTER)
  ctx.lineTo(SIZE, CENTER)
  ctx.stroke()

  // точки скана
  ctx.fillStyle = colorScan
  const { angle_min, angle_increment, ranges } = scan
  for (let i = 0; i < ranges.length; i += 1) {
    const distance = ranges[i]
    if (distance === null || distance <= 0 || distance > maxRange) continue
    const angle = angle_min + i * angle_increment
    const x = CENTER + Math.cos(angle) * distance * scale
    const y = CENTER - Math.sin(angle) * distance * scale
    ctx.fillRect(x - 1, y - 1, 2, 2)
  }

  // робот
  ctx.fillStyle = colorRobot
  ctx.beginPath()
  ctx.moveTo(CENTER + 8, CENTER)
  ctx.lineTo(CENTER - 6, CENTER - 6)
  ctx.lineTo(CENTER - 6, CENTER + 6)
  ctx.closePath()
  ctx.fill()
}
