import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { hospitalApi, Hospital, InventoryItem } from '../api'
import MapView from '../components/MapView'
import { DemoBadge, StatusBadge } from '../components/Badge'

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
  const [h, setH] = useState<Hospital | null>(null)
  const [inv, setInv] = useState<Inv | null>(null)
  const [error, setError] = useState('')

  useEffect(() => {
    if (!id) return
    hospitalApi.get(id).then(setH).catch((e) => setError(e instanceof Error ? e.message : 'Failed to load'))
    hospitalApi.inventory(id).then(setInv).catch(() => {})
  }, [id])

  if (error && !h) return <div className="bg-red-50 text-red-700 text-sm p-3 rounded">{error}</div>
  if (!h) return <p className="text-gray-500">Loading…</p>

  const { blood, supplies } = asLists(inv)
  const depts = (h.departments || []).map((d) => (typeof d === 'string' ? d : d.name))

  return (
    <div>
      <h1 className="text-2xl font-bold mb-1">{h.name}</h1>
      <div className="flex gap-2 flex-wrap mb-4">
        {h.is_verified ? <StatusBadge status="verified" /> : <StatusBadge status={h.verification_status || 'pending'} />}
        {h.has_blood_bank && <StatusBadge status="Blood bank" />}
        {h.is_demo && <DemoBadge />}
      </div>
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-4">
        <div className="card">
          <h2 className="font-semibold mb-2">Directory info</h2>
          <dl className="text-sm space-y-1">
            <div><span className="text-gray-500">Address: </span>{h.address || '—'}</div>
            <div><span className="text-gray-500">City: </span>{h.city}</div>
            <div><span className="text-gray-500">Phone: </span>{h.phone || '—'}</div>
            <div><span className="text-gray-500">Emergency phone: </span>{h.emergency_phone || '—'}</div>
            <div><span className="text-gray-500">Hours: </span>{h.hours || '—'}</div>
            <div><span className="text-gray-500">Last updated: </span>{h.last_updated_at || '—'}</div>
          </dl>
          {depts.length > 0 && (
            <div className="mt-3">
              <h3 className="font-semibold text-sm">Departments</h3>
              <div className="flex gap-1 flex-wrap mt-1">{depts.map((d) => <span key={d} className="bg-gray-100 text-xs px-2 py-1 rounded">{d}</span>)}</div>
            </div>
          )}
          {(h.services || []).length > 0 && (
            <div className="mt-3">
              <h3 className="font-semibold text-sm">Services</h3>
              <div className="flex gap-1 flex-wrap mt-1">{(h.services || []).map((s) => <span key={s} className="bg-teal-50 text-teal-800 text-xs px-2 py-1 rounded">{s}</span>)}</div>
            </div>
          )}
          <div className="mt-4 flex gap-2 flex-wrap">
            <Link to={`/hospitals/${h.id}/dashboard`} className="btn btn-outline">Staff dashboard</Link>
            <Link to={`/hospitals/${h.id}/inventory`} className="btn btn-outline">Inventory</Link>
          </div>
        </div>
        {h.lat && h.lng && <MapView markers={[{ lat: h.lat, lng: h.lng, label: h.name }]} center={[h.lat, h.lng]} zoom={14} />}
      </div>

      <h2 className="text-xl font-bold mb-2">Blood inventory</h2>
      <p className="text-xs text-gray-500 mb-2">Stock is only shown as reported by hospital staff, with the time it was verified. Unconfirmed means it has not been verified.</p>
      {blood.length === 0 ? (
        <p className="text-sm text-gray-500 mb-4">No blood inventory reported for this hospital.</p>
      ) : (
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3 mb-4">
          {blood.map((b, i) => (
            <div key={i} className="card">
              <div className="font-bold text-red-700 text-lg">{b.blood_group}</div>
              <div className="text-sm">{b.units_available ?? '—'} units</div>
              <StatusBadge status={b.status} />
              <div className="text-xs text-gray-500 mt-1">Verified: {b.verified_at || 'not verified'}</div>
            </div>
          ))}
        </div>
      )}

      <h2 className="text-xl font-bold mb-2">Medical supplies</h2>
      {supplies.length === 0 ? (
        <p className="text-sm text-gray-500">No supplies reported for this hospital.</p>
      ) : (
        <div className="space-y-2">
          {supplies.map((s, i) => (
            <div key={i} className="card flex justify-between items-center gap-3 flex-wrap text-sm">
              <span className="font-semibold">{s.item_name}</span>
              <span className="text-gray-500">{s.category || ''} · qty {s.quantity ?? '—'}</span>
              <StatusBadge status={s.status} />
              <span className="text-xs text-gray-500">Verified: {s.verified_at || 'not verified'}</span>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
