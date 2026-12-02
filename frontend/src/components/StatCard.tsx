export default function StatCard({ label, value, sub, loading }: { label: string; value: string | number; sub?: string; loading?: boolean }) {
  return (
    <div className="card">
      <div className="text-xs font-semibold uppercase tracking-wider text-gray-500">{label}</div>
      {loading ? (
        <div className="skeleton h-9 w-24 mt-2" aria-label="Loading" />
      ) : (
        <div className="text-3xl font-bold tracking-tight text-gray-900 mt-1">{value}</div>
      )}
      {sub && <div className="text-xs text-gray-500 mt-1">{sub}</div>}
    </div>
  )
}
