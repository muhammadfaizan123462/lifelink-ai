import { useEffect, useState } from 'react'
import { communityApi, formatDate, plural, Campaign } from '../api'
import { useAuth } from '../auth'
import EmptyState from '../components/EmptyState'
import { StatusBadge } from '../components/Badge'

export default function VolunteerCampaigns() {
  const { user } = useAuth()
  const [campaigns, setCampaigns] = useState<Campaign[]>([])
  const [msg, setMsg] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)

  const load = () => { setLoading(true); communityApi.listCampaigns().then(setCampaigns).catch((e) => setError(e instanceof Error ? e.message : 'Failed to load campaigns')).finally(() => setLoading(false)) }
  useEffect(() => { load() }, [])

  const register = async (id: number) => {
    try {
      await communityApi.registerCampaign(id)
      setMsg('Registered as a volunteer for this campaign.')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Registration failed')
    }
  }

  return (
    <div>
      <h1 className="page-title mb-4">Volunteer Campaigns</h1>
      {msg && <div className="alert alert-success mb-3">{msg}</div>}
      {error && <div className="alert alert-error mb-3">{error}</div>}
      {loading ? (
        <div className="space-y-2" role="status" aria-label="Loading"><div className="skeleton h-16" /><div className="skeleton h-16" /><div className="skeleton h-16" /></div>
      ) : campaigns.length === 0 ? (
        <EmptyState title="No campaigns" body="Volunteer campaigns will appear here." />
      ) : (
        <div className="space-y-3">
          {campaigns.map((c) => (
            <div key={c.id} className="card">
              <div className="flex gap-2 items-center flex-wrap">
                <span className="font-semibold text-lg tracking-tight text-gray-900">{c.title}</span>
                <StatusBadge status={c.status || 'active'} />
              </div>
              <p className="text-sm text-gray-600 mt-1">{c.description || ''}</p>
              <p className="text-sm text-gray-500 mt-1">
                {c.org_name || ''} · {c.city || ''} · {c.category || ''}
              </p>
              <p className="text-xs text-gray-500">
                {c.start_date ? formatDate(c.start_date) : '—'} → {c.end_date ? formatDate(c.end_date) : '—'}{c.volunteers_needed == null ? ' · volunteers needed: —' : ` · ${plural(c.volunteers_needed, 'volunteer')} needed`}
              </p>
              {user && c.status !== 'closed' && (
                <button className="btn btn-primary mt-3" onClick={() => register(c.id)}>Register as volunteer</button>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
