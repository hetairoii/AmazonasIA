import { useState } from 'react'
import { PRESETS, rangeForPreset, type PresetKey } from '../lib/dateRange'
import { AGE_RANGES, GENDERS, type Filters } from '../lib/types'
import { useCameras } from '../hooks/useReports'

function Chip({
  active,
  onClick,
  children,
}: {
  active: boolean
  onClick: () => void
  children: React.ReactNode
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={
        'brand-label rounded-md border px-3 py-1.5 text-xs transition-colors ' +
        (active
          ? 'border-[var(--brand-primary)] bg-[var(--brand-primary)] text-[var(--brand-primary-text)]'
          : 'border-[var(--border)] bg-transparent text-[var(--text-secondary)] hover:border-[var(--brand-primary)] hover:text-[var(--brand-primary)]')
      }
    >
      {children}
    </button>
  )
}

export function FilterBar({
  filters,
  onChange,
}: {
  filters: Filters
  onChange: (next: Filters) => void
}) {
  const [preset, setPreset] = useState<PresetKey>('today')
  const { data: cameras } = useCameras()

  function applyPreset(key: PresetKey) {
    setPreset(key)
    if (key === 'custom') return
    const { from, to } = rangeForPreset(key)
    onChange({ ...filters, date_from: from, date_to: to })
  }

  function toggleGender(g: string) {
    const has = filters.gender.includes(g)
    onChange({
      ...filters,
      gender: has ? filters.gender.filter((x) => x !== g) : [...filters.gender, g],
    })
  }

  function toggleAge(a: string) {
    const has = filters.age_range.includes(a)
    onChange({
      ...filters,
      age_range: has ? filters.age_range.filter((x) => x !== a) : [...filters.age_range, a],
    })
  }

  return (
    <div className="flex flex-col gap-4 rounded-lg border border-[var(--border)] bg-[var(--surface-1)] p-4">
      <div className="flex flex-wrap items-center gap-2">
        {PRESETS.map((p) => (
          <Chip key={p.key} active={preset === p.key} onClick={() => applyPreset(p.key)}>
            {p.label}
          </Chip>
        ))}
        {preset === 'custom' && (
          <div className="flex items-center gap-2 text-sm text-[var(--text-secondary)]">
            <input
              type="date"
              value={filters.date_from}
              max={filters.date_to}
              onChange={(e) => onChange({ ...filters, date_from: e.target.value })}
              className="rounded-md border border-[var(--border)] bg-transparent px-2 py-1"
            />
            <span>a</span>
            <input
              type="date"
              value={filters.date_to}
              min={filters.date_from}
              onChange={(e) => onChange({ ...filters, date_to: e.target.value })}
              className="rounded-md border border-[var(--border)] bg-transparent px-2 py-1"
            />
          </div>
        )}

        <div className="ml-auto flex items-center gap-2">
          <select
            value={filters.camera_id ?? ''}
            onChange={(e) =>
              onChange({ ...filters, camera_id: e.target.value || undefined })
            }
            className="rounded-md border border-[var(--border)] bg-transparent px-2 py-1.5 text-sm text-[var(--text-secondary)]"
          >
            <option value="">Todas las cámaras</option>
            {cameras?.map((c) => (
              <option key={c.camera_id} value={c.camera_id}>
                {c.label ?? `Cámara ${c.camera_id}`}
              </option>
            ))}
          </select>
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-4">
        <div className="flex items-center gap-1.5">
          <span className="brand-label mr-1 text-[10px] text-[var(--text-muted)]">Género:</span>
          {GENDERS.map((g) => (
            <Chip key={g} active={filters.gender.includes(g)} onClick={() => toggleGender(g)}>
              {g}
            </Chip>
          ))}
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          <span className="brand-label mr-1 text-[10px] text-[var(--text-muted)]">Edad:</span>
          {AGE_RANGES.map((a) => (
            <Chip key={a} active={filters.age_range.includes(a)} onClick={() => toggleAge(a)}>
              {a}
            </Chip>
          ))}
        </div>

        <label className="ml-auto flex items-center gap-2 text-sm text-[var(--text-secondary)]">
          <input
            type="checkbox"
            checked={filters.include_unknown}
            onChange={(e) => onChange({ ...filters, include_unknown: e.target.checked })}
          />
          Incluir sin clasificar
        </label>

        <label className="flex items-center gap-2 text-sm text-[var(--text-secondary)]">
          Permanencia mín. (min):
          <input
            type="number"
            min={0}
            value={Math.round(filters.min_dwell / 60)}
            onChange={(e) =>
              onChange({ ...filters, min_dwell: Math.max(0, Number(e.target.value)) * 60 })
            }
            className="w-16 rounded-md border border-[var(--border)] bg-transparent px-2 py-1"
          />
        </label>
      </div>
    </div>
  )
}
