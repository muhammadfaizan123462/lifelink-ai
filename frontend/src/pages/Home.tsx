import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import StatCard from '../components/StatCard'
import LoadError from '../components/LoadError'
import { bloodApi, communityApi, healthLabApi, hospitalApi, formatDate, Campaign } from '../api'
import { useAuth } from '../auth'
import { useLang } from '../i18n'

const ACTIONS = [
  { to: '/blood', titleKey: 'home.actions.findBlood.title', descKey: 'home.actions.findBlood.desc' },
  { to: '/blood/register', titleKey: 'home.actions.becomeDonor.title', descKey: 'home.actions.becomeDonor.desc' },
  { to: '/hospitals', titleKey: 'home.actions.findHospital.title', descKey: 'home.actions.findHospital.desc' },
  { to: '/health-lab', titleKey: 'home.actions.screening.title', descKey: 'home.actions.screening.desc' },
  // Phase 2 — services hub (doctors, pharmacy, labs, first aid, My Health…).
  { to: '/services', titleKey: 'phase2.services.title', descKey: 'phase2.services.sub' },
] as const

const STEPS = [
  { n: 1, titleKey: 'home.how.step1.title', descKey: 'home.how.step1.desc' },
  { n: 2, titleKey: 'home.how.step2.title', descKey: 'home.how.step2.desc' },
  { n: 3, titleKey: 'home.how.step3.title', descKey: 'home.how.step3.desc' },
] as const

