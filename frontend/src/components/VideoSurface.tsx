import { useEffect, useRef, useState } from 'react'
import { connectWhep, type WhepHandle } from '../lib/whep'

interface Props {
  stream: 'rgb' | 'depth'
  onStateChange?: (state: string) => void
}

/**
 * Один WebRTC-поток без «обвязки» панели: только <video> и сообщение об ошибке.
 * Показывается ровно один поток за раз (переключение вкладками) — это и CPU
 * экономит, и снимает проблему декодирования двух H.264 одновременно.
 */
export default function VideoSurface({ stream, onStateChange }: Props) {
  const videoRef = useRef<HTMLVideoElement | null>(null)
  const [state, setState] = useState('подключение…')
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    onStateChange?.(state)
  }, [state, onStateChange])

  useEffect(() => {
    let cancelled = false
    let handle: WhepHandle | null = null
    let attempt = 0

    async function start() {
      const video = videoRef.current
      if (!video) return
      try {
        handle = await connectWhep(stream, video, setState)
        if (cancelled) {
          handle.close()
          return
        }
        window.setTimeout(() => {
          if (cancelled || attempt >= 3) return
          if (video.videoWidth === 0) {
            attempt += 1
            handle?.close()
            setState('переподключение…')
            void start()
          }
        }, 6000)
      } catch (err) {
        setError(err instanceof Error ? err.message : String(err))
        setState('ошибка')
        if (attempt < 3) {
          attempt += 1
          window.setTimeout(() => void start(), 2500)
        }
      }
    }

    start()
    return () => {
      cancelled = true
      handle?.close()
    }
  }, [stream])

  return (
    <>
      <video ref={videoRef} autoPlay playsInline muted />
      {error && <div className="stream-error">{error}</div>}
    </>
  )
}
