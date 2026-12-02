import { useEffect, useState } from 'react'
import { adminApi } from '../api'
import { useAuth } from '../auth'
import EmptyState from '../components/EmptyState'

function JsonList({ title, items, loading }: { title: string; items: unknown[]; loading?: boolean }) {
  return (
    <div className="card mb-4">
      <h2 className="font-semibold mb-2">{title}{loading ? '' : ` (${items.length})`}</h2>
      {loading ? (
        <div className="space-y-2" role="status" aria-label="Loading"><div className="skeleton h-16" /><div className="skeleton h-16" /><div className="skeleton h-16" /></div>
      ) : items.length === 0 ? (
        <p className="text-sm text-gray-500">Nothing here.</p>
      ) : (
        <div className="space-y-2 max-h-96 overflow-auto">
          {items.map((it, i) => (
            <pre key={i} className="text-xs bg-gray-50 border border-gray-200 p-3 rounded-lg overflow-auto">{JSON.stringify(it, null, 2)}</pre>
          ))}
        </div>
      )}
    </div>
  )
}

export default function ModerationDashboard() {
  const { user, loading: authLoading } = useAuth()
  const [reports, setReports] = useState<unknown[]>([])
  const [verifications, setVerifications] = useState<unknown[]>([])
  const [audit, setAudit] = useState<unknown[]>([])
  const [users, setUsers] = useState<unknown[]>([])
  const [error, setError] = useState('')
  const [msg, setMsg] = useState('')
  const [search, setSearch] = useState('')
  const [loading, setLoading] = useState(true)
  const [searched, setSearched] = useState(false)

  const load = async () => {
    setLoading(true)
    try {
      setReports(await adminApi.reports())
      setVerifications(await adminApi.verifications({}))
      setAudit(await adminApi.auditLog())
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load moderation data')
    } finally {
      setLoading(false)
    }
  }
  useEffect(() => { load() }, [])

  const searchUsers = async () => {
    try {
      setUsers(await adminApi.users(search ? { search } : {}))
    } catch (err) {
      setError(err instanceof Error ? err.message : 'User search failed')
    } finally {
      setSearched(true)
    }
  }

  const allowed = user && (user.role === 'admin' || user.role === 'moderator' || user.is_admin)
  if (authLoading) return <div className="space-y-2" role="status" aria-label="Loading"><div className="skeleton h-16" /><div className="skeleton h-16" /><div className="skeleton h-16" /></div>
  if (!user) return <p className="text-sm text-gray-600">Please <a href="/login">log in</a>.</p>
  if (!allowed) return <EmptyState title="Admin or moderator only" body="This dashboard is for admins and moderators." />

  const resolveReport = async (id: number, action: string) => {
    try {
      await adminApi.resolveReport(id, { action })
      setMsg(`Report resolved: ${action}`)
      load()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to resolve report')
    }
  }

  const suspend = async (id: number) => {
    try {
      await adminApi.suspendUser(id)
      setMsg(`User ${id} suspended.`)
      searchUsers()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to suspend user')
    }
  }

  return (
    <div>
      <h1 className="page-title mb-4">Moderation Dashboard</h1>
      {error && <div className="alert alert-error mb-3">{error}</div>}
      {msg && <div className="alert alert-success mb-3">{msg}</div>}

      <div className="card mb-4">
        <h2 className="font-semibold mb-2">Community reports</h2>
        {loading ? <div className="space-y-2" role="status" aria-label="Loading"><div className="skeleton h-16" /><div className="skeleton h-16" /><div className="skeleton h-16" /></div> : reports.length === 0 ? <p className="text-sm text-gray-500">No open reports.</p> : (
          <div className="space-y-2">
            {reports.map((r: unknown, i: number) => {
              const rep = r as { id: number; reason?: string; status?: string; details?: string }
              return (
                <div key={i} className="border border-gray-200 rounded-lg p-3 text-sm flex justify-between gap-2 flex-wrap">
                  <span>Report #{rep.id} — {rep.reason || ''} ({rep.status || 'open'}) {rep.details ? `· ${rep.details}` : ''}</span>
                  <span className="flex gap-1">
                    <button className="btn btn-outline btn-sm" onClick={() => resolveReport(rep.id, 'dismiss_report')}>Dismiss</button>
                    <button className="btn btn-outline btn-sm" onClick={() => resolveReport(rep.id, 'remove_post')}>Remove post</button>
                    <button className="btn btn-outline btn-sm" onClick={() => resolveReport(rep.id, 'warn_user')}>Warn user</button>
                  </span>
                </div>
              )
            })}
          </div>
        )}
      </div>

      <JsonList title="Pending verifications" items={verifications} loading={loading} />
      <JsonList title="Audit log" items={audit} loading={loading} />

      <div className="card">
        <h2 className="font-semibold mb-2">Users — suspend</h2>
        <div className="flex gap-2 mb-3">
          <input className="input" placeholder="Search by name or email" value={search} onChange={(e) => setSearch(e.target.value)} />
          <button className="btn btn-outline" onClick={searchUsers}>Search</button>
        </div>
        {users.length === 0 ? (
          <p className="text-sm text-gray-500">{searched ? 'No users matched that search.' : 'Search for a user to manage them.'}</p>
        ) : (
          <div className="space-y-2">
            {users.map((u: unknown, i: number) => {
              const usr = u as { id: number; name: string; email: string; role: string; is_active?: boolean }
              return (
                <div key={i} className="border border-gray-200 rounded-lg p-3 text-sm flex justify-between gap-2 flex-wrap">
                  <span>{usr.name} — {usr.email} ({usr.role}){usr.is_active === false ? ' · suspended' : ''}</span>
                  <button className="btn btn-outline btn-sm" onClick={() => suspend(usr.id)}>Suspend</button>
                </div>
              )
            })}
          </div>
        )}
      </div>
    </div>
  )
}
