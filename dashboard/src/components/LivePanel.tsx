import { useLiveStats } from '../hooks/useLiveStats'

export function LivePanel() {
  const { stats, connected } = useLiveStats()
  const cameras = Object.values(stats)

  return (
    <div className="flex flex-col gap-3 rounded-lg border border-[var(--border)] bg-[var(--surface-1)] p-4">
      <div className="flex items-center gap-2">
        <span
          className={
            'h-2 w-2 rounded-full ' + (connected ? 'bg-[var(--good)]' : 'bg-[var(--text-muted)]')
          }
        />
        <h3 className="text-sm font-extrabold text-[var(--text-primary)]">En vivo</h3>
        <span className="brand-label text-[10px] text-[var(--text-muted)]">
          {connected ? 'conectado' : 'reconectando…'}
        </span>
      </div>

      {cameras.length === 0 ? (
        <p className="text-sm text-[var(--text-muted)]">
          Sin cámaras transmitiendo en este momento.
        </p>
      ) : (
        <div className="flex flex-col gap-2">
          {cameras.map((cam) => (
            <div
              key={cam.camera_id}
              className="flex items-center justify-between rounded-lg bg-[var(--page)] px-3 py-2 text-sm"
            >
              <span className="font-medium text-[var(--text-primary)]">
                Cámara {cam.camera_id}
              </span>
              <span className="tabular-nums text-[var(--text-secondary)]">
                {cam.persons_inside ?? 0} dentro · {cam.active_tracks ?? 0} activos
              </span>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
