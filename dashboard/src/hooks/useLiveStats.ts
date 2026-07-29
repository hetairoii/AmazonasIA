import { useEffect, useRef, useState } from 'react'
import { fetchLiveStats, liveStreamUrl } from '../lib/api'
import type { LiveCameraSnapshot, LiveStats } from '../lib/types'

/** Estado en vivo por camara via SSE, con polling de respaldo si el
 * stream falla (proxies/entornos que bloquean EventSource). */
export function useLiveStats() {
  const [stats, setStats] = useState<LiveStats>({})
  const [connected, setConnected] = useState(false)
  const pollRef = useRef<number | null>(null)

  useEffect(() => {
    // Snapshot inicial inmediato (no esperar al primer evento SSE)
    fetchLiveStats().then(setStats).catch(() => {})

    let closed = false
    const es = new EventSource(liveStreamUrl())

    es.onopen = () => setConnected(true)
    es.onmessage = (ev) => {
      try {
        const snap = JSON.parse(ev.data) as LiveCameraSnapshot
        setStats((prev) => ({ ...prev, [snap.camera_id]: snap }))
      } catch {
        // heartbeat u otro payload no-JSON, ignorar
      }
    }
    es.onerror = () => {
      setConnected(false)
      if (closed) return
      // Fallback: polling cada 3s si SSE no esta disponible
      if (pollRef.current == null) {
        pollRef.current = window.setInterval(() => {
          fetchLiveStats().then(setStats).catch(() => {})
        }, 3000)
      }
    }

    return () => {
      closed = true
      es.close()
      if (pollRef.current != null) {
        window.clearInterval(pollRef.current)
        pollRef.current = null
      }
    }
  }, [])

  return { stats, connected }
}
