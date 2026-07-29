import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { AGE_RANGES } from '../../lib/types'
import type { BreakdownItem } from '../../lib/types'
import { ChartCard, ChartSkeleton, EmptyState } from '../ChartCard'

const ORDER = [...AGE_RANGES, 'Desconocido']

export function AgeBarChart({ data, loading }: { data?: BreakdownItem[]; loading: boolean }) {
  const byKey = new Map((data ?? []).map((d) => [d.key ?? 'Desconocido', d.count]))
  const rows = ORDER.filter((k) => byKey.has(k)).map((k) => ({
    range: k,
    count: byKey.get(k) ?? 0,
  }))
  const total = rows.reduce((acc, r) => acc + r.count, 0)

  return (
    <ChartCard title="Distribución por rango de edad" subtitle={`${total.toLocaleString('es')} visitas`}>
      {loading ? (
        <ChartSkeleton />
      ) : rows.length === 0 ? (
        <EmptyState message="Sin datos para este rango" />
      ) : (
        <ResponsiveContainer width="100%" height={240}>
          <BarChart data={rows} layout="vertical" margin={{ left: 8, right: 16 }}>
            <CartesianGrid horizontal={false} stroke="var(--gridline)" />
            <XAxis
              type="number"
              tick={{ fill: 'var(--text-muted)', fontSize: 12 }}
              axisLine={{ stroke: 'var(--baseline)' }}
              tickLine={false}
            />
            <YAxis
              type="category"
              dataKey="range"
              width={64}
              tick={{ fill: 'var(--text-secondary)', fontSize: 12 }}
              axisLine={{ stroke: 'var(--baseline)' }}
              tickLine={false}
            />
            <Tooltip
              cursor={{ fill: 'var(--gridline)', opacity: 0.4 }}
              contentStyle={{
                background: 'var(--surface-1)',
                border: '1px solid var(--border)',
                borderRadius: 8,
                fontSize: 13,
                color: 'var(--text-primary)',
              }}
              formatter={(value) => [Number(value).toLocaleString('es'), 'Visitas']}
            />
            <Bar dataKey="count" radius={[0, 4, 4, 0]} maxBarSize={22}>
              {rows.map((r) => (
                <Cell
                  key={r.range}
                  fill={r.range === 'Desconocido' ? 'var(--baseline)' : 'var(--series-1)'}
                />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      )}
    </ChartCard>
  )
}
