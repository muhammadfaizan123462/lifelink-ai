export default function StatCard({ label, value, sub, loading }: { label: string; value: string | number; sub?: string; loading?: boolean }) {
  return (
    <div className="card">
      <div className="text-xs font-semibold uppercase tracking-wider text-gray-500">{label}</div>
      {loading ? (
        // Skeleton matches the loaded card exactly (value + sub line), so
        // nothing shifts when the real number arrives.
        <>
          <div className="skeleton h-9 w-24 mt-1" aria-label="Loading" />
          {sub && <div className="skeleton h-3 w-32 mt-1" aria-hidden="true" />}
        </>
      ) : (
        <div className="text-3xl font-bold tracking-tight text-gray-900 mt-1">{value}</div>
      )}
      {sub && !loading && <div className="text-xs text-gray-500 mt-1">{sub}</div>}
    </div>
  )
}
