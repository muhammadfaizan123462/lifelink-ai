import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { authApi, communityApi, plural, User, Campaign } from '../api'
import { useAuth } from '../auth'
import EmptyState from '../components/EmptyState'
import { StatusBadge } from '../components/Badge'

export default function OrganizationProfile() {
  const { id } = useParams()
  const { user } = useAuth()
  const [org, setOrg] = useState<User | null>(null)
  const [campaigns, setCampaigns] = useState<Campaign[]>([])
  const [msg, setMsg] = useState('')
  const [error, setError] = useState('')
  const [loadingCampaigns, setLoadingCampaigns] = useState(true)

  useEffect(() => {
    if (!id) return
    authApi.publicUser(Number(id)).then(setOrg).catch((e) => setError(e instanceof Error ? e.message : 'Failed to load organization'))
    communityApi.listCampaigns().then((c) => setCampaigns(c.filter((x) => String(x.org_id) === String(id)))).catch(() => {}).finally(() => setLoadingCampaigns(false))
  }, [id])

  const follow = async () => {
    if (!id) return
    try {
      await communityApi.followAuthor(id)
      setMsg('Following this organization.')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Follow failed')
    }
  }

  if (error && !org) return <div className="bg-red-50 text-red-700 text-sm p-3 rounded">{error}</div>
  if (!org) return <p className="text-gray-500">Loading…</p>

  return (
    <div>
      <div className="card mb-4">
        <h1 className="text-2xl font-bold">{org.name}</h1>
        <p className="text-sm text-gray-500">{org.role} · {org.city || ''}</p>
        {org.is_verified && <StatusBadge status="verified" />}
        <div className="mt-3 flex gap-2">
          {user && <button className="btn btn-primary" onClick={follow}>Follow</button>}
          <Link to="/campaigns" className="btn btn-outline">All campaigns</Link>
        </div>
        {msg && <div className="bg-green-50 text-green-700 text-sm p-2 rounded mt-3">{msg}</div>}
        {error && <div className="bg-red-50 text-red-700 text-sm p-2 rounded mt-3">{error}</div>}
      </div>
      <h2 className="text-xl font-bold mb-3">Campaigns</h2>
      {loadingCampaigns ? (
        <p className="text-sm text-gray-500">Loading...</p>
      ) : campaigns.length === 0 ? (
        <EmptyState title="No campaigns" body="This organization has no campaigns listed." />
      ) : (
        <div className="space-y-2">
          {campaigns.map((c) => (
            <Link key={c.id} to={`/campaigns`} className="card block no-underline">
              <span className="font-semibold text-gray-900">{c.title}</span>{' '}
              <StatusBadge status={c.status || 'active'} />
              <p className="text-sm text-gray-500">{c.description || ''}</p>
              <p className="text-xs text-gray-400">{c.city || ''}{c.volunteers_needed == null ? ' · volunteers needed: —' : ` · ${plural(c.volunteers_needed, 'volunteer')} needed`}</p>
            </Link>
          ))}
        </div>
      )}
    </div>
  )
}
