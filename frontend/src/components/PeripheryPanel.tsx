import { useCallback, useRef, useState } from 'react'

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
  const [effect, setEffect] = useState(0)
  const [speed, setSpeed] = useState(5)
  const [headlight, setHeadlight] = useState(0)
  const [error, setError] = useState<string | null>(null)
  const debounceRef = useRef<number | null>(null)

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
        <span>Свет и звук</span>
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
          onChange={(e) => {
            const value = Number(e.target.value)
            setHeadlight(value)
            if (debounceRef.current !== null) window.clearTimeout(debounceRef.current)
            debounceRef.current = window.setTimeout(
              () => void call('/api/cmd/headlight', { level: value }), 250)
          }}
        />
      </div>

      <button className="btn" onClick={() => void call('/api/cmd/buzzer', { ms: 300 })}>
        Зуммер
      </button>

      {error && <div className="stream-error">{error}</div>}
    </div>
  )
}
