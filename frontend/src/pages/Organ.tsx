import { useEffect, useState } from 'react'
import { organApi, OrganConsent, OrganInfo, Institution } from '../api'
import { useAuth } from '../auth'
import { StatusBadge } from '../components/Badge'
import PageHeader from '../components/PageHeader'

const INTENT_LABELS: Record<string, string> = {
  free: 'Free donation',
  sadqa: 'Sadqa (charity)',
}

export default function Organ() {
  const { user, loading: authLoading } = useAuth()
  const [consent, setConsent] = useState<OrganConsent | null>(null)
  const [loadingConsent, setLoadingConsent] = useState(true)
  const [institutions, setInstitutions] = useState<Institution[]>([])
  const [loadingInstitutions, setLoadingInstitutions] = useState(true)
  const [info, setInfo] = useState<OrganInfo | null>(null)
  const [loadingInfo, setLoadingInfo] = useState(true)
  const [institution, setInstitution] = useState('')
  const [notes, setNotes] = useState('')
  const [donationIntent, setDonationIntent] = useState('free')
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
    organApi.info().then(setInfo).catch(() => setInfo(null)).finally(() => setLoadingInfo(false))
    if (user) {
      setLoadingConsent(true)
      organApi.myConsent().then(setConsent).catch(() => setConsent(null)).finally(() => setLoadingConsent(false))
    }
  }
  useEffect(() => { load() }, [user?.id])

  const register = async (e: React.FormEvent) => {
    e.preventDefault()
    try {
      const c = await organApi.registerInterest({ consent_status: 'registered', donation_intent: donationIntent, institution: institution || undefined, notes: notes || undefined })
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

  // Centres grouped by city, in the order the API returns them.
  const centresByCity: { city: string; centres: OrganInfo['centres'] }[] = []
  if (info) {
    for (const centre of info.centres) {
      const group = centresByCity.find((g) => g.city === centre.city)
      if (group) group.centres.push(centre)
      else centresByCity.push({ city: centre.city, centres: [centre] })
    }
  }
  // Every source shown on this page, deduplicated by URL.
  const allSources = info ? (() => {
    const seen = new Set<string>()
    const out: { label: string; url: string }[] = []
    const add = (list: { label: string; url: string }[] | undefined) => {
      for (const s of list ?? []) {
        if (!seen.has(s.url)) { seen.add(s.url); out.push(s) }
      }
    }
    add(info.law.sources)
    for (const c of info.centres) add(c.sources)
    add(info.abroad.sources)
    add(info.free_donation.sources)
    add(info.deceased.sources)
    return out
  })() : []

  return (
    <div>
      <PageHeader
        title="Organ Donation"
        sub="LifeLink AI only records your interest and refers you to an authorized transplant institution. It does not match donors and recipients — matching is done only by authorized institutions."
      />
      {error && <div className="alert alert-error mb-3">{error}</div>}
      {msg && <div className="alert alert-success mb-3">{msg}</div>}
      <div className="alert alert-info mb-4">
        <strong>No money is ever involved.</strong> Organ donation in Pakistan is voluntary and free by law —
        this app never handles payments for organs. When you register, you choose free donation or sadqa (charity).
      </div>
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="card">
          <h2 className="font-semibold mb-2">Your consent status</h2>
          {consent ? (
            <div className="text-sm space-y-1">
              <p>Status: <StatusBadge status={consent.consent_status} /></p>
              {consent.donation_intent && <p>Donation intent: <strong>{INTENT_LABELS[consent.donation_intent] ?? consent.donation_intent}</strong></p>}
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
                <span className="label">How do you want to donate?</span>
                <div className="flex flex-col gap-2 text-sm">
                  <label className="flex items-start gap-2">
                    <input type="radio" name="donation-intent" value="free" checked={donationIntent === 'free'} onChange={() => setDonationIntent('free')} />
                    <span><strong>Free donation</strong> — I give my organ freely, with no money involved.</span>
                  </label>
                  <label className="flex items-start gap-2">
                    <input type="radio" name="donation-intent" value="sadqa" checked={donationIntent === 'sadqa'} onChange={() => setDonationIntent('sadqa')} />
                    <span><strong>Sadqa (charity)</strong> — I give my organ as charity, with no money involved.</span>
                  </label>
                </div>
              </div>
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

      {/* ---- Verified information (from GET /api/organ/info) ---- */}
      <h2 className="section-title mt-8 mb-4">Organ donation in Pakistan — verified information</h2>
      {loadingInfo ? (
        <div className="space-y-2" role="status" aria-label="Loading"><div className="skeleton h-16" /><div className="skeleton h-16" /><div className="skeleton h-16" /></div>
      ) : !info ? (
        <p className="text-sm text-gray-500">Information could not be loaded. Please try again later.</p>
      ) : (
        <div className="space-y-4">
          <div className="card">
            <h3 className="font-semibold mb-2">{info.law.title}</h3>
            <p className="text-sm text-gray-700">{info.law.summary}</p>
            <ul className="list-disc pl-5 mt-2 space-y-1 text-sm text-gray-700">
              {info.law.points.map((p, i) => <li key={i}>{p}</li>)}
            </ul>
          </div>

          <div className="card">
            <h3 className="font-semibold mb-1">Where transplants are done</h3>
            <p className="text-sm text-gray-500 mb-3">Verified transplant centres, grouped by city. Centre lists change over time — confirm with the hospital before travelling.</p>
            {centresByCity.map((group) => (
              <div key={group.city} className="mb-4 last:mb-0">
                <h4 className="eyebrow mb-2">{group.city}</h4>
                <ul className="space-y-2">
                  {group.centres.map((c) => (
                    <li key={c.name} className="border border-gray-200 rounded-lg p-3 text-sm">
                      <div className="flex gap-2 items-center flex-wrap">
                        <span className="font-semibold">{c.name}</span>
                        {c.organs.map((o) => <span key={o} className="chip">{o}</span>)}
                      </div>
                      <p className="text-gray-600 mt-1">{c.note}</p>
                    </li>
                  ))}
                </ul>
              </div>
            ))}
          </div>

          <div className="card">
            <h3 className="font-semibold mb-2">Organs with no routine programme in Pakistan</h3>
            <p className="text-sm text-gray-700">{info.abroad.summary}</p>
            <ul className="space-y-2 mt-3">
              {info.abroad.organs.map((o) => (
                <li key={o.organ} className="border border-gray-200 rounded-lg p-3 text-sm">
                  <div className="flex gap-2 items-center flex-wrap">
                    <span className="font-semibold capitalize">{o.organ}</span>
                    <StatusBadge status={o.status} />
                    <span className="text-gray-500">Destination: {o.destination}</span>
                  </div>
                  <p className="text-gray-600 mt-1">{o.note}</p>
                </li>
              ))}
            </ul>
            <p className="text-sm text-gray-700 mt-3">{info.abroad.available_in_pakistan}</p>
            <p className="text-sm text-gray-700 mt-2">{info.abroad.visa_note}</p>
            <p className="text-sm text-gray-700 mt-2">{info.abroad.cost_note}</p>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <div className="card">
              <h3 className="font-semibold mb-2">{info.free_donation.title}</h3>
              <p className="text-sm text-gray-700">{info.free_donation.summary}</p>
              <ul className="list-disc pl-5 mt-2 space-y-1 text-sm text-gray-700">
                {info.free_donation.points.map((p, i) => <li key={i}>{p}</li>)}
              </ul>
            </div>
            <div className="card">
              <h3 className="font-semibold mb-2">{info.deceased.title}</h3>
              <p className="text-sm text-gray-700">{info.deceased.summary}</p>
              <ul className="list-disc pl-5 mt-2 space-y-1 text-sm text-gray-700">
                {info.deceased.points.map((p, i) => <li key={i}>{p}</li>)}
              </ul>
            </div>
          </div>

          <div className="card">
            <h3 className="font-semibold mb-2">Sources</h3>
            <p className="text-xs text-gray-500 mb-2">Every fact above comes from one of these sources. Checked 3 Dec 2026.</p>
            <ul className="space-y-1 text-sm">
              {allSources.map((s) => (
                <li key={s.url}>
                  <a href={s.url} target="_blank" rel="noreferrer">{s.label}</a>
                </li>
              ))}
            </ul>
            <p className="text-xs text-gray-500 mt-3">{info.disclaimer}</p>
          </div>
        </div>
      )}
    </div>
  )
}
