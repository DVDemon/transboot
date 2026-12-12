export interface RobotSnapshot {
  ts: number
  battery: {
    voltage: number | null
    percent: number | null
    low: boolean
    estimate?: boolean
  }
  edition: number | null
  pose: { x: number; y: number; yaw: number }
  vel: { linear: number; angular: number }
  imu: Record<string, number>
  scan_hz: number
  scan_age: number | null
  counters: Record<string, number>
  rosbridge_connected: boolean
}

async function getJson<T>(path: string): Promise<T> {
  const res = await fetch(path)
  if (!res.ok) {
    throw new Error(`${path}: HTTP ${res.status}`)
  }
  return (await res.json()) as T
}

export const api = {
  health: () => getJson<Record<string, unknown>>('/api/health'),
  state: () => getJson<RobotSnapshot>('/api/state'),
}

export function formatVoltage(voltage: number | null): string {
  return voltage === null ? '—' : `${voltage.toFixed(2)} В`
}
