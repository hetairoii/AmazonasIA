import type { Summary } from '../lib/types'

function formatDwell(seconds: number): string {
  const m = Math.floor(seconds / 60)
  const s = Math.round(seconds % 60)
  if (m === 0) return `${s}s`
  return `${m}m ${s}s`
}

function KpiTile({
  label,
  value,
  sub,
}: {
  label: string
  value: string
  sub?: string
}) {
  return (
    <div className="flex flex-col gap-1 rounded-lg border border-[var(--border)] bg-[var(--surface-1)] px-5 py-4">
      <span className="brand-label text-[11px] text-[var(--text-muted)]">{label}</span>
      <span className="tabular-nums text-3xl font-extrabold text-[var(--text-primary)]">
        {value}
      </span>
      {sub && <span className="text-xs text-[var(--text-secondary)]">{sub}</span>}
    </div>
  )
}

export function KpiRow({ summary, loading }: { summary?: Summary; loading: boolean }) {
  if (loading || !summary) {
    return (
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
        {Array.from({ length: 5 }).map((_, i) => (
          <div
            key={i}
            className="h-[92px] animate-pulse rounded-lg border border-[var(--border)] bg-[var(--surface-1)]"
          />
        ))}
      </div>
    )
  }

  const peakHourLabel =
    summary.peak_hour == null ? '—' : `${String(summary.peak_hour).padStart(2, '0')}:00`

  return (
    <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
      <KpiTile label="Visitas totales" value={summary.total_visits.toLocaleString('es')} />
      <KpiTile label="Personas únicas" value={summary.unique_persons.toLocaleString('es')} />
      <KpiTile
        label="Clasificadas"
        value={`${summary.classified_pct.toFixed(1)}%`}
        sub={`${summary.classified_visits.toLocaleString('es')} de ${summary.total_visits.toLocaleString('es')}`}
      />
      <KpiTile label="Permanencia media" value={formatDwell(summary.avg_dwell_seconds)} />
      <KpiTile label="Hora pico" value={peakHourLabel} />
    </div>
  )
}
