import { useEffect, useState } from 'react'
import { organApi, OrganConsent, Institution } from '../api'
import { useAuth } from '../auth'
import { StatusBadge } from '../components/Badge'
import PageHeader from '../components/PageHeader'

export default function Organ() {
  const { user, loading: authLoading } = useAuth()
  const [consent, setConsent] = useState<OrganConsent | null>(null)
  const [loadingConsent, setLoadingConsent] = useState(true)
  const [institutions, setInstitutions] = useState<Institution[]>([])
  const [loadingInstitutions, setLoadingInstitutions] = useState(true)
  const [institution, setInstitution] = useState('')
  const [notes, setNotes] = useState('')
  const [error, setError] = useState('')
  const [msg, setMsg] = useState('')

  const load = async () => {
    // GET /api/organ/institutions returns { institutions: [...], note: ... },
    // NOT a bare array (see backend/app/routers/organ.py). The api client
    // now types that shape; the Array.isArray guard stays as a runtime
    // safety net so a shape change can never blank the page again.
    organApi.institutions()
      .then((data) => setInstitutions(
        Array.isArray(data) ? data : data.institutions ?? [],
      ))
      .catch(() => {})
      .finally(() => setLoadingInstitutions(false))
    if (user) {
      setLoadingConsent(true)
      organApi.myConsent().then(setConsent).catch(() => setConsent(null)).finally(() => setLoadingConsent(false))
    }
  }
  useEffect(() => { load() }, [user?.id])

  const register = async (e: React.FormEvent) => {
    e.preventDefault()
    try {
      const c = await organApi.registerInterest({ consent_status: 'registered', institution: institution || undefined, notes: notes || undefined })
      setConsent(c)
      setMsg('Thank you — your interest in organ donation is registered. This is a referral only; the institution will contact you about the formal process.')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Registration failed')
    }
  }

  const withdraw = async () => {
    try {
      const c = await organApi.withdraw()
      setConsent(c)
      setMsg('Your consent has been withdrawn.')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Withdraw failed')
    }
  }

  return (
    <div>
      <PageHeader
        title="Organ Donation"
        sub="LifeLink AI only records your interest and refers you to an authorized transplant institution. It does not match donors and recipients — matching is done only by authorized institutions."
      />
      {error && <div className="alert alert-error mb-3">{error}</div>}
      {msg && <div className="alert alert-success mb-3">{msg}</div>}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="card">
          <h2 className="font-semibold mb-2">Your consent status</h2>
          {consent ? (
            <div className="text-sm space-y-1">
              <p>Status: <StatusBadge status={consent.consent_status} /></p>
              {consent.referred_institution && <p>Referred institution: {consent.referred_institution}</p>}
              {consent.consent_recorded_at && <p className="text-gray-500">Recorded: {consent.consent_recorded_at}</p>}
              {consent.consent_status !== 'withdrawn' && user && (
                <button className="btn btn-outline mt-3" onClick={withdraw}>Withdraw consent</button>
              )}
            </div>
          ) : authLoading || (user && loadingConsent) ? (
            <div className="space-y-2" role="status" aria-label="Loading"><div className="skeleton h-16" /><div className="skeleton h-16" /><div className="skeleton h-16" /></div>
          ) : (
            <p className="text-sm text-gray-500">{user ? 'No consent record yet.' : 'Log in to register your interest.'}</p>
          )}
          {user && !loadingConsent && (!consent || consent.consent_status === 'withdrawn') && (
            <form onSubmit={register} className="mt-4 flex flex-col gap-3">
              <div>
                <label className="label">Preferred institution (optional)</label>
                <select className="input" value={institution} onChange={(e) => setInstitution(e.target.value)}>
                  <option value="">No preference</option>
                  {institutions.map((inst, i) => <option key={i} value={inst.name}>{inst.name}</option>)}
                </select>
              </div>
              <div><label className="label">Notes (optional)</label><textarea className="input" rows={2} value={notes} onChange={(e) => setNotes(e.target.value)} /></div>
              <button className="btn btn-primary">Register my interest</button>
            </form>
          )}
        </div>
        <div className="card">
          <h2 className="font-semibold mb-2">Authorized referral institutions</h2>
          {loadingInstitutions ? (
            <div className="space-y-2" role="status" aria-label="Loading"><div className="skeleton h-16" /><div className="skeleton h-16" /><div className="skeleton h-16" /></div>
          ) : institutions.length === 0 ? (
            <p className="text-sm text-gray-500">No institutions listed yet.</p>
          ) : (
            <ul className="space-y-2 text-sm">
              {institutions.map((inst, i) => (
                <li key={i} className="border border-gray-200 rounded-lg p-3">
                  <span className="font-semibold">{inst.name}</span>
                  {inst.city && <span className="text-gray-500"> · {inst.city}</span>}
                  {inst.note && <span className="text-gray-500 block">{inst.note}</span>}
                  {inst.contact && <span className="text-gray-500 block">{inst.contact}</span>}
                </li>
              ))}
            </ul>
          )}
          <p className="text-xs text-gray-500 mt-3">Referral information only. Contact the institution directly for the formal consent and matching process.</p>
        </div>
      </div>
    </div>
  )
}
