import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { adminApi, AdminStats } from '../api'
import { useAuth } from '../auth'
import StatCard from '../components/StatCard'
import EmptyState from '../components/EmptyState'

export default function Admin() {
  const { user, loading: authLoading } = useAuth()
  const [stats, setStats] = useState<AdminStats | null>(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    if (!user) return
    adminApi.stats().then(setStats).catch((e) => setError(e instanceof Error ? e.message : 'Failed to load stats')).finally(() => setLoading(false))
  }, [user])

  if (authLoading) return <div className="space-y-2" role="status" aria-label="Loading"><div className="skeleton h-16" /><div className="skeleton h-16" /><div className="skeleton h-16" /></div>
  if (!user) return <p className="text-sm text-gray-600">Please <a href="/login">log in</a>.</p>
  if (!(user.role === 'admin' || user.is_admin)) return <EmptyState title="Admin only" body="This page is for administrators." />

  const entries = stats ? Object.entries(stats) : []

  return (
    <div>
      <h1 className="page-title mb-4">Admin</h1>
      {error && <div className="alert alert-error mb-3">{error}</div>}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mb-6">
        {loading ? (
          [0, 1, 2, 3].map((i) => (
            <div key={i} className="card" role="status" aria-label="Loading">
              <div className="skeleton h-4 w-24 mb-2" />
              <div className="skeleton h-9 w-16" />
            </div>
          ))
        ) : entries.length === 0 && !error ? (
          <p className="text-sm text-gray-500">No stats returned by the API.</p>
        ) : (
          entries.map(([k, v]) => (
            <StatCard key={k} label={k.replace(/_/g, ' ')} value={typeof v === 'object' ? JSON.stringify(v) : String(v)} />
          ))
        )}
      </div>
      <div className="card">
        <h2 className="font-semibold mb-2">Admin tools</h2>
        <div className="flex gap-2 flex-wrap">
          <Link to="/admin/moderation" className="btn btn-primary">Moderation dashboard</Link>
          <Link to="/hospitals" className="btn btn-outline">Hospitals</Link>
          <Link to="/community" className="btn btn-outline">Community</Link>
        </div>
      </div>
    </div>
  )
}
