import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { organApi, formatDate, formatDateTime, OrganConsent, OrganInfo, Institution } from '../api'
import { useAuth } from '../auth'
import { StatusBadge } from '../components/Badge'
import LoadError from '../components/LoadError'
import PageHeader from '../components/PageHeader'
import { useLang } from '../i18n'

export default function Organ() {
  const { t } = useLang()
  const { user, loading: authLoading } = useAuth()
  const [consent, setConsent] = useState<OrganConsent | null>(null)
  const [loadingConsent, setLoadingConsent] = useState(true)
  const [institutions, setInstitutions] = useState<Institution[]>([])
  const [loadingInstitutions, setLoadingInstitutions] = useState(true)
  const [institutionsError, setInstitutionsError] = useState('')
  const [info, setInfo] = useState<OrganInfo | null>(null)
  const [loadingInfo, setLoadingInfo] = useState(true)
  const [infoError, setInfoError] = useState('')
  const [institution, setInstitution] = useState('')
  const [notes, setNotes] = useState('')
  const [donationIntent, setDonationIntent] = useState('free')
  const [understood, setUnderstood] = useState(false)
  const [error, setError] = useState('')
  const [msg, setMsg] = useState('')

  const loadInstitutions = async () => {
    setLoadingInstitutions(true)
    setInstitutionsError('')
    organApi.institutions()
      .then((data) => setInstitutions(
        Array.isArray(data) ? data : data.institutions ?? [],
      ))
      .catch((err) => setInstitutionsError(err instanceof Error ? err.message : t('organ.institutionsEmpty')))
      .finally(() => setLoadingInstitutions(false))
  }
  const loadInfo = async () => {
    setLoadingInfo(true)
    setInfoError('')
    organApi.info()
      .then(setInfo)
      .catch((err) => { setInfo(null); setInfoError(err instanceof Error ? err.message : t('organ.infoLoadFailed')) })
      .finally(() => setLoadingInfo(false))
  }
  const load = async () => {
    // GET /api/organ/institutions returns { institutions: [...], note: ... },
    // NOT a bare array (see backend/app/routers/organ.py). The api client
    // now types that shape; the Array.isArray guard stays as a runtime
    // safety net so a shape change can never blank the page again.
    loadInstitutions()
    loadInfo()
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
      setMsg(t('organ.registeredMsg'))
    } catch (err) {
      setError(err instanceof Error ? err.message : t('organ.registerFailed'))
    }
  }

  const withdraw = async () => {
    try {
      const c = await organApi.withdraw()
      setConsent(c)
      setMsg(t('organ.withdrawnMsg'))
    } catch (err) {
      setError(err instanceof Error ? err.message : t('organ.withdrawFailed'))
    }
  }

  const intentLabel = (intent?: string | null) =>
    intent === 'free' ? t('organ.intentFree') : intent === 'sadqa' ? t('organ.intentSadqa') : intent ?? ''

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

  const showForm = user && !loadingConsent && (!consent || consent.consent_status === 'withdrawn')

  return (
    <div>
      <PageHeader
        title={t('organ.title')}
        sub={t('organ.sub')}
      />
      {error && <div className="alert alert-error mb-3">{error}</div>}
      {msg && <div className="alert alert-success mb-3">{msg}</div>}
      <div className="alert alert-info mb-4">
        <strong>{t('organ.noMoneyTitle')}</strong> {t('organ.noMoneyBody')}
      </div>
      {/* Organ donation hub link — everything organ lives on this screen:
          the organ community, next to the info and registration below. */}
      <div className="card mb-4 flex gap-2 flex-wrap items-center">
        <span className="text-sm font-semibold text-gray-900">{t('organ.moreInOrgan')}</span>
        <Link to="/community/organ" className="btn btn-outline btn-sm">{t('nav.organCommunity')}</Link>
      </div>

      {/* ---- (1) Understand organ donation ---- */}
      <h2 className="section-title mb-3">{t('organ.understandTitle')}</h2>
      <div className="card mb-6">
        <div className="space-y-4 text-sm">
          <div>
            <h3 className="font-semibold mb-1">{t('organ.understandWhatTitle')}</h3>
            <p className="text-gray-700">{t('organ.understandWhatBody')}</p>
          </div>
          <div>
            <h3 className="font-semibold mb-1">{t('organ.understandHowTitle')}</h3>
            <p className="text-gray-700">{t('organ.understandHowBody')}</p>
          </div>
          <div>
            <h3 className="font-semibold mb-1">{t('organ.understandConsentTitle')}</h3>
            <p className="text-gray-700">{t('organ.understandConsentBody')}</p>
          </div>
          <div>
            <h3 className="font-semibold mb-1">{t('organ.understandNoGuaranteeTitle')}</h3>
            <p className="text-gray-700">{t('organ.understandNoGuaranteeBody')}</p>
          </div>
        </div>
      </div>

      {/* ---- Verified information (from GET /api/organ/info) ---- */}
      <h2 className="section-title mb-4">{t('organ.infoTitle')}</h2>
      {loadingInfo ? (
        <div className="space-y-2 mb-6" role="status" aria-label={t('common.loading')}><div className="skeleton h-16" /><div className="skeleton h-16" /><div className="skeleton h-16" /></div>
      ) : infoError || !info ? (
        <div className="mb-6"><LoadError message={infoError || t('organ.infoLoadFailed')} onRetry={loadInfo} /></div>
      ) : (
        <div className="space-y-4 mb-6">
          <div className="card">
            <h3 className="font-semibold mb-2">{info.law.title}</h3>
            <p className="text-sm text-gray-700">{info.law.summary}</p>
            <ul className="list-disc pl-5 mt-2 space-y-1 text-sm text-gray-700">
              {info.law.points.map((p, i) => <li key={i}>{p}</li>)}
            </ul>
          </div>

          <div className="card">
            <h3 className="font-semibold mb-1">{t('organ.centresTitle')}</h3>
            <p className="text-sm text-gray-500 mb-3">{t('organ.centresNote')}</p>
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
            <h3 className="font-semibold mb-2">{t('organ.abroadTitle')}</h3>
            <p className="text-sm text-gray-700">{info.abroad.summary}</p>
            <ul className="space-y-2 mt-3">
              {info.abroad.organs.map((o) => (
                <li key={o.organ} className="border border-gray-200 rounded-lg p-3 text-sm">
                  <div className="flex gap-2 items-center flex-wrap">
                    <span className="font-semibold capitalize">{o.organ}</span>
                    <StatusBadge status={o.status} />
                    <span className="text-gray-500">{t('organ.destinationLabel')} {o.destination}</span>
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
            <h3 className="font-semibold mb-2">{t('organ.sourcesTitle')}</h3>
            <p className="text-xs text-gray-500 mb-2">{t('organ.sourcesNote', { date: formatDate(info.checked_on) })}</p>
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

      {/* ---- (2) Register your interest ---- */}
      <h2 className="section-title mb-3">{t('organ.registerTitle')}</h2>
      <div className="card mb-6">
        <h3 className="font-semibold mb-2">{t('organ.statusTitle')}</h3>
        {consent ? (
          <div className="text-sm space-y-1">
            <p>{t('organ.statusLabel')} <StatusBadge status={consent.consent_status} /></p>
            {consent.donation_intent && <p>{t('organ.intentLabel')} <strong>{intentLabel(consent.donation_intent)}</strong></p>}
            {consent.referred_institution && <p>{t('organ.referredLabel')} {consent.referred_institution}</p>}
            {consent.consent_recorded_at && <p className="text-gray-500">{t('organ.recordedLabel')} {formatDateTime(consent.consent_recorded_at)}</p>}
            {consent.consent_status !== 'withdrawn' && user && (
              <button className="btn btn-outline mt-3" onClick={withdraw}>{t('organ.withdraw')}</button>
            )}
            {consent.consent_status === 'withdrawn' && (
              <p className="text-gray-500 mt-2">{t('organ.reregisterNote')}</p>
            )}
          </div>
        ) : authLoading || (user && loadingConsent) ? (
          <div className="space-y-2" role="status" aria-label={t('common.loading')}><div className="skeleton h-16" /><div className="skeleton h-16" /><div className="skeleton h-16" /></div>
        ) : (
          <p className="text-sm text-gray-500">{user ? t('organ.noConsent') : t('organ.loginToRegister')}</p>
        )}
        {showForm && (
          <form onSubmit={register} className="mt-4 flex flex-col gap-4">
            <p className="text-sm text-gray-600">{t('organ.registerStepsIntro')}</p>
            <div>
              <span className="label">{t('organ.step1Title')}</span>
              <div className="flex flex-col gap-2 text-sm">
                <label className="flex items-start gap-2">
                  <input type="radio" name="donation-intent" value="free" checked={donationIntent === 'free'} onChange={() => setDonationIntent('free')} />
                  <span><strong>{t('organ.step1Free')}</strong> — {t('organ.step1FreeDesc')}</span>
                </label>
                <label className="flex items-start gap-2">
                  <input type="radio" name="donation-intent" value="sadqa" checked={donationIntent === 'sadqa'} onChange={() => setDonationIntent('sadqa')} />
                  <span><strong>{t('organ.step1Sadqa')}</strong> — {t('organ.step1SadqaDesc')}</span>
                </label>
              </div>
              <p className="text-xs text-gray-500 mt-2">{t('organ.sadqaExplain')}</p>
            </div>
            <div>
              <label className="label">{t('organ.step2Title')}</label>
              <select className="input" value={institution} onChange={(e) => setInstitution(e.target.value)}>
                <option value="">{t('organ.step2None')}</option>
                {institutions.map((inst, i) => <option key={i} value={inst.name}>{inst.name}</option>)}
              </select>
            </div>
            <div>
              <span className="label">{t('organ.step3Title')}</span>
              <p className="text-sm text-gray-700 border border-gray-200 rounded-lg p-3 bg-gray-50">{t('organ.consentStatement')}</p>
            </div>
            <div>
              <span className="label">{t('organ.step4Title')}</span>
              <label className="flex items-start gap-2 text-sm">
                <input type="checkbox" checked={understood} onChange={(e) => setUnderstood(e.target.checked)} />
                <span>{t('organ.understandCheck')}</span>
              </label>
            </div>
            <div>
              <label className="label">{t('organ.notesLabel')}</label>
              <textarea className="input" rows={2} value={notes} onChange={(e) => setNotes(e.target.value)} />
            </div>
            <div>
              <span className="label">{t('organ.step5Title')}</span>
              <button className="btn btn-primary" disabled={!understood}>{t('organ.submit')}</button>
            </div>
          </form>
        )}
      </div>

      {/* ---- (3) Authorized institutions ---- */}
      <h2 className="section-title mb-3">{t('organ.institutionsTitle')}</h2>
      <div className="card">
        {loadingInstitutions ? (
          <div className="space-y-2" role="status" aria-label={t('common.loading')}><div className="skeleton h-16" /><div className="skeleton h-16" /><div className="skeleton h-16" /></div>
        ) : institutionsError ? (
          <LoadError message={institutionsError} onRetry={loadInstitutions} />
        ) : institutions.length === 0 ? (
          <p className="text-sm text-gray-500">{t('organ.institutionsEmpty')}</p>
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
        <p className="text-xs text-gray-500 mt-3">{t('organ.institutionsReferralNote')}</p>
      </div>

      {/* ---- (4) Phase 2 — FAQ + myths (static, verified facts only) ---- */}
      <h2 className="section-title mb-3 mt-6">{t('phase2.organ.faqTitle')}</h2>
      <div className="space-y-2 mb-6">
        {[1, 2, 3, 4].map((n) => (
          <details key={n} className="card">
            <summary className="font-semibold text-gray-900 cursor-pointer">
              {t(`phase2.organ.faq${n}q`)}
            </summary>
            <p className="text-sm text-gray-700 mt-2">{t(`phase2.organ.faq${n}a`)}</p>
          </details>
        ))}
      </div>

      <h2 className="section-title mb-3">{t('phase2.organ.mythsTitle')}</h2>
      <div className="space-y-2">
        {[1, 2, 3, 4].map((n) => (
          <div key={n} className="card">
            <p className="text-sm font-semibold text-red-800">{t(`phase2.organ.myth${n}m`)}</p>
            <p className="text-sm text-gray-700 mt-1">{t(`phase2.organ.myth${n}f`)}</p>
          </div>
        ))}
      </div>
    </div>
  )
}
