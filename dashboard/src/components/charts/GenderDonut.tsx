import { Cell, Legend, Pie, PieChart, ResponsiveContainer, Tooltip } from 'recharts'
import type { BreakdownItem } from '../../lib/types'
import { ChartCard, ChartSkeleton, EmptyState } from '../ChartCard'

const COLOR_BY_GENDER: Record<string, string> = {
  Hombre: 'var(--series-1)',
  Mujer: 'var(--series-5)',
  Desconocido: 'var(--baseline)',
}

export function GenderDonut({
  data,
  loading,
}: {
  data?: BreakdownItem[]
  loading: boolean
}) {
  const total = data?.reduce((acc, d) => acc + d.count, 0) ?? 0

  return (
    <ChartCard title="Distribución por género" subtitle={`${total.toLocaleString('es')} visitas`}>
      {loading ? (
        <ChartSkeleton />
      ) : !data || total === 0 ? (
        <EmptyState message="Sin datos para este rango" />
      ) : (
        <ResponsiveContainer width="100%" height={220}>
          <PieChart>
            <Pie
              data={data}
              dataKey="count"
              nameKey="key"
              innerRadius={55}
              outerRadius={85}
              paddingAngle={2}
              stroke="var(--surface-1)"
              strokeWidth={2}
            >
              {data.map((d) => (
                <Cell key={d.key ?? 'desconocido'} fill={COLOR_BY_GENDER[d.key ?? ''] ?? 'var(--baseline)'} />
              ))}
            </Pie>
            <Tooltip
              contentStyle={{
                background: 'var(--surface-1)',
                border: '1px solid var(--border)',
                borderRadius: 8,
                fontSize: 13,
                color: 'var(--text-primary)',
              }}
              formatter={(value, name) => {
                const n = Number(value)
                return [`${n.toLocaleString('es')} (${((n / total) * 100).toFixed(1)}%)`, name]
              }}
            />
            <Legend
              verticalAlign="bottom"
              height={28}
              formatter={(value: string) => (
                <span style={{ color: 'var(--text-secondary)', fontSize: 13 }}>{value}</span>
              )}
            />
          </PieChart>
        </ResponsiveContainer>
      )}
    </ChartCard>
  )
}
