import { useCallback, useState } from 'react'

const EFFECTS = [
  { value: 0, label: 'Выкл' },
  { value: 1, label: 'Бегущая' },
  { value: 2, label: 'Бегущая ↺' },
  { value: 3, label: 'Дыхание' },
  { value: 4, label: 'Градиент' },
  { value: 5, label: 'Звёзды' },
  { value: 6, label: 'Заряд' },
]

export default function PeripheryPanel() {
  const [pan, setPan] = useState(90)
  const [tilt, setTilt] = useState(80)
  const [effect, setEffect] = useState(0)
  const [speed, setSpeed] = useState(5)
  const [headlight, setHeadlight] = useState(0)
  const [error, setError] = useState<string | null>(null)

  const call = useCallback(async (path: string, body: unknown) => {
    try {
      const res = await fetch(path, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      })
      if (!res.ok) throw new Error(`HTTP ${res.status}`)
      setError(null)
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err))
    }
  }, [])

  return (
    <div className="panel">
      <div className="stream-head">
        <span>Подвес и свет</span>
      </div>

      <div className="joint">
        <div className="joint-head">
          <span>Поворот камеры</span>
          <span className="joint-value">{pan}°</span>
        </div>
        <input
          type="range"
          min={60}
          max={120}
          value={pan}
          onChange={(e) => setPan(Number(e.target.value))}
          onPointerUp={() => void call('/api/cmd/gimbal', { pan })}
          onKeyUp={() => void call('/api/cmd/gimbal', { pan })}
        />
      </div>

      <div className="joint">
        <div className="joint-head">
          <span>Наклон камеры</span>
          <span className="joint-value">{tilt}°</span>
        </div>
        <input
          type="range"
          min={0}
          max={140}
          value={tilt}
          onChange={(e) => setTilt(Number(e.target.value))}
          onPointerUp={() => void call('/api/cmd/gimbal', { tilt })}
          onKeyUp={() => void call('/api/cmd/gimbal', { tilt })}
        />
      </div>

      <div className="subhead">RGB-лента</div>
      <div className="chips">
        {EFFECTS.map((item) => (
          <button
            key={item.value}
            className={effect === item.value ? 'chip active' : 'chip'}
            onClick={() => {
              setEffect(item.value)
              void call('/api/cmd/light', { effect: item.value, speed })
            }}
          >
            {item.label}
          </button>
        ))}
      </div>

      <div className="joint">
        <div className="joint-head">
          <span>Скорость эффекта</span>
          <span className="joint-value">{speed}</span>
        </div>
        <input
          type="range"
          min={1}
          max={10}
          value={speed}
          onChange={(e) => setSpeed(Number(e.target.value))}
          onPointerUp={() => void call('/api/cmd/light', { effect, speed })}
        />
      </div>

      <div className="joint">
        <div className="joint-head">
          <span>Фара</span>
          <span className="joint-value">{headlight}%</span>
        </div>
        <input
          type="range"
          min={0}
          max={100}
          value={headlight}
          onChange={(e) => setHeadlight(Number(e.target.value))}
          onPointerUp={() => void call('/api/cmd/headlight', { level: headlight })}
          onKeyUp={() => void call('/api/cmd/headlight', { level: headlight })}
        />
      </div>

      <button className="btn" onClick={() => void call('/api/cmd/buzzer', { ms: 300 })}>
        Зуммер
      </button>

      {error && <div className="stream-error">{error}</div>}
    </div>
  )
}
