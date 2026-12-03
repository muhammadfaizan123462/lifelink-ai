import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { useAuth } from '../auth'
import { useLang } from '../i18n'
import { bloodApi, formatDate, formatDateTime, healthLabApi, organApi, BloodRequest, Screening, OrganConsent } from '../api'
import EmptyState from '../components/EmptyState'
import { StatusBadge } from '../components/Badge'

export default function Profile() {
  const { user, loading: authLoading } = useAuth()
  const { t } = useLang()
  const [requests, setRequests] = useState<BloodRequest[]>([])
  const [screenings, setScreenings] = useState<Screening[]>([])
  const [consent, setConsent] = useState<OrganConsent | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    if (!user) return
    setLoading(true)
    Promise.allSettled([
      bloodApi.listRequests({}).then((r) => setRequests(r.filter((x) => x.id))),
      healthLabApi.myScreenings().then(setScreenings),
      organApi.myConsent().then(setConsent),
    ]).catch(() => {}).finally(() => setLoading(false))
  }, [user])

  if (authLoading) {
    return <div className="space-y-2" role="status" aria-label="Loading"><div className="skeleton h-16" /><div className="skeleton h-16" /><div className="skeleton h-16" /></div>
  }
  if (!user) {
    return <EmptyState title={t('auth.loginTitle')} body={t('auth.profileLoginBody')} action={<Link to="/login" className="btn btn-primary">{t('auth.login')}</Link>} />
  }

  const unitsLabel = (count: number) => t(count === 1 ? 'auth.unit' : 'auth.units', { count })

  return (
    <div>
      <h1 className="page-title mb-4">{t('auth.profileTitle')}</h1>
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div className="card">
          <h2 className="font-semibold mb-2">{t('auth.account')}</h2>
          <dl className="text-sm space-y-1">
            <div><span className="text-gray-500">{t('auth.name')}: </span>{user.name}</div>
            <div><span className="text-gray-500">{t('auth.role')}: </span>{user.role}</div>
            <div><span className="text-gray-500">{t('auth.city')}: </span>{user.city || '—'}</div>
            <div><span className="text-gray-500">{t('auth.verified')}: </span>{user.is_verified ? t('common.yes') : t('common.no')}</div>
          </dl>
          <div className="mt-3 flex gap-2 flex-wrap">
            <Link to="/blood/register" className="btn btn-outline">{t('auth.myDonorProfile')}</Link>
            <Link to="/organ" className="btn btn-outline">{t('auth.organConsent')}</Link>
          </div>
        </div>
        <div className="card">
          <h2 className="font-semibold mb-2">{t('auth.organConsentTitle')}</h2>
          {loading ? (
            // Skeleton matches the loaded consent line (one text row), so
            // the card doesn't shrink when the record arrives.
            <div className="space-y-2" role="status" aria-label="Loading"><div className="skeleton h-5 w-3/4" /></div>
          ) : consent ? (
            <p className="text-sm">{t('auth.status')}: <StatusBadge status={consent.consent_status} />{consent.referred_institution ? ` — ${consent.referred_institution}` : ''}{consent.consent_recorded_at ? ` · ${t('auth.recorded')} ${formatDate(consent.consent_recorded_at)}` : ''}</p>
          ) : (
            <p className="text-sm text-gray-500">{t('auth.noOrganConsent')}</p>
          )}
        </div>
      </div>

      <h2 className="section-title mt-6 mb-3">{t('auth.myBloodRequests')}</h2>
      {loading ? (
        <div className="space-y-2" role="status" aria-label="Loading"><div className="skeleton h-16" /><div className="skeleton h-16" /><div className="skeleton h-16" /></div>
      ) : requests.length === 0 ? (
        <EmptyState title={t('auth.noBloodRequestsTitle')} body={t('auth.noBloodRequestsBody')} action={<Link to="/blood/request" className="btn btn-primary">{t('auth.requestBlood')}</Link>} />
      ) : (
        <div className="space-y-2">
          {requests.map((r) => (
            <Link key={r.id} to={`/blood/requests/${r.id}`} className="card card-link block no-underline">
              <span className="font-bold text-red-700">{r.blood_group}</span> — <span className="font-semibold text-gray-900">{unitsLabel(r.units)}</span>{' '}
              <StatusBadge status={r.status} />
              <span className="text-sm text-gray-500"> · {r.city} · {r.hospital_name || ''}</span>
            </Link>
          ))}
        </div>
      )}

      <h2 className="section-title mt-6 mb-3">{t('auth.myScreenings')}</h2>
      {loading ? (
        <div className="space-y-2" role="status" aria-label="Loading"><div className="skeleton h-16" /><div className="skeleton h-16" /><div className="skeleton h-16" /></div>
      ) : screenings.length === 0 ? (
        <EmptyState title={t('auth.noScreeningsTitle')} action={<Link to="/health-lab" className="btn btn-primary">{t('auth.openHealthLab')}</Link>} />
      ) : (
        <div className="space-y-2">
          {screenings.map((s) => (
            <div key={s.id} className="card text-sm">
              <span className="font-semibold">{s.screener_id}</span> — <StatusBadge status={s.result_band || '—'} />
              <span className="text-gray-500">{s.created_at ? ` · ${formatDateTime(s.created_at)}` : ''}</span>
              {s.doctor_review_requested && <span className="text-brand-600"> · {t('auth.doctorReviewRequested')} ({s.doctor_review_status || t('auth.pending')})</span>}
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