export default function Home() {
  const { t } = useLang()
  const { user, loading: authLoading } = useAuth()
  const [openRequests, setOpenRequests] = useState<number | null>(null)
  const [hospitals, setHospitals] = useState<number | null>(null)
  const [screeners, setScreeners] = useState<number | null>(null)
  const [countsError, setCountsError] = useState('')
  const [countsAuthRequired, setCountsAuthRequired] = useState(false)
  const [loadingCounts, setLoadingCounts] = useState(true)
  const [campaigns, setCampaigns] = useState<Campaign[] | null>(null)
  const [campaignsError, setCampaignsError] = useState('')
  const [loadingCampaigns, setLoadingCampaigns] = useState(true)

  const loadCounts = () => {
    setCountsError('')
    setCountsAuthRequired(false)
    setLoadingCounts(true)
    Promise.all([
      // Open requests need sign-in (401 when signed out) — that is not an
      // error for a visitor: show the other counts and a sign-in hint
      // instead of a red error box on the home page. NOTE: the filter is
      // 'active' (pending/matching/contacted) — the old 'open' status was
      // renamed in Phase 1 and returns 0 rows, which made Home show 0
      // while /blood showed the real count.
      bloodApi.listRequests({ status: 'active' }).then((r) => setOpenRequests(r.length)).catch((e) => {
        if ((e as Error & { status?: number }).status === 401) {
          setCountsAuthRequired(true)
          setOpenRequests(null) // dash, not a stale number, after sign-out
        } else throw e
      }),
      hospitalApi.list({}).then((h) => setHospitals(h.length)),
      healthLabApi.screeners().then((s) => setScreeners(s.length)),
    ])
      .catch((e) => setCountsError(e instanceof Error ? e.message : t('common.loadError')))
      .finally(() => setLoadingCounts(false))
  }

  const loadCampaigns = () => {
    setCampaignsError('')
    setLoadingCampaigns(true)
    communityApi
      .listCampaigns()
      .then((c) => setCampaigns(c.slice(0, 3)))
      .catch((e) => setCampaignsError(e instanceof Error ? e.message : t('common.loadError')))
      .finally(() => setLoadingCampaigns(false))
  }

  // Re-run when the signed-in user changes, so signing out refreshes the
  // counts immediately (dash + sign-in hint) instead of leaving the old
  // numbers on screen until a reload.
  useEffect(loadCounts, [user])
  useEffect(loadCampaigns, [])

  const screeningDesc =
    screeners === null ? t('home.actions.screening.descFallback') : t('home.actions.screening.desc', { count: screeners })

  return (
    <div>
      {/* Compact hero — no oversized crimson banner. */}
      <div className="card mb-6">
        <div className="eyebrow mb-2">{t('home.hero.eyebrow')}</div>
        <h1 className="text-3xl sm:text-4xl font-bold tracking-tight text-gray-900">{t('home.hero.title')}</h1>
        <p className="mt-3 max-w-2xl text-base leading-relaxed text-gray-600">{t('home.hero.purpose')}</p>
        <div className="mt-6 flex gap-3 flex-wrap">
          <Link to="/blood" className="btn btn-primary w-full sm:w-auto">{t('home.hero.findBlood')}</Link>
          <Link to="/blood/register" className="btn btn-secondary w-full sm:w-auto">{t('home.hero.becomeDonor')}</Link>
          <Link to="/emergency" className="btn btn-outline w-full sm:w-auto">{t('home.hero.emergencyHelp')}</Link>
        </div>
        <p className="text-xs leading-5 text-gray-500 mt-6">{t('common.demoDataNote')}</p>
        <p className="text-xs leading-5 text-gray-500 mt-1">{t('common.notEmergency')}</p>
      </div>

      {/* Trust indicators — real API counts only, labelled as demo data. */}
      {countsError ? (
        <div className="mb-8"><LoadError message={countsError} onRetry={loadCounts} /></div>
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4 mb-8">
          <StatCard label={t('home.trust.openRequests')} value={openRequests === null ? '—' : openRequests} sub={countsAuthRequired ? t('home.trust.signInToSee') : t('home.trust.demoSub')} loading={loadingCounts} />
          <StatCard label={t('home.trust.hospitals')} value={hospitals === null ? '—' : hospitals} sub={t('home.trust.demoSub')} loading={loadingCounts} />
          <StatCard label={t('home.trust.screeners')} value={screeners === null ? '—' : screeners} sub={t('home.trust.screenersSub')} loading={loadingCounts} />
        </div>
      )}

      <h2 className="section-title mb-4">{t('home.actions.title')}</h2>
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mb-8">
        {ACTIONS.map((m) => (
          <Link key={m.to} to={m.to} className="card card-link block no-underline group">
            <div className="flex items-start justify-between gap-2">
              <div className="font-semibold text-gray-900">{t(m.titleKey)}</div>
              <span className="text-brand-600 transition-transform group-hover:translate-x-0.5" aria-hidden="true">→</span>
            </div>
            <p className="text-sm text-gray-500 mt-1.5 leading-relaxed">
              {m.descKey === 'home.actions.screening.desc' ? screeningDesc : t(m.descKey)}
            </p>
          </Link>
        ))}
      </div>

      {/* Organ donation education */}
      <div className="card identity-organ mb-8">
        <div className="font-semibold text-gray-900 identity-title">{t('home.organ.title')}</div>
        <p className="text-sm text-gray-500 mt-1.5 leading-relaxed">{t('home.organ.desc')}</p>
        <Link to="/organ" className="btn btn-outline mt-4">{t('home.organ.link')}</Link>
      </div>

      {/* How LifeLink AI works — 3 steps, no invented claims. */}
      <h2 className="section-title mb-4">{t('home.how.title')}</h2>
      <ol className="grid grid-cols-1 sm:grid-cols-3 gap-4 mb-8 list-none p-0 m-0">
        {STEPS.map((s) => (
          <li key={s.n} className="card">
            <span className="inline-flex items-center justify-center w-8 h-8 rounded-full bg-red-100 text-red-800 font-bold" aria-hidden="true">{s.n}</span>
            <div className="font-semibold text-gray-900 mt-2">{t(s.titleKey)}</div>
            <p className="text-sm text-gray-500 mt-1.5 leading-relaxed">{t(s.descKey)}</p>
          </li>
        ))}
      </ol>

      {/* Featured campaigns — real records only, up to 3. */}
      <div className="flex items-baseline justify-between gap-3 mb-4">
        <h2 className="section-title">{t('home.campaigns.title')}</h2>
        <Link to="/campaigns" className="text-sm shrink-0">{t('home.campaigns.viewAll')}</Link>
      </div>
      {loadingCampaigns ? (
        // Skeleton cards match the loaded campaign cards (title + meta +
        // volunteers line), so the section doesn't jump when data arrives.
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 mb-8" role="status" aria-label={t('common.loading')}>
          {[0, 1, 2].map((i) => (
            <div key={i} className="card">
              <div className="skeleton h-5 w-2/3 mb-3" />
              <div className="skeleton h-4 w-full mb-2" />
              <div className="skeleton h-4 w-1/2" />
            </div>
          ))}
        </div>
      ) : campaignsError ? (
        <div className="mb-8"><LoadError message={campaignsError} onRetry={loadCampaigns} /></div>
      ) : campaigns && campaigns.length > 0 ? (
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 mb-8">
          {campaigns.map((c) => (
            <div key={c.id} className="card">
              <div className="font-semibold text-gray-900">{c.title}</div>
              <p className="text-sm text-gray-500 mt-1.5 leading-relaxed">
                {[c.org_name, c.city].filter(Boolean).join(' · ')}
                {c.start_date ? ` · ${formatDate(c.start_date)}${c.end_date ? ` – ${formatDate(c.end_date)}` : ''}` : ''}
              </p>
              {c.volunteers_needed !== undefined && c.volunteers_needed !== null && (
                <p className="text-sm text-gray-500 mt-1">{t('home.campaigns.volunteers', { count: c.volunteers_needed })}</p>
              )}
            </div>
          ))}
        </div>
      ) : (
        <p className="text-sm text-gray-500 mb-8">{t('home.campaigns.empty')}</p>
      )}

      {!authLoading && !user && (
        <div className="card mt-6">
          <p className="text-sm text-gray-600">
            {t('home.auth.text')}{' '}
            {t('home.auth.before')}{' '}
            <Link to="/register">{t('nav.register')}</Link> {t('home.auth.or')}{' '}
            <Link to="/login">{t('nav.login')}</Link> {t('home.auth.after')}
          </p>
        </div>
      )}
    </div>
  )
}
