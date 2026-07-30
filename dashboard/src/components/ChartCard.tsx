export function ChartCard({
  title,
  subtitle,
  children,
  className = '',
}: {
  title: string
  subtitle?: string
  children: React.ReactNode
  className?: string
}) {
  return (
    <div
      className={
        'flex flex-col gap-3 rounded-lg border border-[var(--border)] bg-[var(--surface-1)] p-4 ' +
        className
      }
    >
      <div>
        <h3 className="text-sm font-extrabold text-[var(--text-primary)]">{title}</h3>
        {subtitle && <p className="text-xs text-[var(--text-muted)]">{subtitle}</p>}
      </div>
      {children}
    </div>
  )
}

export function EmptyState({ message }: { message: string }) {
  return (
    <div className="flex h-[220px] items-center justify-center text-sm text-[var(--text-muted)]">
      {message}
    </div>
  )
}

export function ChartSkeleton() {
  return <div className="h-[220px] animate-pulse rounded-lg bg-[var(--page)]" />
}
