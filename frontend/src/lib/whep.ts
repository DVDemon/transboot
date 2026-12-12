/** WHEP-клиент к MediaMTX: одно кодирование на поток, сколько угодно зрителей. */

export interface WhepHandle {
  close: () => void
}

export function mediaBase(): string {
  // MediaMTX на том же хосте, что и SPA, но на своём порту
  return `${location.protocol}//${location.hostname}:8889`
}

export async function connectWhep(
  stream: string,
  video: HTMLVideoElement,
  onState: (state: string) => void,
): Promise<WhepHandle> {
  const pc = new RTCPeerConnection()
  let closed = false

  pc.addTransceiver('video', { direction: 'recvonly' })
  pc.ontrack = (event) => {
    video.srcObject = event.streams[0] ?? new MediaStream([event.track])
    void video.play().catch(() => undefined)
  }
  pc.onconnectionstatechange = () => onState(pc.connectionState)
  pc.oniceconnectionstatechange = () => {
    if (pc.iceConnectionState === 'failed') {
      onState('ice: failed')
    } else if (pc.iceConnectionState === 'checking') {
      onState('ice: checking')
    }
  }

  const offer = await pc.createOffer()
  await pc.setLocalDescription(offer)

  const response = await fetch(`${mediaBase()}/${stream}/whep`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/sdp' },
    body: offer.sdp ?? '',
  })
  if (!response.ok) {
    throw new Error(`WHEP ${stream}: HTTP ${response.status}`)
  }
  const answer = await response.text()
  await pc.setRemoteDescription({ type: 'answer', sdp: answer })
  onState(`sdp ok, ${pc.connectionState}`)

  return {
    close: () => {
      if (closed) return
      closed = true
      pc.close()
    },
  }
}
