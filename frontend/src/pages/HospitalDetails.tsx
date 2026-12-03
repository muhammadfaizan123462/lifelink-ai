import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { formatDateTime, hospitalApi, plural, Hospital, InventoryItem } from '../api'
import { useLang } from '../i18n'
import MapView from '../components/MapView'
import LoadError from '../components/LoadError'
import { StatusBadge } from '../components/Badge'

type Inv = { blood?: InventoryItem[]; supplies?: InventoryItem[] } | InventoryItem[]

function asLists(inv: Inv | null): { blood: InventoryItem[]; supplies: InventoryItem[] } {
  if (!inv) return { blood: [], supplies: [] }
  if (Array.isArray(inv)) {
    return {
      blood: inv.filter((i) => i.blood_group),
      supplies: inv.filter((i) => i.item_name),
    }
  }
  return { blood: inv.blood || [], supplies: inv.supplies || [] }
}

export default function HospitalDetails() {
  const { id } = useParams()
  const { t } = useLang()
  const [h, setH] = useState<Hospital | null>(null)
  const [inv, setInv] = useState<Inv | null>(null)
  const [error, setError] = useState('')
  const [loadingInv, setLoadingInv] = useState(true)

  const load = () => {
    if (!id) return
    setError('')
    hospitalApi.get(id).then(setH).catch((e) => setError(e instanceof Error ? e.message : t('common.loadError')))
    setLoadingInv(true)
    hospitalApi.inventory(id).then(setInv).catch(() => {}).finally(() => setLoadingInv(false))
  }
  useEffect(() => { load() }, [id])

  if (error && !h) return <LoadError message={error} onRetry={load} />
  if (!h) return <div className="card" role="status" aria-label={t('hospitals.details.loading')}><div className="skeleton h-6 w-1/2 mb-3" /><div className="skeleton h-4 w-full mb-2" /><div className="skeleton h-4 w-3/4" /></div>

  const { blood, supplies } = asLists(inv)
  // Latest verification time across all inventory (blood + supplies); '—' only when there is no inventory at all.
  const lastVerified = [...blood, ...supplies]
    .map((i) => i.verified_at)
    .filter((v): v is string => Boolean(v))
    .sort()
    .pop()
  const depts = (h.departments || []).map((d) => (typeof d === 'string' ? d : d.name))
  const directionsUrl = h.lat != null && h.lng != null
    ? `https://www.google.com/maps/dir/?api=1&destination=${h.lat},${h.lng}`
    : null

  return (
    <div>
      <h1 className="page-title mb-1">{h.name}</h1>
      <div className="flex gap-2 flex-wrap mb-2">
        {h.is_verified ? <StatusBadge status="verified" /> : <StatusBadge status={h.verification_status || 'pending'} />}
        {h.has_blood_bank && <StatusBadge status="Blood bank" />}
      </div>
      <p className="text-xs text-gray-500 mb-4">{t('hospitals.finder.verifiedExplainer')}</p>
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-4">
        <div className="card">
          <h2 className="font-semibold mb-2">{t('hospitals.details.directory')}</h2>
          <dl className="text-sm space-y-1">
            <div><span className="text-gray-500">{t('hospitals.details.address')}: </span>{h.address || '—'}</div>
            <div><span className="text-gray-500">{t('hospitals.details.city')}: </span>{h.city}</div>
            <div><span className="text-gray-500">{t('hospitals.details.phone')}: </span>{h.phone ? <a href={`tel:${h.phone}`}>{h.phone}</a> : '—'}</div>
            <div><span className="text-gray-500">{t('hospitals.details.emergencyPhone')}: </span>{h.emergency_phone ? <a href={`tel:${h.emergency_phone}`}>{h.emergency_phone}</a> : '—'}</div>
            <div><span className="text-gray-500">{t('hospitals.details.hours')}: </span>{h.hours || '—'}</div>
            <div><span className="text-gray-500">{t('hospitals.details.lastUpdated')}: </span>{loadingInv ? t('hospitals.details.loading') : (lastVerified ? formatDateTime(lastVerified) : '—')}</div>
          </dl>
          {depts.length > 0 && (
            <div className="mt-3">
              <h3 className="font-semibold text-sm">{t('hospitals.details.departments')}</h3>
              <div className="flex gap-1 flex-wrap mt-1">{depts.map((d) => <span key={d} className="chip">{d}</span>)}</div>
            </div>
          )}
          {(h.services || []).length > 0 && (
            <div className="mt-3">
              <h3 className="font-semibold text-sm">{t('hospitals.details.services')}</h3>
              <div className="flex gap-1 flex-wrap mt-1">{(h.services || []).map((s) => <span key={s} className="chip">{s}</span>)}</div>
            </div>
          )}
          <div className="mt-4 flex gap-2 flex-wrap">
            {h.phone && <a className="btn btn-primary" href={`tel:${h.phone}`}>{t('hospitals.details.call')}</a>}
            {directionsUrl && <a className="btn btn-secondary" href={directionsUrl} target="_blank" rel="noreferrer">{t('hospitals.details.directions')}</a>}
            <Link to={`/hospitals/${h.id}/dashboard`} className="btn btn-outline">{t('hospitals.details.staffDashboard')}</Link>
            <Link to={`/hospitals/${h.id}/inventory`} className="btn btn-outline">{t('hospitals.details.inventory')}</Link>
          </div>
        </div>
        {h.lat && h.lng && <MapView markers={[{ lat: h.lat, lng: h.lng, label: h.name, kind: 'hospital' }]} center={[h.lat, h.lng]} zoom={14} />}
      </div>

      <h2 className="section-title mb-2">{t('hospitals.details.bloodInventory')}</h2>
      <p className="text-xs text-gray-500 mb-2">{t('hospitals.details.stockNote')}</p>
      {loadingInv ? (
        // Skeleton cards match the loaded blood-group cards (group + units +
        // status + verified line), so the grid doesn't jump on load.
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3 mb-4" role="status" aria-label={t('hospitals.details.loading')}>
          {[0, 1, 2, 3].map((i) => (
            <div key={i} className="card">
              <div className="skeleton h-6 w-12 mb-2" />
              <div className="skeleton h-4 w-20 mb-2" />
              <div className="skeleton h-4 w-16" />
            </div>
          ))}
        </div>
      ) : blood.length === 0 ? (
        <p className="text-sm text-gray-500 mb-4">{t('hospitals.details.noBlood')}</p>
      ) : (
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3 mb-4">
          {blood.map((b, i) => (
            <div key={i} className="card">
              <div className="font-bold text-red-700 text-lg">{b.blood_group}</div>
              <div className="text-sm">{b.units_available == null ? '—' : plural(b.units_available, t('common.unit'), t('common.units'))}</div>
              <StatusBadge status={b.status} />
              <div className="text-xs text-gray-500 mt-1">{t('hospitals.details.verified')}: {b.verified_at ? formatDateTime(b.verified_at) : t('hospitals.details.notVerified')}</div>
            </div>
          ))}
        </div>
      )}

      <h2 className="section-title mb-2">{t('hospitals.details.supplies')}</h2>
      {loadingInv ? (
        <div className="space-y-2" role="status" aria-label={t('hospitals.details.loading')}><div className="skeleton h-16" /><div className="skeleton h-16" /><div className="skeleton h-16" /></div>
      ) : supplies.length === 0 ? (
        <p className="text-sm text-gray-500">{t('hospitals.details.noSupplies')}</p>
      ) : (
        <div className="space-y-2">
          {supplies.map((s, i) => (
            <div key={i} className="card flex justify-between items-center gap-3 flex-wrap text-sm">
              <span className="font-semibold">{s.item_name}</span>
              <span className="text-gray-500">{s.category || ''} · qty {s.quantity ?? '—'}</span>
              <StatusBadge status={s.status} />
              <span className="text-xs text-gray-500">{t('hospitals.details.verified')}: {s.verified_at ? formatDateTime(s.verified_at) : t('hospitals.details.notVerified')}</span>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
