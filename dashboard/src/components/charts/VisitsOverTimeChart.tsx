import {
  Area,
  AreaChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import type { TimeseriesPoint } from '../../lib/types'
import { ChartCard, ChartSkeleton, EmptyState } from '../ChartCard'

function formatBucket(bucket: string, granularity: 'hour' | 'day'): string {
  if (granularity === 'day') {
    const [, m, d] = bucket.split('-')
    return `${d}/${m}`
  }
  // 'YYYY-MM-DD HH:00' -> 'HH:00'
  return bucket.slice(-5)
}

export function VisitsOverTimeChart({
  data,
  granularity,
  loading,
}: {
  data?: TimeseriesPoint[]
  granularity: 'hour' | 'day'
  loading: boolean
}) {
  const rows = (data ?? []).map((d) => ({
    label: formatBucket(d.bucket, granularity),
    Hombres: d.men,
    Mujeres: d.women,
    'Sin clasificar': Math.max(0, d.total - d.classified),
  }))

  return (
    <ChartCard
      title="Visitas en el tiempo"
      subtitle={granularity === 'day' ? 'Por día' : 'Por hora'}
      className="col-span-full"
    >
      {loading ? (
        <ChartSkeleton />
      ) : rows.length === 0 ? (
        <EmptyState message="Sin datos para este rango" />
      ) : (
        <ResponsiveContainer width="100%" height={260}>
          <AreaChart data={rows} margin={{ left: -16, right: 8 }}>
            <defs>
              <linearGradient id="fillHombres" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor="var(--series-1)" stopOpacity={0.35} />
                <stop offset="100%" stopColor="var(--series-1)" stopOpacity={0.02} />
              </linearGradient>
              <linearGradient id="fillMujeres" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor="var(--series-5)" stopOpacity={0.35} />
                <stop offset="100%" stopColor="var(--series-5)" stopOpacity={0.02} />
              </linearGradient>
              <linearGradient id="fillUnknown" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor="var(--baseline)" stopOpacity={0.35} />
                <stop offset="100%" stopColor="var(--baseline)" stopOpacity={0.02} />
              </linearGradient>
            </defs>
            <CartesianGrid vertical={false} stroke="var(--gridline)" />
            <XAxis
              dataKey="label"
              tick={{ fill: 'var(--text-muted)', fontSize: 12 }}
              axisLine={{ stroke: 'var(--baseline)' }}
              tickLine={false}
              minTickGap={24}
            />
            <YAxis
              tick={{ fill: 'var(--text-muted)', fontSize: 12 }}
              axisLine={{ stroke: 'var(--baseline)' }}
              tickLine={false}
              allowDecimals={false}
            />
            <Tooltip
              contentStyle={{
                background: 'var(--surface-1)',
                border: '1px solid var(--border)',
                borderRadius: 8,
                fontSize: 13,
                color: 'var(--text-primary)',
              }}
            />
            <Legend
              formatter={(value: string) => (
                <span style={{ color: 'var(--text-secondary)', fontSize: 13 }}>{value}</span>
              )}
            />
            <Area
              type="monotone"
              dataKey="Hombres"
              stackId="1"
              stroke="var(--series-1)"
              strokeWidth={2}
              fill="url(#fillHombres)"
            />
            <Area
              type="monotone"
              dataKey="Mujeres"
              stackId="1"
              stroke="var(--series-5)"
              strokeWidth={2}
              fill="url(#fillMujeres)"
            />
            <Area
              type="monotone"
              dataKey="Sin clasificar"
              stackId="1"
              stroke="var(--baseline)"
              strokeWidth={2}
              fill="url(#fillUnknown)"
            />
          </AreaChart>
        </ResponsiveContainer>
      )}
    </ChartCard>
  )
}
