import { useCallback, useEffect, useRef, useState } from 'react'

const MAX_ANGULAR = 1.5
const SEND_MS = 100
const TTL_MS = 400

export default function Drive() {
  const padRef = useRef<HTMLDivElement | null>(null)
  const timerRef = useRef<number | null>(null)
  const vecRef = useRef({ linear: 0, angular: 0 })

  const [limit, setLimit] = useState(0.3)
  const [active, setActive] = useState(false)
  const [sent, setSent] = useState({ linear: 0, angular: 0 })
  const [error, setError] = useState<string | null>(null)

  const sendVel = useCallback(
    async (linear: number, angular: number) => {
      try {
        const res = await fetch('/api/cmd/vel', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ linear, angular, ttl_ms: TTL_MS }),
        })
        if (!res.ok) throw new Error(`HTTP ${res.status}`)
        setError(null)
      } catch (err) {
        setError(err instanceof Error ? err.message : String(err))
      }
    },
    [],
  )

  const stop = useCallback(async () => {
    if (timerRef.current !== null) {
      window.clearInterval(timerRef.current)
      timerRef.current = null
    }
    vecRef.current = { linear: 0, angular: 0 }
    setActive(false)
    setSent({ linear: 0, angular: 0 })
    try {
      await fetch('/api/cmd/stop', { method: 'POST' })
    } catch {
      /* робот всё равно остановится по таймауту watchdog-а */
    }
  }, [])

  // отпустили кнопку где угодно / ушли со страницы — тормозим
  useEffect(() => {
    const onUp = () => {
      if (timerRef.current !== null) void stop()
    }
    const onHide = () => {
      if (document.hidden) void stop()
    }
    window.addEventListener('pointerup', onUp)
    document.addEventListener('visibilitychange', onHide)
    return () => {
      window.removeEventListener('pointerup', onUp)
      document.removeEventListener('visibilitychange', onHide)
      void stop()
    }
  }, [stop])

  useEffect(() => {
    vecRef.current = { linear: 0, angular: 0 }
  }, [limit])

  function updateFromEvent(event: React.PointerEvent<HTMLDivElement>) {
    const pad = padRef.current
    if (!pad) return
    const rect = pad.getBoundingClientRect()
    const cx = rect.left + rect.width / 2
    const cy = rect.top + rect.height / 2
    const radius = rect.width / 2 - 8

    let dx = (event.clientX - cx) / radius
    let dy = (event.clientY - cy) / radius
    const len = Math.hypot(dx, dy)
    if (len > 1) {
      dx /= len
      dy /= len
    }
    // вверх = вперёд, вправо = поворот по часовой
    const linear = -dy * limit
    const angular = -dx * MAX_ANGULAR
    vecRef.current = { linear, angular }
    setSent({ linear, angular })
  }

  function onPointerDown(event: React.PointerEvent<HTMLDivElement>) {
    event.currentTarget.setPointerCapture(event.pointerId)
    setActive(true)
    updateFromEvent(event)
    if (timerRef.current === null) {
      timerRef.current = window.setInterval(() => {
        const { linear, angular } = vecRef.current
        void sendVel(linear, angular)
      }, SEND_MS)
    }
  }

  function onPointerMove(event: React.PointerEvent<HTMLDivElement>) {
    if (!active) return
    updateFromEvent(event)
  }

  function onPointerUp() {
    if (active) void stop()
  }

  const padStyle = {
    '--knob-x': `${(sent.angular / -MAX_ANGULAR) * 34}%`,
    '--knob-y': `${(sent.linear / -limit) * 34}%`,
  } as React.CSSProperties

  return (
    <div className="drive">
      <div className="stream-head">
        <span>Управление</span>
        <span className={active ? 'tag ok' : 'tag'}>{active ? 'команды идут' : 'ожидание'}</span>
      </div>

      <div
        ref={padRef}
        className="pad"
        style={padStyle}
        onPointerDown={onPointerDown}
        onPointerMove={onPointerMove}
        onPointerUp={onPointerUp}
        onPointerCancel={onPointerUp}
      >
        <div className="pad-cross" />
        <div className="knob" />
      </div>

      <div className="drive-row">
        <label>
          лимит {limit.toFixed(2)} м/с
          <input
            type="range"
            min={0.05}
            max={0.4}
            step={0.05}
            value={limit}
            onChange={(e) => setLimit(Number(e.target.value))}
          />
        </label>
      </div>

      <div className="drive-row">
        <span className="muted">
          вперёд {sent.linear.toFixed(2)} м/с · поворот {sent.angular.toFixed(2)} рад/с
        </span>
      </div>

      <button className="stop-btn" onClick={() => void stop()}>
        СТОП
      </button>

      {error && <div className="stream-error">{error}</div>}
      <div className="stream-hint">
        Движение только пока держите палец/мышь на площадке. Отпустили — робот встаёт.
      </div>
    </div>
  )
}
