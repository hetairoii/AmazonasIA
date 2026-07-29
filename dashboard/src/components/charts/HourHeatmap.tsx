import { Fragment, useMemo, useState } from 'react'
import type { TimeseriesPoint } from '../../lib/types'
import { ChartCard, ChartSkeleton, EmptyState } from '../ChartCard'

const HOURS = Array.from({ length: 24 }, (_, i) => i)
const SEQ_STEPS = ['var(--seq-100)', 'var(--seq-250)', 'var(--seq-400)', 'var(--seq-550)', 'var(--seq-700)']

function colorFor(value: number, max: number): string {
  if (max <= 0 || value <= 0) return 'var(--gridline)'
  const ratio = value / max
  const idx = Math.min(SEQ_STEPS.length - 1, Math.floor(ratio * SEQ_STEPS.length))
  return SEQ_STEPS[idx]
}

export function HourHeatmap({ data, loading }: { data?: TimeseriesPoint[]; loading: boolean }) {
  const [hover, setHover] = useState<{ date: string; hour: number; total: number } | null>(null)

  const { dates, grid, max } = useMemo(() => {
    const map = new Map<string, number[]>()
    let maxVal = 0
    for (const point of data ?? []) {
      const [date, hourStr] = point.bucket.split(' ')
      const hour = Number(hourStr.slice(0, 2))
      if (!map.has(date)) map.set(date, Array(24).fill(0))
      map.get(date)![hour] = point.total
      maxVal = Math.max(maxVal, point.total)
    }
    const sortedDates = [...map.keys()].sort()
    return { dates: sortedDates, grid: map, max: maxVal }
  }, [data])

  return (
    <ChartCard
      title="Mapa de calor: día × hora"
      subtitle="Intensidad de visitas"
      className="col-span-full"
    >
      {loading ? (
        <ChartSkeleton />
      ) : dates.length === 0 ? (
        <EmptyState message="Sin datos para este rango" />
      ) : (
        <div className="overflow-x-auto">
          <div className="inline-block min-w-full">
            <div
              className="grid gap-[2px]"
              style={{ gridTemplateColumns: `56px repeat(24, minmax(18px, 1fr))` }}
            >
              <div />
              {HOURS.map((h) => (
                <div key={h} className="text-center text-[10px] text-[var(--text-muted)]">
                  {h % 3 === 0 ? h : ''}
                </div>
              ))}
              {dates.map((date) => (
                <Fragment key={date}>
                  <div className="pr-2 text-right text-xs text-[var(--text-secondary)]">
                    {date.slice(5)}
                  </div>
                  {HOURS.map((h) => {
                    const val = grid.get(date)?.[h] ?? 0
                    return (
                      <div
                        key={`${date}-${h}`}
                        onMouseEnter={() => setHover({ date, hour: h, total: val })}
                        onMouseLeave={() => setHover(null)}
                        className="aspect-square rounded-[2px] ring-1 ring-[var(--surface-1)]"
                        style={{ background: colorFor(val, max) }}
                      />
                    )
                  })}
                </Fragment>
              ))}
            </div>
            <div className="mt-3 h-6 text-xs text-[var(--text-secondary)]">
              {hover
                ? `${hover.date} · ${String(hover.hour).padStart(2, '0')}:00 — ${hover.total} visita${hover.total === 1 ? '' : 's'}`
                : 'Pasa el cursor sobre una celda para ver el detalle'}
            </div>
          </div>
        </div>
      )}
    </ChartCard>
  )
}
