import { useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { bloodApi, BloodRequest, formatDateTime } from '../api'
import { BloodDisclaimer } from '../components/BloodDisclaimer'
import Badge, { StatusBadge } from '../components/Badge'
import EmptyState from '../components/EmptyState'
import LoadError from '../components/LoadError'
import PageHeader from '../components/PageHeader'
import { useLang } from '../i18n'

const GROUPS = ['A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-']

function isUrgent(r: BloodRequest) {
  return r.urgency === 'critical' || r.urgency === 'high'
}

function urgencyLabelKey(urgency: string): string {
  switch (urgency) {
    case 'low': return 'blood.urgency.low'
    case 'medium': return 'blood.urgency.medium'
    case 'critical': return 'blood.urgency.critical'
    default: return 'blood.urgency.high'
  }
}

export default function BloodHome() {
  const { t } = useLang()
  const [requests, setRequests] = useState<BloodRequest[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [group, setGroup] = useState('')
  const [city, setCity] = useState('')
  const [hospital, setHospital] = useState('')
  const [urgency, setUrgency] = useState('')
  const [status, setStatus] = useState('active')

  const load = () => {
    setLoading(true)
    setError('')
    // The list endpoint only takes a status filter, so fetch both statuses
    // and filter everything else client-side in this page. "active" covers
    // pending / matching / contacted (the Phase 1 lifecycle).
    Promise.all([
      bloodApi.listRequests({ status: 'active' }),
      bloodApi.listRequests({ status: 'fulfilled' }),
    ])
      .then(([active, fulfilled]) => setRequests([...active, ...fulfilled]))
      .catch((e) => setError(e instanceof Error ? e.message : t('common.loadError')))
      .finally(() => setLoading(false))
  }
  useEffect(load, [])

  const cities = useMemo(() => [...new Set(requests.map((r) => r.city).filter(Boolean))].sort(), [requests])
  const hospitals = useMemo(
    () => [...new Set(requests.map((r) => r.hospital_name).filter((h): h is string => Boolean(h)))].sort(),
    [requests],
  )

  const filtered = useMemo(() => {
    const list = requests.filter(
      (r) =>
        (status === '' ||
          (status === 'active'
            ? ['pending', 'matching', 'contacted'].includes(r.status)
            : r.status === status)) &&
        (group === '' || r.blood_group === group) &&
        (city === '' || r.city === city) &&
        (hospital === '' || r.hospital_name === hospital) &&
        (urgency === '' || r.urgency === urgency),
    )
    // DEDUP: one list, urgent first, each urgent request badged in place.
    return [...list].sort((a, b) => Number(isUrgent(b)) - Number(isUrgent(a)))
  }, [requests, status, group, city, hospital, urgency])

  const filtersActive = group !== '' || city !== '' || hospital !== '' || urgency !== '' || status !== 'active'
  const clearFilters = () => {
    setGroup('')
    setCity('')
    setHospital('')
    setUrgency('')
    setStatus('active')
  }

  return (
    <div>
      <PageHeader
        title={t('blood.title')}
        sub={t('blood.sub')}
        actions={
          <>
            <Link to="/blood/request" className="btn btn-primary">{t('blood.requestBlood')}</Link>
            <Link to="/blood/register" className="btn btn-secondary">{t('blood.registerDonor')}</Link>
            <Link to="/blood/find" className="btn btn-secondary">{t('blood.findDonors')}</Link>
          </>
        }
      />
      <BloodDisclaimer />
      {/* Blood donation hub links — everything blood lives on this screen:
          drives and the blood community, next to requests / register / find. */}
      <div className="card mb-4 flex gap-2 flex-wrap items-center">
        <span className="text-sm font-semibold text-gray-900">{t('blood.moreInBlood')}</span>
        <Link to="/drives" className="btn btn-outline btn-sm">{t('phase2.services.drives')}</Link>
        <Link to="/community/blood" className="btn btn-outline btn-sm">{t('nav.bloodCommunity')}</Link>
      </div>
      {error ? (
        <LoadError message={error} onRetry={load} />
      ) : (
        <>
          <div className="card mb-4">
            <div className="font-semibold text-sm mb-3">{t('blood.filters.title')}</div>
            <div className="flex gap-2 flex-wrap items-center mb-3" role="group" aria-label={t('blood.filters.bloodGroup')}>
              <button type="button" className="chip-btn" aria-pressed={group === ''} onClick={() => setGroup('')}>{t('blood.filters.allGroups')}</button>
              {GROUPS.map((g) => (
                <button key={g} type="button" className="chip-btn" aria-pressed={group === g} onClick={() => setGroup(g)}>{g}</button>
              ))}
            </div>
            <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
              <div><label className="label">{t('blood.filters.city')}</label>
                <select className="input" value={city} onChange={(e) => setCity(e.target.value)}>
                  <option value="">{t('blood.filters.allCities')}</option>
                  {cities.map((c) => <option key={c} value={c}>{c}</option>)}
                </select>
              </div>
              <div><label className="label">{t('blood.filters.hospital')}</label>
                <select className="input" value={hospital} onChange={(e) => setHospital(e.target.value)}>
                  <option value="">{t('blood.filters.allHospitals')}</option>
                  {hospitals.map((h) => <option key={h} value={h}>{h}</option>)}
                </select>
              </div>
              <div><label className="label">{t('blood.filters.urgency')}</label>
                <select className="input" value={urgency} onChange={(e) => setUrgency(e.target.value)}>
                  <option value="">{t('blood.filters.allUrgency')}</option>
                  {['low', 'medium', 'high', 'critical'].map((u) => <option key={u} value={u}>{t(urgencyLabelKey(u))}</option>)}
                </select>
              </div>
              <div><label className="label">{t('blood.filters.status')}</label>
                <select className="input" value={status} onChange={(e) => setStatus(e.target.value)}>
                  <option value="active">{t('blood.status.open')}</option>
                  <option value="fulfilled">{t('blood.status.fulfilled')}</option>
                </select>
              </div>
            </div>
            {filtersActive && (
              <button type="button" className="btn btn-outline btn-sm mt-3" onClick={clearFilters}>{t('blood.filters.clear')}</button>
            )}
          </div>

          {/* The count is a dash while loading — the list is empty until the
              fetch resolves, and "Open requests (0)" would flash falsely. */}
          <h2 className="section-title mb-3">
            {status === 'active'
              ? t('blood.openRequests', { count: loading ? '—' : filtered.length })
              : t('blood.countLabel', { label: t('blood.status.fulfilled'), count: loading ? '—' : filtered.length })}
          </h2>
          {loading ? (
            // Skeleton rows match the loaded request cards (group mark +
            // title row + meta line), so the list doesn't jump on load.
            <div className="space-y-2" role="status" aria-label={t('common.loading')}>
              {[0, 1, 2].map((i) => (
                <div key={i} className="card">
                  <div className="skeleton h-6 w-1/2 mb-2" />
                  <div className="skeleton h-4 w-3/4" />
                </div>
              ))}
            </div>
          ) : filtered.length === 0 ? (
            <EmptyState
              title={filtersActive ? t('blood.empty.title') : t('blood.empty.noRequests')}
              body={filtersActive ? t('blood.empty.body') : t('blood.empty.noRequestsBody')}
              action={filtersActive ? <button type="button" className="btn btn-outline" onClick={clearFilters}>{t('blood.filters.clear')}</button> : undefined}
            />
          ) : (
            <div className="space-y-2">
              {filtered.map((r) => (
                <Link key={r.id} to={`/blood/requests/${r.id}`} className="card card-link block no-underline">
                  <div className="flex gap-3 flex-wrap items-start">
                    <span className="font-bold text-red-700 text-2xl leading-none min-w-12 text-center">{r.blood_group}</span>
                    <div className="min-w-0 flex-1">
                      <div className="flex gap-2 flex-wrap items-center">
                        <span className="font-semibold text-gray-900">
                          {r.units === 1 ? t('blood.unitOne') : t('blood.units', { count: r.units })}
                          {r.hospital_name ? ` — ${r.hospital_name}` : ''}
                        </span>
                        {isUrgent(r) && <Badge tone="red">{t('blood.urgent')}</Badge>}
                        <StatusBadge status={r.status} />
                        <Badge tone="gray">{t(urgencyLabelKey(r.urgency))}</Badge>
                        {r.is_demo && <Badge tone="gray">{t('common.demoData')}</Badge>}
                      </div>
                      <span className="text-sm text-gray-500 block mt-1">
                        {r.city} · {r.required_at ? t('blood.neededOn', { date: formatDateTime(r.required_at) }) : t('blood.neededAsap')}
                        {r.created_at ? ` · ${t('blood.requestedOn', { date: formatDateTime(r.created_at) })}` : ''}
                      </span>
                    </div>
                  </div>
                </Link>
              ))}
            </div>
          )}
          {/* Eligibility pointer — fills the page bottom when the list is short. */}
          <div className="card mt-6">
            <div className="font-semibold text-gray-900">{t('blood.eligibility.title')}</div>
            <p className="text-sm text-gray-500 mt-1 leading-relaxed">{t('blood.eligibility.intro')}</p>
            <Link to="/blood/register" className="btn btn-outline btn-sm mt-3">{t('blood.registerDonor')}</Link>
          </div>
        </>
      )}
    </div>
  )
}
