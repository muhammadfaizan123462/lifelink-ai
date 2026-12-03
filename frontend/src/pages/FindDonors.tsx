import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { bloodApi, BloodDonor, formatDate, hospitalApi, Hospital } from '../api'
import { BloodDisclaimer } from '../components/BloodDisclaimer'
import EligibilityChecklist from '../components/EligibilityChecklist'
import MapView, { MapMarker } from '../components/MapView'
import EmptyState from '../components/EmptyState'
import LoadError from '../components/LoadError'
import Badge, { StatusBadge } from '../components/Badge'
import { useLang } from '../i18n'

const GROUPS = ['A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-']
const PESH = { lat: 34.008, lng: 71.578 }

export default function FindDonors() {
  const { t } = useLang()
  const [group, setGroup] = useState('O+')
  const [city, setCity] = useState('Peshawar')
  const [hospitals, setHospitals] = useState<Hospital[]>([])
  const [hospitalId, setHospitalId] = useState('')
  const [results, setResults] = useState<BloodDonor[] | null>(null)
  // City the results actually belong to — captured at search time, so the
  // heading stays correct even if the user edits the input afterwards.
  const [searchedCity, setSearchedCity] = useState('')
  const [searchedCenter, setSearchedCenter] = useState(PESH)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    hospitalApi.list({}).then(setHospitals).catch(() => {})
  }, [])

  const search = async (e?: React.FormEvent) => {
    e?.preventDefault()
    setError('')
    setBusy(true)
    try {
      // A chosen hospital recentres the search on that hospital; otherwise
      // the search runs against the default Peshawar centre.
      const hospital = hospitals.find((h) => String(h.id) === hospitalId)
      const center =
        hospital?.lat && hospital?.lng ? { lat: hospital.lat, lng: hospital.lng } : PESH
      const res = await bloodApi.listDonors({ blood_group: group, city, lat: String(center.lat), lng: String(center.lng), radius_km: '50' })
      setResults(res)
      setSearchedCity(city)
      setSearchedCenter(center)
    } catch (err) {
      setError(err instanceof Error ? err.message : t('common.loadError'))
    } finally {
      setBusy(false)
    }
  }

  // One pin per found donor that has coordinates; donors without lat/lng
  // still appear in the list below, just with no pin. Plus a slate pin for
  // the searched location itself (the coordinates this search ran against).
  const markers: MapMarker[] = [
    ...(results || [])
      .filter((d) => d.lat && d.lng)
      .map((d) => ({ lat: d.lat!, lng: d.lng!, label: `${d.full_name || d.name || t('blood.find.donor')} — ${d.blood_group}`, kind: 'donor' as const })),
    ...(results !== null
      ? [{ lat: searchedCenter.lat, lng: searchedCenter.lng, label: t('blood.find.searchedLocation', { city: searchedCity || city }), kind: 'place' as const }]
      : []),
  ]

  return (
    <div>
      <h1 className="page-title mb-4">{t('blood.find.title')}</h1>
      <BloodDisclaimer />
      <form onSubmit={search} className="card flex flex-col gap-3 mb-4">
        <div>
          <span className="label">{t('blood.filters.bloodGroup')}</span>
          <div className="flex gap-2 flex-wrap" role="group" aria-label={t('blood.filters.bloodGroup')}>
            {GROUPS.map((g) => (
              <button key={g} type="button" className="chip-btn" aria-pressed={group === g} onClick={() => setGroup(g)}>{g}</button>
            ))}
          </div>
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <div><label className="label">{t('blood.find.city')}</label><input className="input" value={city} onChange={(e) => setCity(e.target.value)} /></div>
          <div><label className="label">{t('blood.find.hospital')}</label>
            <select className="input" value={hospitalId} onChange={(e) => setHospitalId(e.target.value)}>
              <option value="">{t('blood.filters.allHospitals')}</option>
              {hospitals.map((h) => <option key={h.id} value={h.id}>{h.name} — {h.city}</option>)}
            </select>
          </div>
        </div>
        <button className="btn btn-primary self-start" disabled={busy}>{busy ? t('blood.find.searching') : t('common.search')}</button>
      </form>
      {error && <div className="mb-4"><LoadError message={error} onRetry={() => search()} /></div>}
      {busy && (
        // Skeleton rows match the loaded donor cards (name row + meta line),
        // so the list doesn't jump when results arrive.
        <div className="space-y-2 mb-4" role="status" aria-label={t('blood.find.searching')}>
          {[0, 1].map((i) => (
            <div key={i} className="card">
              <div className="skeleton h-6 w-1/2 mb-2" />
              <div className="skeleton h-4 w-3/4" />
            </div>
          ))}
        </div>
      )}
      {results === null && !busy && !error && (
        <EmptyState title={t('blood.find.hint')} />
      )}
      {results !== null && !busy && (
        <>
          <div className="mb-4"><MapView markers={markers} center={[searchedCenter.lat, searchedCenter.lng]} zoom={11} /></div>
          <h2 className="section-title mb-3">
            {results.length > 0
              ? t('blood.find.results', { city: searchedCity || city, count: results.length })
              : t('blood.find.resultsNoCount', { city: searchedCity || city })}
          </h2>
          {results.length === 0 ? (
            <EmptyState title={t('blood.find.emptyTitle')} body={t('blood.find.emptyBody')} />
          ) : (
            <div className="space-y-2">
              {results.map((d, i) => (
                <div key={d.id || i} className="card flex justify-between items-center gap-3 flex-wrap">
                  <div>
                    <span className="font-bold text-red-700 text-xl">{d.blood_group}</span>{' '}
                    <span className="font-semibold">{d.full_name || d.name || t('blood.find.donor')}</span>{' '}
                    <StatusBadge status={d.availability_status || 'available'} />
                    {d.is_demo && <Badge tone="gray">{t('common.demoData')}</Badge>}
                    <div className="text-sm text-gray-500 mt-1">
                      {d.city}
                      {d.distance_km !== undefined && d.distance_km !== null ? ` · ${t('blood.find.distance', { km: Number(d.distance_km).toFixed(1) })}` : ''}
                      {d.last_donation_date ? ` · ${t('blood.find.lastDonation', { date: formatDate(d.last_donation_date) })}` : ` · ${t('blood.find.lastDonationUnknown')}`}
                    </div>
                    <p className="text-xs text-gray-500">{t('blood.find.contactPrivate')}</p>
                  </div>
                  <Link to="/blood/request" className="btn btn-outline">{t('blood.find.contactViaRequest')}</Link>
                </div>
              ))}
            </div>
          )}
        </>
      )}
      {/* Donor eligibility + donation tips — fills the empty area below the
          search on short pages. */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 mt-6">
        <EligibilityChecklist />
        <div className="card h-fit">
          <h2 className="font-semibold text-gray-900">{t('blood.tips.title')}</h2>
          <ul className="mt-3 space-y-2 text-sm text-gray-700">
            {[t('blood.tips.eat'), t('blood.tips.water'), t('blood.tips.rest'), t('blood.tips.id')].map((tip) => (
              <li key={tip} className="flex gap-2 items-start">
                <span className="text-brand-700 font-bold shrink-0" aria-hidden="true">•</span>
                <span>{tip}</span>
              </li>
            ))}
          </ul>
          <Link to="/blood/register" className="btn btn-primary btn-sm mt-4">{t('blood.registerDonor')}</Link>
        </div>
      </div>
    </div>
  )
}
