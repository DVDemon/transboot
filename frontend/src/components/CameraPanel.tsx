import { useCallback, useEffect, useRef, useState } from 'react'
import VideoSurface from './VideoSurface'

type Tab = 'rgb' | 'depth'

/**
 * Плеер с двумя вкладками и управлением поворотом камеры рядом с картинкой.
 *
 * У камеры этой платформы есть только поворот (в URDF один шарнир astra_joint
 * с осью Z) — наклона нет, поэтому второго ползунка здесь нет.
 */
export default function CameraPanel() {
  const [tab, setTab] = useState<Tab>('rgb')
  const [state, setState] = useState('подключение…')
  const [pan, setPan] = useState(90)
  const [panSent, setPanSent] = useState(90)
  const [error, setError] = useState<string | null>(null)
  const debounceRef = useRef<number | null>(null)

  const sendPan = useCallback(async (value: number) => {
    try {
      const res = await fetch('/api/cmd/gimbal', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ pan: value }),
      })
      if (!res.ok) throw new Error(`HTTP ${res.status}`)
      setPanSent(value)
      setError(null)
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err))
    }
  }, [])

  // команда уходит через 250 мс после последнего движения ползунка:
  // pointerup ненадёжен — отпускание мыши вне элемента не доставляется
  function onPanChange(value: number) {
    setPan(value)
    if (debounceRef.current !== null) window.clearTimeout(debounceRef.current)
    debounceRef.current = window.setTimeout(() => void sendPan(value), 250)
  }

  // при переключении вкладки: гасим второй пайплайн на роботе и сбрасываем состояние
  useEffect(() => {
    setState('подключение…')
    void fetch('/api/media/active', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ stream: tab }),
    }).catch(() => undefined)
  }, [tab])

  const connected = state === 'connected'

  return (
    <div className="stream camera">
      <div className="stream-head">
        <div className="tabs">
          <button
            className={tab === 'rgb' ? 'tab active' : 'tab'}
            onClick={() => setTab('rgb')}
          >
            Камера
          </button>
          <button
            className={tab === 'depth' ? 'tab active' : 'tab'}
            onClick={() => setTab('depth')}
          >
            Глубина
          </button>
        </div>
        <span className={connected ? 'tag ok' : 'tag'}>{state}</span>
      </div>

      <VideoSurface key={tab} stream={tab} onStateChange={setState} />

      {tab === 'depth' && (
        <div className="stream-hint">
          0.3–3 м: синий — близко, красный — далеко, чёрный — нет данных
        </div>
      )}

      <div className="pan-control">
        <div className="joint-head">
          <span>Поворот камеры</span>
          <span className="joint-value">{pan}°</span>
        </div>
        <input
          type="range"
          min={60}
          max={120}
          value={pan}
          onChange={(e) => onPanChange(Number(e.target.value))}
        />
        <div className="stream-hint">
          камера поворачивается только по горизонтали; отправлено {panSent}°
        </div>
      </div>

      {error && <div className="stream-error">{error}</div>}
    </div>
  )
}
