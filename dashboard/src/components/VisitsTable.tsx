import { useState } from 'react'
import { exportCsvUrl } from '../lib/api'
import { useVisits } from '../hooks/useReports'
import type { Filters } from '../lib/types'
import { ChartCard, EmptyState } from './ChartCard'

const PAGE_SIZE = 20

function formatDwell(seconds: number): string {
  const m = Math.floor(seconds / 60)
  const s = seconds % 60
  return `${m}m ${s}s`
}

function formatTime(iso: string): string {
  try {
    return new Date(iso).toLocaleString('es', {
      day: '2-digit',
      month: '2-digit',
      hour: '2-digit',
      minute: '2-digit',
    })
  } catch {
    return iso
  }
}

type SortColumn = 'started_at' | 'dwell_seconds' | 'gender' | 'age_range' | 'camera_id'

export function VisitsTable({ filters }: { filters: Filters }) {
  const [offset, setOffset] = useState(0)
  const [orderBy, setOrderBy] = useState<SortColumn>('started_at')
  const [orderDir, setOrderDir] = useState<'asc' | 'desc'>('desc')

  const { data, isLoading } = useVisits(filters, {
    limit: PAGE_SIZE,
    offset,
    orderBy,
    orderDir,
  })

  function sortBy(col: SortColumn) {
    if (orderBy === col) {
      setOrderDir(orderDir === 'asc' ? 'desc' : 'asc')
    } else {
      setOrderBy(col)
      setOrderDir('desc')
    }
    setOffset(0)
  }

  const total = data?.total ?? 0
  const page = Math.floor(offset / PAGE_SIZE) + 1
  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE))

  const columns: { key: SortColumn; label: string }[] = [
    { key: 'started_at', label: 'Fecha/hora' },
    { key: 'camera_id', label: 'Cámara' },
    { key: 'gender', label: 'Género' },
    { key: 'age_range', label: 'Edad' },
    { key: 'dwell_seconds', label: 'Permanencia' },
  ]

  return (
    <ChartCard
      title="Visitas"
      subtitle={`${total.toLocaleString('es')} registros`}
      className="col-span-full"
    >
      <div className="flex items-center justify-end">
        <a
          href={exportCsvUrl(filters)}
          className="brand-label rounded-md border border-[var(--border)] px-3 py-1.5 text-xs text-[var(--text-secondary)] hover:border-[var(--brand-primary)] hover:text-[var(--brand-primary)]"
        >
          Exportar CSV
        </a>
      </div>

      {isLoading ? (
        <div className="h-[300px] animate-pulse rounded-lg bg-[var(--page)]" />
      ) : !data || data.items.length === 0 ? (
        <EmptyState message="Sin visitas para estos filtros" />
      ) : (
        <>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-[var(--border)] text-[var(--text-muted)]">
                  {columns.map((c) => (
                    <th
                      key={c.key}
                      onClick={() => sortBy(c.key)}
                      className="brand-label cursor-pointer select-none whitespace-nowrap py-2 pr-4 text-[10px] font-bold hover:text-[var(--brand-primary)]"
                    >
                      {c.label}
                      {orderBy === c.key && (orderDir === 'asc' ? ' ↑' : ' ↓')}
                    </th>
                  ))}
                  <th className="brand-label py-2 pr-4 text-[10px] font-bold">Origen</th>
                </tr>
              </thead>
              <tbody>
                {data.items.map((v) => (
                  <tr key={v.id} className="border-b border-[var(--border)] last:border-0">
                    <td className="tabular-nums py-2 pr-4 text-[var(--text-secondary)]">
                      {formatTime(v.started_at)}
                    </td>
                    <td className="py-2 pr-4 text-[var(--text-secondary)]">{v.camera_id}</td>
                    <td className="py-2 pr-4 text-[var(--text-secondary)]">{v.gender}</td>
                    <td className="py-2 pr-4 text-[var(--text-secondary)]">{v.age_range}</td>
                    <td className="tabular-nums py-2 pr-4 text-[var(--text-secondary)]">
                      {formatDwell(v.dwell_seconds)}
                    </td>
                    <td className="py-2 pr-4 text-xs text-[var(--text-muted)]">
                      {v.source === 'exit_roi' ? 'Salida' : 'Timeout'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="flex items-center justify-between text-sm text-[var(--text-secondary)]">
            <span>
              Página {page} de {totalPages}
            </span>
            <div className="flex gap-2">
              <button
                type="button"
                disabled={offset === 0}
                onClick={() => setOffset(Math.max(0, offset - PAGE_SIZE))}
                className="brand-label rounded-md border border-[var(--border)] px-3 py-1 text-xs disabled:opacity-40"
              >
                Anterior
              </button>
              <button
                type="button"
                disabled={offset + PAGE_SIZE >= total}
                onClick={() => setOffset(offset + PAGE_SIZE)}
                className="brand-label rounded-md border border-[var(--border)] px-3 py-1 text-xs disabled:opacity-40"
              >
                Siguiente
              </button>
            </div>
          </div>
        </>
      )}
    </ChartCard>
  )
}
