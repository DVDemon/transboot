import { useEffect, useState } from 'react'
import VideoSurface from './VideoSurface'

type Tab = 'rgb' | 'depth'

/**
 * Плеер с двумя вкладками.
 *
 * Мотора поворота камеры здесь больше нет и он отключён в backend
 * (CAMERA_PAN_ENABLED = false): на этом роботе камера физически задевает
 * лидар, сервопривод упирался и грелся. Камеру выставляют руками.
 */
export default function CameraPanel() {
  const [tab, setTab] = useState<Tab>('rgb')
  const [state, setState] = useState('подключение…')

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

      <div className="stream-hint">
        мотор поворота камеры отключён — она выставлена вручную (задевала лидар)
      </div>
    </div>
  )
}
