import { useEffect, useState } from 'react'
import { rangeForPreset } from './lib/dateRange'
import type { Filters } from './lib/types'
import {
  useBreakdown,
  useGenderAgeMatrix,
  useSummary,
  useTimeseries,
} from './hooks/useReports'
import { FilterBar } from './components/FilterBar'
import { KpiRow } from './components/KpiRow'
import { GenderDonut } from './components/charts/GenderDonut'
import { AgeBarChart } from './components/charts/AgeBarChart'
import { VisitsOverTimeChart } from './components/charts/VisitsOverTimeChart'
import { HourHeatmap } from './components/charts/HourHeatmap'
import { VisitsTable } from './components/VisitsTable'
import { LivePanel } from './components/LivePanel'

type Theme = 'light' | 'dark' | null

function useTheme() {
  const [theme, setTheme] = useState<Theme>(
    (localStorage.getItem('theme') as Theme) ?? null,
  )
  // Cuando theme es null ("Auto"), el CSS resuelve claro/oscuro via
  // prefers-color-scheme -- pero elementos no-CSS (como el logo, que
  // necesita una imagen distinta por modo) necesitan saber el resultado
  // resuelto, no solo la seleccion explicita del usuario.
  const [systemPrefersDark, setSystemPrefersDark] = useState(
    () => window.matchMedia('(prefers-color-scheme: dark)').matches,
  )

  useEffect(() => {
    if (theme) {
      document.documentElement.setAttribute('data-theme', theme)
      localStorage.setItem('theme', theme)
    } else {
      document.documentElement.removeAttribute('data-theme')
      localStorage.removeItem('theme')
    }
  }, [theme])

  useEffect(() => {
    const mq = window.matchMedia('(prefers-color-scheme: dark)')
    const onChange = (e: MediaQueryListEvent) => setSystemPrefersDark(e.matches)
    mq.addEventListener('change', onChange)
    return () => mq.removeEventListener('change', onChange)
  }, [])

  const effectiveTheme: 'light' | 'dark' = theme ?? (systemPrefersDark ? 'dark' : 'light')

  return { theme, setTheme, effectiveTheme }
}

function initialFilters(): Filters {
  const { from, to } = rangeForPreset('today')
  return {
    date_from: from,
    date_to: to,
    gender: [],
    age_range: [],
    include_unknown: true,
    min_dwell: 0,
  }
}

function App() {
  const { theme, setTheme, effectiveTheme } = useTheme()
  const [filters, setFilters] = useState<Filters>(initialFilters)

  const isMultiDay = filters.date_from !== filters.date_to
  const granularity = isMultiDay ? 'day' : 'hour'

  const summary = useSummary(filters)
  const timeseries = useTimeseries(filters, granularity)
  const genderBreakdown = useBreakdown(filters, 'gender')
  const ageBreakdown = useBreakdown(filters, 'age_range')
  const heatmapSeries = useTimeseries(filters, 'hour')
  useGenderAgeMatrix(filters) // precargado para futuras vistas (ej. matriz apilada)

  return (
    <div className="mx-auto flex min-h-screen max-w-[1400px] flex-col gap-5 p-4 sm:p-6">
      <header className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          <img
            src={effectiveTheme === 'dark' ? '/brand/logo_inv.png' : '/brand/logo.png'}
            alt="Amazonas 365"
            className="h-9 w-auto"
          />
          <div className="hidden sm:block">
            <h1 className="text-base font-extrabold text-[var(--text-primary)]">
              Analítica de visitas
            </h1>
            <p className="text-xs text-[var(--text-muted)]">
              Detección de personas por edad y sexo en tiempo real
            </p>
          </div>
        </div>
        <button
          type="button"
          onClick={() => setTheme(theme === 'dark' ? 'light' : theme === 'light' ? null : 'dark')}
          className="brand-label rounded-md border border-[var(--border)] px-3 py-1.5 text-xs text-[var(--text-secondary)] hover:border-[var(--brand-primary)] hover:text-[var(--brand-primary)]"
          title="Cambiar tema"
        >
          {theme === 'dark' ? '🌙 Oscuro' : theme === 'light' ? '☀️ Claro' : '🖥️ Auto'}
        </button>
      </header>

      <FilterBar filters={filters} onChange={setFilters} />

      <KpiRow summary={summary.data} loading={summary.isLoading} />

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <VisitsOverTimeChart
          data={timeseries.data}
          granularity={granularity}
          loading={timeseries.isLoading}
        />
        <GenderDonut data={genderBreakdown.data} loading={genderBreakdown.isLoading} />
        <AgeBarChart data={ageBreakdown.data} loading={ageBreakdown.isLoading} />
        <LivePanel />
        <HourHeatmap data={heatmapSeries.data} loading={heatmapSeries.isLoading} />
        <VisitsTable filters={filters} />
      </div>

      <footer className="py-4 text-center text-xs text-[var(--text-muted)]">
        SERVER-IA Amazonas
      </footer>
    </div>
  )
}

export default App
