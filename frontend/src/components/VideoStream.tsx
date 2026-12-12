import { useEffect, useRef, useState } from 'react'
import { connectWhep, type WhepHandle } from '../lib/whep'

interface Props {
  stream: 'rgb' | 'depth'
  title: string
  hint?: string
}

export default function VideoStream({ stream, title, hint }: Props) {
  const videoRef = useRef<HTMLVideoElement | null>(null)
  const [state, setState] = useState<string>('подключение…')
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let handle: WhepHandle | null = null
    let cancelled = false

    async function start() {
      const video = videoRef.current
      if (!video) return
      try {
        handle = await connectWhep(stream, video, setState)
        if (cancelled) handle.close()
      } catch (err) {
        setError(err instanceof Error ? err.message : String(err))
        setState('ошибка')
      }
    }

    start()
    return () => {
      cancelled = true
      handle?.close()
    }
  }, [stream])

  return (
    <div className="stream">
      <div className="stream-head">
        <span>{title}</span>
        <span className={state === 'connected' ? 'tag ok' : 'tag'}>{state}</span>
      </div>
      <video ref={videoRef} autoPlay playsInline muted />
      {error && <div className="stream-error">{error}</div>}
      {hint && <div className="stream-hint">{hint}</div>}
    </div>
  )
}
