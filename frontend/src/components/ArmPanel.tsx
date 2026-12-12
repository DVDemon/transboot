import { useCallback, useEffect, useRef, useState } from 'react'
import ArmScheme from './ArmScheme'

interface Joint {
  id: number
  angle: number
}

const JOINTS = [
  { id: 7, name: 'Поворот базы', min: 0, max: 225 },
  { id: 8, name: 'Наклон', min: 30, max: 270 },
  { id: 9, name: 'Захват', min: 30, max: 180 },
]

export default function ArmPanel() {
  const [pose, setPose] = useState<Record<number, number>>({ 7: 180, 8: 180, 9: 90 })
  const [actual, setActual] = useState<Joint[]>([])
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const poseRef = useRef(pose)
  const debounceRef = useRef<Record<number, number>>({})
  const syncedRef = useRef(false)   // ползунки инициализируются фактической позой
  poseRef.current = pose

  const loadActual = useCallback(async () => {
    try {
      const res = await fetch('/api/arm')
      if (!res.ok) throw new Error(`HTTP ${res.status}`)
      const data = await res.json()
      const joints = (data.joints ?? []) as Joint[]
      setActual(joints)
      setError(null)
      // первый ответ — подставляем в ползунки реальную позу руки,
      // чтобы UI не показывал цель, которой на железе нет
      if (!syncedRef.current && joints.length) {
        syncedRef.current = true
        setPose((prev) => {
          const next = { ...prev }
          joints.forEach((j) => {
            if (typeof j.angle === 'number') next[j.id] = Math.round(j.angle)
          })
          return next
        })
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err))
    }
  }, [])

  useEffect(() => {
    void loadActual()
    const timer = window.setInterval(() => void loadActual(), 1000)
    return () => window.clearInterval(timer)
  }, [loadActual])

  async function send(joints: { id: number; angle: number; run_time?: number }[]) {
    setBusy(true)
    try {
      const res = await fetch('/api/cmd/arm', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ joints }),
      })
      if (!res.ok) {
        const body = await res.json().catch(() => ({}))
        throw new Error(body.detail ?? `HTTP ${res.status}`)
      }
      setError(null)
      window.setTimeout(() => void loadActual(), 400)
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err))
    } finally {
      setBusy(false)
    }
  }

  function applyJoint(id: number) {
    void send([{ id, angle: poseRef.current[id], run_time: 800 }])
  }

  // отправляем через 250 мс после последнего движения ползунка
  function scheduleJoint(id: number, value: number) {
    setPose((p) => ({ ...p, [id]: value }))
    const timers = debounceRef.current
    if (timers[id]) window.clearTimeout(timers[id])
    timers[id] = window.setTimeout(() => applyJoint(id), 250)
  }

  function home() {
    void send([
      { id: 7, angle: 180, run_time: 900 },
      { id: 8, angle: 180, run_time: 900 },
      { id: 9, angle: 90, run_time: 700 },
    ])
  }

  const actualById: Record<number, number> = {}
  actual.forEach((j) => {
    actualById[j.id] = j.angle
  })

  return (
    <div className="panel">
      <div className="stream-head">
        <span>Роборука</span>
        <span className="tag">{busy ? 'команда…' : 'готова'}</span>
      </div>

      <ArmScheme target={pose} actual={actualById} />

      {JOINTS.map((joint) => (
        <div className="joint" key={joint.id}>
          <div className="joint-head">
            <span>
              {joint.name} <span className="muted">(ID {joint.id})</span>
            </span>
            <span className="joint-value">
              {pose[joint.id].toFixed(0)}°
              {actualById[joint.id] !== undefined && (
                <span className="muted"> · факт {actualById[joint.id].toFixed(0)}°</span>
              )}
            </span>
          </div>
          <input
            type="range"
            min={joint.min}
            max={joint.max}
            step={1}
            value={pose[joint.id]}
            onChange={(e) => scheduleJoint(joint.id, Number(e.target.value))}
          />
        </div>
      ))}

      <button className="btn" onClick={home}>
        В домашнюю позу
      </button>

      {error && <div className="stream-error">{error}</div>}
    </div>
  )
}
