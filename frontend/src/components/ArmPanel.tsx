import { useCallback, useRef, useState } from 'react'
import ArmScheme from './ArmScheme'

interface Joint {
  id: number
  angle: number
}

const JOINTS = [
  { id: 7, name: 'Плечо', min: 0, max: 225 },
  { id: 8, name: 'Локоть', min: 30, max: 270 },
  { id: 9, name: 'Захват', min: 30, max: 180 },
]

export default function ArmPanel() {
  const [pose, setPose] = useState<Record<number, number>>({ 7: 180, 8: 180, 9: 90 })
  const [actual, setActual] = useState<Joint[]>([])
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [reading, setReading] = useState(false)
  const poseRef = useRef(pose)
  const debounceRef = useRef<Record<number, number>>({})
  poseRef.current = pose

  // Фактические углы читаются только по кнопке: постоянный опрос
  // /CurrentAngle через rosbridge блокирует очередь команд, из-за чего
  // перестаёт работать в том числе поворот камеры.
  const readActual = useCallback(async () => {
    setReading(true)
    try {
      const res = await fetch('/api/arm/read', { method: 'POST' })
      if (!res.ok) {
        const body = await res.json().catch(() => ({}))
        throw new Error(body.detail ?? `HTTP ${res.status}`)
      }
      const data = await res.json()
      setActual((data.joints ?? []) as Joint[])
      setError(null)
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err))
    } finally {
      setReading(false)
    }
  }, [])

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
        <span className="tag">{busy ? 'команда…' : reading ? 'чтение…' : 'готова'}</span>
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

      <button className="btn" onClick={() => void readActual()} disabled={reading}>
        {reading ? 'чтение углов…' : 'Прочитать фактические углы'}
      </button>
      <button className="btn" onClick={home}>
        В домашнюю позу
      </button>
      <div className="stream-hint">
        Фактические углы — по кнопке: постоянный опрос блокирует канал поворота камеры.
      </div>

      {error && <div className="stream-error">{error}</div>}
    </div>
  )
}
