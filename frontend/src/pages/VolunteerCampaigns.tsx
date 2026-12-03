import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { communityApi, formatDate, Campaign } from '../api'
import { useAuth } from '../auth'
import EmptyState from '../components/EmptyState'
import LoadError from '../components/LoadError'
import { StatusBadge } from '../components/Badge'
import { useLang } from '../i18n'

export default function VolunteerCampaigns() {
  const { t } = useLang()
  const { user } = useAuth()
  const [campaigns, setCampaigns] = useState<Campaign[]>([])
  const [msg, setMsg] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)

  const load = () => {
    setLoading(true)
    setError('')
    communityApi.listCampaigns()
      .then(setCampaigns)
      .catch((e) => setError(e instanceof Error ? e.message : t('community.campaignsLoadFailed')))
      .finally(() => setLoading(false))
  }
  useEffect(() => { load() }, [])

  const register = async (id: number) => {
    try {
      await communityApi.registerCampaign(id)
      setMsg(t('community.campaignsRegistered'))
    } catch (err) {
      setError(err instanceof Error ? err.message : t('community.campaignsRegisterFailed'))
    }
  }

  const categoryLabel = (c?: string) => {
    if (!c) return ''
    const key = `community.category.${c}`
    const s = t(key)
    return s === key ? c.replace(/_/g, ' ') : s
  }

  return (
    <div>
      <h1 className="page-title mb-4">{t('community.campaignsTitle')}</h1>
      <p className="text-sm mb-4">
        <Link to="/drives">{t('phase2.drives.title')}</Link>
      </p>
      {msg && <div className="alert alert-success mb-3">{msg}</div>}
      {error && <div className="mb-3"><LoadError message={error} onRetry={load} /></div>}
      {loading ? (
        <div className="space-y-2" role="status" aria-label={t('common.loading')}><div className="skeleton h-16" /><div className="skeleton h-16" /><div className="skeleton h-16" /></div>
      ) : campaigns.length === 0 ? (
        <EmptyState title={t('community.campaignsEmptyTitle')} body={t('community.campaignsEmptyBody')} />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {campaigns.map((c) => (
            <div key={c.id} className="card overflow-hidden">
              {/* Clean placeholder block — never a fake photo. */}
              <div
                className="flex items-center justify-center rounded-lg mb-3"
                style={{ height: '9rem', backgroundColor: '#fef2f2' }}
                role="img"
                aria-label={t('community.campaignsImagePlaceholder')}
              >
                <svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="#b91c1c" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                  <path d="M19 14c1.49-1.46 3-3.21 3-5.5A5.5 5.5 0 0 0 16.5 3c-1.76 0-3 .5-4.5 2-1.5-1.5-2.74-2-4.5-2A5.5 5.5 0 0 0 2 8.5c0 2.3 1.5 4.05 3 5.5l7 7Z" />
                  <path d="M12 5 9.04 7.96a2.17 2.17 0 0 0 0 3.08v0c.82.82 2.13.85 3 .07l2.07-1.9" />
                </svg>
              </div>
              <div className="flex gap-2 items-center flex-wrap">
                <span className="font-semibold text-lg tracking-tight text-gray-900">{c.title}</span>
                <StatusBadge status={c.status || 'active'} />
              </div>
              <p className="text-sm text-gray-600 mt-1">{c.description || ''}</p>
              <p className="text-sm text-gray-500 mt-1">
                {[c.org_name, c.city, categoryLabel(c.category)].filter(Boolean).join(' · ')}
              </p>
              <p className="text-xs text-gray-500">
                {c.start_date ? formatDate(c.start_date) : '—'} → {c.end_date ? formatDate(c.end_date) : '—'}
              </p>
              <p className="text-xs text-gray-500 mt-1">
                {c.volunteers_needed == null
                  ? t('community.campaignsVolunteersNeededUnknown')
                  : t('community.campaignsVolunteersNeeded', { count: c.volunteers_needed })}
              </p>
              {/* No progress bar: the Campaign API type carries no
                  registered-volunteer count, so there are no real records
                  to back one. */}
              {user && c.status !== 'closed' && (
                <button className="btn btn-primary mt-3" onClick={() => register(c.id)}>{t('community.campaignsRegister')}</button>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
