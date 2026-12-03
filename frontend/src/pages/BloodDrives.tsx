// Phase 2 — Blood drive calendar (RSVP + organiser dashboard).
import { useEffect, useState } from 'react'
import { communityApi, Campaign, CampaignRegistration, formatDate } from '../api'
import { useAuth } from '../auth'
import { StatusBadge } from '../components/Badge'
import EmptyState from '../components/EmptyState'
import LoadError from '../components/LoadError'
import { useLang } from '../i18n'

export default function BloodDrives() {
  const { t } = useLang()
  const { user } = useAuth()
  const [drives, setDrives] = useState<Campaign[]>([])
  const [rsvped, setRsvped] = useState<Record<number, boolean>>({})
  const [regs, setRegs] = useState<Record<number, CampaignRegistration[]>>({})
  const [msg, setMsg] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)

  const load = () => {
    setLoading(true)
    setError('')
    communityApi.listCampaigns({ category: 'blood_drive' })
      .then((drives) => {
        setDrives(drives)
        // Signed-in users: fetch their RSVP state per drive so the button
        // shows "Cancel my RSVP" when they already registered.
        if (user) {
          Promise.all(
            drives.map((d) =>
              communityApi.myCampaignRegistration(d.id)
                .then((m) => setRsvped((p) => ({ ...p, [d.id]: m.registered })))
                .catch(() => {})
            )
          ).catch(() => {})
        }
      })
      .catch((e) => setError(e instanceof Error ? e.message : t('phase2.common.loadFailed')))
      .finally(() => setLoading(false))
  }
  useEffect(() => { load() }, [])

  // Check RSVP state by trying to read each drive's registrations is
  // organiser-only, so we track RSVP locally after the user acts. On load
  // we leave RSVP unknown (button shows "RSVP") — the API refuses a second
  // RSVP with a clear error, so double-registration is impossible.
  const rsvp = async (id: number) => {
    try {
      await communityApi.registerCampaign(id)
      setRsvped((p) => ({ ...p, [id]: true }))
      setMsg(t('phase2.drives.rsvped'))
    } catch (err) {
      setError(err instanceof Error ? err.message : t('phase2.common.loadFailed'))
    }
  }
  const cancelRsvp = async (id: number) => {
    try {
      await communityApi.unregisterCampaign(id)
      setRsvped((p) => ({ ...p, [id]: false }))
      setMsg(t('phase2.drives.rsvpCancelled'))
    } catch (err) {
      setError(err instanceof Error ? err.message : t('phase2.common.loadFailed'))
    }
  }
  const loadRegs = async (id: number) => {
    try {
      const r = await communityApi.campaignRegistrations(id)
      setRegs((p) => ({ ...p, [id]: r }))
    } catch (err) {
      setError(err instanceof Error ? err.message : t('phase2.common.loadFailed'))
    }
  }
  const close = async (id: number) => {
    try {
      await communityApi.closeCampaign(id)
      setMsg(t('phase2.drives.closed'))
      load()
    } catch (err) {
      setError(err instanceof Error ? err.message : t('phase2.common.loadFailed'))
    }
  }

  return (
    <div>
      <h1 className="page-title mb-2">{t('phase2.drives.title')}</h1>
      <p className="text-sm text-gray-600 mb-4">{t('phase2.drives.sub')}</p>
      {msg && <div className="alert alert-success mb-3">{msg}</div>}
      {error && <div className="mb-3"><LoadError message={error} onRetry={load} /></div>}

      {loading ? (
        <div className="space-y-2" role="status" aria-label={t('common.loading')}><div className="skeleton h-16" /><div className="skeleton h-16" /></div>
      ) : drives.length === 0 ? (
        <EmptyState title={t('phase2.drives.empty')} />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {drives.map((d) => {
            // Organiser dashboard: the campaign's org user or an admin
            // (the backend allows both).
            const isOrganiser = user && (user.is_admin || (d.org_id != null && user.id === d.org_id))
            const registered = rsvped[d.id] === true
            return (
              <div key={d.id} className="card">
                <div className="flex gap-2 items-center flex-wrap">
                  <span className="font-semibold text-lg text-gray-900">{d.title}</span>
                  <StatusBadge status={d.status || 'active'} />
                </div>
                <p className="text-sm text-gray-600 mt-1">{d.description || ''}</p>
                <p className="text-sm text-gray-500 mt-1">
                  {[d.org_name, d.city].filter(Boolean).join(' · ')}
                </p>
                <p className="text-sm text-gray-500">
                  {d.start_date ? formatDate(d.start_date) : '—'} → {d.end_date ? formatDate(d.end_date) : '—'}
                </p>
                <p className="text-xs text-gray-500 mt-1">
                  {d.volunteers_needed == null
                    ? ''
                    : t('phase2.drives.volunteersNeeded', { count: d.volunteers_needed })}
                </p>
                {user && d.status !== 'closed' && (
                  <div className="flex gap-2 mt-3">
                    {registered ? (
                      <button className="btn btn-outline btn-sm" onClick={() => cancelRsvp(d.id)}>
                        {t('phase2.drives.cancelRsvp')}
                      </button>
                    ) : (
                      <button className="btn btn-primary btn-sm" onClick={() => rsvp(d.id)}>
                        {t('phase2.drives.rsvp')}
                      </button>
                    )}
                  </div>
                )}
                {!user && <p className="text-sm text-gray-500 mt-3">{t('phase2.drives.signInToRsvp')}</p>}
                {isOrganiser && (
                  <div className="mt-4 border-t pt-3">
                    <h3 className="font-semibold text-sm mb-2">{t('phase2.drives.organiserTitle')}</h3>
                    <div className="flex gap-2 flex-wrap mb-2">
                      <button className="btn btn-outline btn-sm" onClick={() => loadRegs(d.id)}>
                        {t('phase2.drives.registrations')}
                      </button>
                      {d.status !== 'closed' && (
                        <button className="btn btn-outline btn-sm" onClick={() => close(d.id)}>
                          {t('phase2.drives.close')}
                        </button>
                      )}
                    </div>
                    {regs[d.id] && regs[d.id].length === 0 && (
                      <p className="text-sm text-gray-500">{t('phase2.drives.empty')}</p>
                    )}
                    {regs[d.id] && regs[d.id].map((r) => (
                      <div key={r.id} className="flex justify-between items-center text-sm py-1">
                        <span>{r.user_name || `#${r.user_id}`}</span>
                        {r.status === 'registered' ? (
                          <button
                            className="btn btn-outline btn-sm"
                            onClick={async () => {
                              await communityApi.confirmRegistration(d.id, r.id)
                              loadRegs(d.id)
                            }}
                          >
                            {t('phase2.drives.confirm')}
                          </button>
                        ) : (
                          <span className="text-green-700 font-semibold">{t('phase2.drives.confirmed')}</span>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}
