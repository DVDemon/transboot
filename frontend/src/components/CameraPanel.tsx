import { useCallback, useEffect, useRef, useState } from 'react'
import VideoSurface from './VideoSurface'

type Tab = 'rgb' | 'depth'

const PAN_LIMIT = 45

/**
 * Плеер с двумя вкладками и поворотом камеры.
 *
 * Pan задаётся смещением от положения «прямо»: сервопривод не отдаёт
 * фактическую позицию, поэтому backend считает центром 90° и разрешает
 * −45…+45° вокруг него. Смещение хранится в backend и подтягивается при
 * открытии страницы, чтобы ползунок не прыгал в 0 после перезагрузки UI.
 */
export default function CameraPanel() {
  const [tab, setTab] = useState<Tab>('rgb')
  const [state, setState] = useState('подключение…')
  const [pan, setPan] = useState(0)
  const [panLimit, setPanLimit] = useState(PAN_LIMIT)
  const [panError, setPanError] = useState<string | null>(null)
  const panTimer = useRef<number | null>(null)

  // при переключении вкладки: гасим второй пайплайн на роботе и сбрасываем состояние
  useEffect(() => {
    setState('подключение…')
    void fetch('/api/media/active', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ stream: tab }),
    }).catch(() => undefined)
  }, [tab])

  // текущее смещение камеры — из backend, а не из localStorage
  useEffect(() => {
    let alive = true
    fetch('/api/camera/pan')
      .then((res) => (res.ok ? res.json() : null))
      .then((data) => {
        if (!alive || !data) return
        const limit = typeof data.max === 'number' ? Math.abs(data.max) : PAN_LIMIT
        if (typeof data.max === 'number') setPanLimit(limit)
        if (typeof data.offset === 'number') {
          setPan(Math.max(-limit, Math.min(limit, Math.round(data.offset))))
        }
      })
      .catch(() => undefined)
    return () => {
      alive = false
    }
  }, [])

  const sendPan = useCallback(async (offset: number) => {
    try {
      const res = await fetch('/api/camera/pan', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ offset }),
      })
      if (!res.ok) {
        const body = await res.json().catch(() => ({}))
        throw new Error(body.detail ?? `HTTP ${res.status}`)
      }
      setPanError(null)
    } catch (err) {
      setPanError(err instanceof Error ? err.message : String(err))
    }
  }, [])

  // во время перетаскивания не спамим сервопривод: 200 мс после последнего шага
  function schedulePan(value: number) {
    setPan(value)
    if (panTimer.current !== null) window.clearTimeout(panTimer.current)
    panTimer.current = window.setTimeout(() => void sendPan(value), 200)
  }

  useEffect(
    () => () => {
      if (panTimer.current !== null) window.clearTimeout(panTimer.current)
    },
    [],
  )

  // «Прямо» должно отменять ещё не отправленное движение ползунка,
  // иначе отложенный таймер вернёт камеру в старое положение
  function centerPan() {
    if (panTimer.current !== null) {
      window.clearTimeout(panTimer.current)
      panTimer.current = null
    }
    setPan(0)
    void sendPan(0)
  }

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

      <div className="joint pan-control">
        <div className="joint-head">
          <span>
            Поворот камеры <span className="muted">(−{panLimit}…+{panLimit}°)</span>
          </span>
          <span className="joint-value">
            {pan > 0 ? `+${pan}` : pan}°
          </span>
        </div>
        <input
          type="range"
          min={-panLimit}
          max={panLimit}
          step={1}
          value={pan}
          onChange={(event) => schedulePan(Number(event.target.value))}
        />
        <div className="chips">
          <button
            className={pan === 0 ? 'chip active' : 'chip'}
            onClick={centerPan}
          >
            Прямо
          </button>
          <span className="muted stream-hint">
            отрицательное значение — влево, положительное — вправо
          </span>
        </div>
      </div>

      {tab === 'depth' && (
        <div className="stream-hint">
          0.3–3 м: синий — близко, красный — далеко, чёрный — нет данных
        </div>
      )}

      {panError && <div className="stream-error">{panError}</div>}
    </div>
  )
}
