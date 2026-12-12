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
  const [stale, setStale] = useState(false)

  useEffect(() => {
    applyTheme(theme)
  }, [theme])

  // следим, не выкатили ли новую сборку: у открытой страницы остаётся старый JS,
  // из-за этого кажется, что «приложение не реагирует»
  useEffect(() => {
    let alive = true
    async function check() {
      try {
        const res = await fetch('/api/version', { cache: 'no-store' })
        if (!res.ok) return
        const data = await res.json()
        if (alive && data.build && data.build !== __BUILD_ID__) setStale(true)
      } catch {
        /* backend недоступен — индикатор связи покажет отдельно */
      }
    }
    check()
    const timer = window.setInterval(check, 20000)
    return () => {
      alive = false
      window.clearInterval(timer)
    }
  }, [])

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
        <div className="head-left">
          <h1>Transbot</h1>
          <span className={state?.rosbridge_connected ? 'dot ok' : 'dot bad'} />
          <span className="muted status-text">
            {state?.rosbridge_connected ? 'ROS подключён' : 'нет связи'}
          </span>
        </div>

        <div className="head-right">
        <div className="stats">
          <Stat
            label="заряд"
            value={
              state?.battery.percent !== null && state?.battery.percent !== undefined
                ? `${state.battery.percent}% · ${formatVoltage(state.battery.voltage)}`
                : '—'
            }
            low={Boolean(state?.battery.low)}
          />
          <Stat label="скорость" value={state ? `${state.vel.linear.toFixed(2)} м/с` : '—'} />
          <Stat label="поворот" value={state ? `${state.vel.angular.toFixed(2)} рад/с` : '—'} />
          <Stat
            label="поза"
            value={state ? `x ${state.pose.x.toFixed(2)} · y ${state.pose.y.toFixed(2)}` : '—'}
            hideMobile
          />
          <Stat label="лидар" value={state ? `${state.scan_hz.toFixed(1)} Гц` : '—'} />
          <Stat
            label="прошивка"
            value={state?.edition ? state.edition.toFixed(2) : '—'}
            hideMobile
          />
        </div>

        <button
          className="icon-btn"
          title="Переключить тему"
          onClick={() => setTheme(theme === 'dark' ? 'light' : 'dark')}
        >
          {theme === 'dark' ? '☀️ Светлая' : '🌙 Тёмная'}
        </button>
        <button
          className="stop-btn header-stop"
          onClick={() => {
            void fetch('/api/cmd/stop', { method: 'POST' })
          }}
        >
          СТОП
        </button>
        {error && <span className="muted error-inline">{error}</span>}
        </div>
      </header>

      {stale && (
        <div className="stale-banner">
          Загружена устаревшая версия интерфейса — команды могут не срабатывать.
          <button onClick={() => window.location.reload()}>Обновить</button>
        </div>
      )}

      <section className="video-row">
        <CameraPanel />
      </section>

      <section className="bottom-row">
        <LidarView />
        <Drive />

      </section>

      <section className="panel-row">
        <ArmPanel />
        <PeripheryPanel />
      </section>
    </div>
  )
}

function Stat({
  label,
  value,
  low,
  hideMobile,
}: {
  label: string
  value: string
  low?: boolean
  hideMobile?: boolean
}) {
  return (
    <div className={hideMobile ? 'chip-stat hide-mobile' : 'chip-stat'}>
      <span className="k">{label}</span>
      <span className={low ? 'v low' : 'v'}>{value}</span>
    </div>
  )
}
