import { useEffect, useState } from 'react'
import { api, formatVoltage, type RobotSnapshot } from './lib/api'

const POLL_MS = 1000

export default function App() {
  const [state, setState] = useState<RobotSnapshot | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let alive = true

    async function poll() {
      try {
        const snapshot = await api.state()
        if (!alive) return
        setState(snapshot)
        setError(null)
      } catch (err) {
        if (!alive) return
        setError(err instanceof Error ? err.message : String(err))
      }
    }

    poll()
    const timer = window.setInterval(poll, POLL_MS)
    return () => {
      alive = false
      window.clearInterval(timer)
    }
  }, [])

  return (
    <div className="app">
      <header>
        <h1>Transbot</h1>
        <span className={state?.rosbridge_connected ? 'dot ok' : 'dot bad'} />
        <span className="muted">
          {state?.rosbridge_connected ? 'rosbridge подключён' : 'нет связи с ROS'}
        </span>
      </header>

      {error && <div className="error">Ошибка: {error}</div>}

      <section className="grid">
        <Card title="Питание" value={formatVoltage(state?.battery.voltage ?? null)} />
        <Card title="Лидар" value={state ? `${state.scan_hz.toFixed(1)} Гц` : '—'} />
        <Card
          title="Скорость"
          value={state ? `${state.vel.linear.toFixed(2)} м/с` : '—'}
        />
        <Card
          title="Поза"
          value={
            state
              ? `x ${state.pose.x.toFixed(2)} · y ${state.pose.y.toFixed(2)} · ψ ${state.pose.yaw.toFixed(2)}`
              : '—'
          }
        />
      </section>

      <pre className="raw">{JSON.stringify(state, null, 2)}</pre>
    </div>
  )
}

function Card({ title, value }: { title: string; value: string }) {
  return (
    <div className="card">
      <div className="card-title">{title}</div>
      <div className="card-value">{value}</div>
    </div>
  )
}
