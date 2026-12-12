import { useEffect, useState } from 'react'
import ArmPanel from './components/ArmPanel'
import CameraPanel from './components/CameraPanel'
import Drive from './components/Drive'
import LidarView from './components/LidarView'
import PeripheryPanel from './components/PeripheryPanel'
import { api, formatVoltage, type RobotSnapshot } from './lib/api'
import { applyTheme, getInitialTheme, type Theme } from './lib/theme'

const POLL_MS = 1000

export default function App() {
  const [state, setState] = useState<RobotSnapshot | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [theme, setTheme] = useState<Theme>(getInitialTheme)

  useEffect(() => {
    applyTheme(theme)
  }, [theme])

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
          {state?.rosbridge_connected ? 'ROS подключён' : 'нет связи с ROS'}
        </span>
        {error && <span className="muted error-inline">· {error}</span>}
        <span className="spacer" />
        <button
          className="icon-btn"
          title={theme === 'dark' ? 'Светлая тема' : 'Тёмная тема'}
          aria-label="Переключить тему"
          onClick={() => setTheme(theme === 'dark' ? 'light' : 'dark')}
        >
          {theme === 'dark' ? <SunIcon /> : <MoonIcon />}
        </button>
        <button
          className="stop-btn header-stop"
          onClick={() => {
            void fetch('/api/cmd/stop', { method: 'POST' })
          }}
        >
          СТОП
        </button>
      </header>

      <section className="video-row">
        <CameraPanel />
      </section>

      <section className="bottom-row">
        <LidarView />
        <Drive />

        <div className="cards">
          <Card
            title={state?.battery.estimate ? 'Заряд (оценка)' : 'Заряд'}
            low={Boolean(state?.battery.low)}
            value={
              state?.battery.percent !== null && state?.battery.percent !== undefined
                ? `${state.battery.percent}% · ${formatVoltage(state.battery.voltage)}`
                : '—'
            }
          />
          <Card title="Скорость" value={state ? `${state.vel.linear.toFixed(2)} м/с` : '—'} />
          <Card title="Поворот" value={state ? `${state.vel.angular.toFixed(2)} рад/с` : '—'} />
          <Card
            title="Поза"
            value={
              state
                ? `x ${state.pose.x.toFixed(2)} · y ${state.pose.y.toFixed(2)} · ψ ${state.pose.yaw.toFixed(2)}`
                : '—'
            }
          />
          <Card title="Лидар" value={state ? `${state.scan_hz.toFixed(1)} Гц` : '—'} />
          <Card title="Прошивка" value={state?.edition ? state.edition.toFixed(2) : '—'} />
        </div>
      </section>

      <section className="panel-row">
        <ArmPanel />
        <PeripheryPanel />
      </section>
    </div>
  )
}

function Card({ title, value, low }: { title: string; value: string; low?: boolean }) {
  return (
    <div className="card">
      <div className="card-title">{title}</div>
      <div className={low ? 'card-value low' : 'card-value'}>{value}</div>
    </div>
  )
}


function SunIcon() {
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor"
         strokeWidth="2" strokeLinecap="round">
      <circle cx="12" cy="12" r="4" />
      <path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" />
    </svg>
  )
}

function MoonIcon() {
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor"
         strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z" />
    </svg>
  )
}
