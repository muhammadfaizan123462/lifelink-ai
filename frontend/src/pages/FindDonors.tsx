import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { bloodApi, trustApi, BloodDonor, formatDate, hospitalApi, Hospital } from '../api'
import { BloodDisclaimer } from '../components/BloodDisclaimer'
import EligibilityChecklist from '../components/EligibilityChecklist'
import MapView, { MapMarker } from '../components/MapView'
import EmptyState from '../components/EmptyState'
import LoadError from '../components/LoadError'
import Badge, { StatusBadge } from '../components/Badge'
import { useAuth } from '../auth'
import { useLang } from '../i18n'

const GROUPS = ['A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-']
const PESH = { lat: 34.008, lng: 71.578 }

export default function FindDonors() {
  const { t } = useLang()
  const { user } = useAuth()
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
  // Phase 1: the signed-in donor's own availability (toggle + last donation
  // + "available from" after the 90-day safe interval).
  const [myProfile, setMyProfile] = useState<BloodDonor | null>(null)
  const [myProfileLoading, setMyProfileLoading] = useState(false)
  const [myAvailability, setMyAvailability] = useState('available')
  const [myLastDonation, setMyLastDonation] = useState('')
  const [myMsg, setMyMsg] = useState('')
  const [verificationState, setVerificationState] = useState<string | null>(null)

  useEffect(() => {
    hospitalApi.list({}).then(setHospitals).catch(() => {})
    if (user) {
      setMyProfileLoading(true)
      bloodApi.myProfile()
        .then((p) => {
          setMyProfile(p)
          setMyAvailability(p.availability_status || 'available')
          setMyLastDonation(p.last_donation_date ? p.last_donation_date.slice(0, 10) : '')
        })
        .catch(() => setMyProfile(null))
        .finally(() => setMyProfileLoading(false))
      trustApi.myVerificationRequests()
        .then((rows) => {
          const donor = rows.find((r) => r.kind === 'donor')
          if (donor) setVerificationState(donor.status)
        })
        .catch(() => {})
    }
  }, [user])

  const saveAvailability = async () => {
    setMyMsg('')
    try {
      const p = await bloodApi.setAvailability({
        availability_status: myAvailability,
        last_donation_date: myLastDonation ? new Date(myLastDonation).toISOString() : null,
      })
      setMyProfile(p)
      setMyMsg(t('phase1.donor.availabilitySaved'))
    } catch (err) {
      setError(err instanceof Error ? err.message : t('common.loadError'))
    }
  }
  const logDonation = async () => {
    setMyMsg('')
    try {
      const p = await bloodApi.logDonation({})
      setMyProfile(p)
      setMyLastDonation(p.last_donation_date ? p.last_donation_date.slice(0, 10) : '')
      setMyMsg(t('phase1.donor.logDonationDone'))
    } catch (err) {
      setError(err instanceof Error ? err.message : t('common.loadError'))
    }
  }
  const requestVerification = async () => {
    setMyMsg('')
    try {
      await trustApi.submitVerification({ kind: 'donor' })
      setVerificationState('pending')
      setMyMsg(t('phase1.donor.verificationRequested'))
    } catch (err) {
      setError(err instanceof Error ? err.message : t('common.loadError'))
    }
  }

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
      {user && myProfile && (
        <div className="card mb-4">
          <h2 className="font-semibold mb-2">{t('phase1.donor.myAvailability')}</h2>
          <div className="flex gap-3 flex-wrap items-end">
            <div>
              <label className="label">{t('blood.register.availability')}</label>
              <select className="input" value={myAvailability} onChange={(e) => setMyAvailability(e.target.value)}>
                <option value="available">{t('phase1.donor.available')}</option>
                <option value="unavailable">{t('phase1.donor.unavailable')}</option>
              </select>
            </div>
            <div>
              <label className="label">{t('phase1.donor.lastDonation')}</label>
              <input type="date" className="input" value={myLastDonation} onChange={(e) => setMyLastDonation(e.target.value)} />
            </div>
            <button className="btn btn-primary btn-sm" onClick={saveAvailability}>{t('phase1.donor.saveAvailability')}</button>
            <button className="btn btn-outline btn-sm" onClick={logDonation}>{t('phase1.donor.logDonation')}</button>
            {verificationState === 'pending' ? (
              <span className="text-sm text-gray-500">{t('phase1.donor.verificationPending')}</span>
            ) : verificationState === 'verified' ? (
              <span className="text-sm text-gray-500">{t('phase1.donor.verificationStatus', { status: verificationState })}</span>
            ) : (
              <button className="btn btn-outline btn-sm" onClick={requestVerification}>{t('phase1.donor.requestVerification')}</button>
            )}
          </div>
          {myProfile.available_from && (
            <p className="text-sm text-gray-500 mt-2">{t('phase1.donor.waiting', { date: formatDate(myProfile.available_from) })}</p>
          )}
          {myMsg && <p className="text-sm text-green-700 mt-2">{myMsg}</p>}
        </div>
      )}
      {/* While the own profile is still loading, show a skeleton — NOT the
          "no donor profile yet" block, which used to flash falsely before
          the fetch resolved and only appeared correct after a Search. */}
      {user && myProfileLoading && (
        <div className="card mb-4" role="status" aria-label={t('common.loading')}><div className="skeleton h-6 w-1/2 mb-2" /><div className="skeleton h-4 w-3/4" /></div>
      )}
      {user && !myProfile && !myProfileLoading && (
        <div className="card mb-4">
          <p className="text-sm text-gray-500">{t('phase1.donor.noProfile')} <Link to="/blood/register" className="btn btn-outline btn-sm">{t('blood.registerDonor')}</Link></p>
        </div>
      )}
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
                    {/* Phase 3 — thank-you badges + donation count. Badges are
                        thank-you markers, not targets; no contact info here. */}
                    {d.badges && d.badges.length > 0 && (
                      <span className="inline-flex gap-1 flex-wrap">
                        {d.badges.map((b) => (
                          <span key={b} className="inline-flex items-center text-xs font-bold px-2 py-0.5 rounded-full bg-green-50 text-green-800 border border-green-200">
                            {t(`phase3.badges.${b}`)}
                          </span>
                        ))}
                      </span>
                    )}
                    <div className="text-sm text-gray-500 mt-1">
                      {d.city}
                      {d.distance_km !== undefined && d.distance_km !== null ? ` · ${t('blood.find.distance', { km: Number(d.distance_km).toFixed(1) })}` : ''}
                      {d.donation_count !== undefined && d.donation_count > 0 ? ` · ${t('phase3.badges.count', { count: d.donation_count })}` : ''}
                    </div>
                    <p className="text-xs text-gray-500">{t('blood.find.contactPrivate')}</p>
                  </div>
                  <Link to="/blood/request" className="btn btn-outline">{t('blood.find.contactViaRequest')}</Link>
                </div>
              ))}
            </div>
          )}
          <p className="text-xs text-gray-500 mt-3">{t('phase3.badges.note')}</p>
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
