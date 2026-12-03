import { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { hospitalApi, Hospital } from '../api'
import { useLang } from '../i18n'
import MapView from '../components/MapView'
import EmptyState from '../components/EmptyState'
import LoadError from '../components/LoadError'
import PageHeader from '../components/PageHeader'
import { StatusBadge } from '../components/Badge'

function directionsUrl(h: Hospital): string | null {
  return h.lat != null && h.lng != null
    ? `https://www.google.com/maps/dir/?api=1&destination=${h.lat},${h.lng}`
    : null
}

export default function HospitalFinder() {
  const { t } = useLang()
  const [searchParams] = useSearchParams()
  const [hospitals, setHospitals] = useState<Hospital[]>([])
  const [city, setCity] = useState('')
  const [service, setService] = useState(searchParams.get('service') || '')
  const [verifiedOnly, setVerifiedOnly] = useState(false)
  const [bloodBankOnly, setBloodBankOnly] = useState(false)
  const [wheelchairOnly, setWheelchairOnly] = useState(false)
  const [showMap, setShowMap] = useState(false)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)

  const load = async () => {
    setLoading(true)
    setError('')
    try {
      const params: Record<string, string> = {}
      if (city) params.city = city
      if (service) params.service = service
      if (verifiedOnly) params.verified = 'true'
      if (bloodBankOnly) params.has_blood_bank = 'true'
      if (wheelchairOnly) params.wheelchair_accessible = 'true'
      setHospitals(await hospitalApi.list(params))
    } catch (err) {
      setError(err instanceof Error ? err.message : t('common.loadError'))
    } finally {
      setLoading(false)
    }
  }
  useEffect(() => { load() }, [])

  const markers = hospitals.filter((h) => h.lat && h.lng).map((h) => ({ lat: h.lat!, lng: h.lng!, label: `${h.name} — ${h.city}`, kind: 'hospital' as const }))

  const list = loading ? (
    <div className="space-y-2" role="status" aria-label={t('hospitals.finder.loading')}><div className="skeleton h-16" /><div className="skeleton h-16" /><div className="skeleton h-16" /></div>
  ) : hospitals.length === 0 ? (
    <EmptyState title={t('hospitals.finder.noResults')} body={t('hospitals.finder.noResultsBody')} />
  ) : (
    <div className="space-y-3">
      {hospitals.map((h) => {
        const dir = directionsUrl(h)
        return (
          <article key={h.id} className="card">
            <div className="flex gap-2 items-center flex-wrap">
              <Link to={`/hospitals/${h.id}`} className="font-semibold text-gray-900 no-underline hover:underline">{h.name}</Link>
              {h.is_verified && <StatusBadge status="verified" />}
              {h.verification_status === 'pending' && <StatusBadge status="pending" />}
            </div>
            <p className="text-sm text-gray-500 mt-1">{h.address || ''}{h.address ? ' · ' : ''}{h.city}</p>
            {h.has_blood_bank && <p className="text-sm text-green-700 font-medium mt-1">{t('hospitals.finder.bloodBank')}</p>}
            {h.wheelchair_accessible && <p className="text-sm text-green-700 font-medium mt-1">{t('phase2.elderly.wheelchairAccess')}</p>}
            {h.services && h.services.length > 0 && <p className="text-sm text-gray-500 mt-1">{h.services.join(', ')}</p>}
            <div className="flex gap-2 flex-wrap mt-3">
              {h.phone && <a className="btn btn-outline btn-sm" href={`tel:${h.phone}`}>{t('hospitals.finder.call')}</a>}
              {dir && <a className="btn btn-outline btn-sm" href={dir} target="_blank" rel="noreferrer">{t('hospitals.finder.directions')}</a>}
              <Link to={`/hospitals/${h.id}`} className="btn btn-secondary btn-sm">{t('hospitals.finder.viewDetails')}</Link>
            </div>
          </article>
        )
      })}
    </div>
  )

  return (
    <div>
      <PageHeader title={t('hospitals.finder.title')} sub={t('hospitals.finder.sub')} />
      <div className="card flex gap-3 flex-wrap items-end mb-4">
        <div><label className="label">{t('hospitals.finder.city')}</label><input className="input" placeholder={t('hospitals.finder.cityPlaceholder')} value={city} onChange={(e) => setCity(e.target.value)} /></div>
        <div><label className="label">{t('phase2.hospitals.serviceLabel')}</label><input className="input" placeholder={t('phase2.hospitals.servicePlaceholder')} value={service} onChange={(e) => setService(e.target.value)} /></div>
        <label className="text-sm flex gap-1 items-center"><input type="checkbox" checked={verifiedOnly} onChange={(e) => setVerifiedOnly(e.target.checked)} /> {t('hospitals.finder.verifiedOnly')}</label>
        <label className="text-sm flex gap-1 items-center"><input type="checkbox" checked={bloodBankOnly} onChange={(e) => setBloodBankOnly(e.target.checked)} /> {t('hospitals.finder.bloodBankOnly')}</label>
        <label className="text-sm flex gap-1 items-center"><input type="checkbox" checked={wheelchairOnly} onChange={(e) => setWheelchairOnly(e.target.checked)} /> {t('phase2.hospitals.wheelchairLabel')}</label>
        <button className="btn btn-primary" onClick={load}>{t('hospitals.finder.search')}</button>
      </div>
      <p className="text-xs text-gray-500 mb-4">{t('hospitals.finder.verifiedExplainer')}</p>
      {error && <div className="mb-4"><LoadError message={error} onRetry={load} /></div>}
      {/* Mobile: list first, map behind a toggle (hidden by default). */}
      <div className="lg:hidden mb-4">
        <button className="btn btn-outline w-full" onClick={() => setShowMap((s) => !s)} aria-expanded={showMap}>
          {showMap ? t('hospitals.finder.hideMap') : t('hospitals.finder.showMap')}
        </button>
        {showMap && <div className="mt-3"><MapView markers={markers} center={[34.008, 71.578]} zoom={11} /></div>}
      </div>
      {/* Desktop: map left ~55% / list right ~45%. */}
      <div className="grid grid-cols-1 lg:grid-cols-11 gap-4">
        <div className="hidden lg:block lg:col-span-6">
          <MapView markers={markers} center={[34.008, 71.578]} zoom={11} />
        </div>
        <div className="lg:col-span-5">{list}</div>
      </div>
    </div>
  )
}
