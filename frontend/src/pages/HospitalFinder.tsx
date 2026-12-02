import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { hospitalApi, Hospital } from '../api'
import MapView from '../components/MapView'
import EmptyState from '../components/EmptyState'
import { StatusBadge } from '../components/Badge'

export default function HospitalFinder() {
  const [hospitals, setHospitals] = useState<Hospital[]>([])
  const [city, setCity] = useState('')
  const [verifiedOnly, setVerifiedOnly] = useState(false)
  const [bloodBankOnly, setBloodBankOnly] = useState(false)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)

  const load = async () => {
    setLoading(true)
    try {
      const params: Record<string, string> = {}
      if (city) params.city = city
      if (verifiedOnly) params.verified = 'true'
      if (bloodBankOnly) params.has_blood_bank = 'true'
      setHospitals(await hospitalApi.list(params))
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load hospitals')
    } finally {
      setLoading(false)
    }
  }
  useEffect(() => { load() }, [])

  const markers = hospitals.filter((h) => h.lat && h.lng).map((h) => ({ lat: h.lat!, lng: h.lng!, label: `${h.name} — ${h.city}` }))

  return (
    <div>
      <h1 className="page-title mb-4">Find Hospitals</h1>
      <div className="card flex gap-3 flex-wrap items-end mb-4">
        <div><label className="label">City</label><input className="input" placeholder="Peshawar" value={city} onChange={(e) => setCity(e.target.value)} /></div>
        <label className="text-sm flex gap-1 items-center"><input type="checkbox" checked={verifiedOnly} onChange={(e) => setVerifiedOnly(e.target.checked)} /> Verified only</label>
        <label className="text-sm flex gap-1 items-center"><input type="checkbox" checked={bloodBankOnly} onChange={(e) => setBloodBankOnly(e.target.checked)} /> Has blood bank</label>
        <button className="btn btn-primary" onClick={load}>Search</button>
      </div>
      {error && <div className="alert alert-error mb-4">{error}</div>}
      <div className="mb-4"><MapView markers={markers} center={[34.008, 71.578]} zoom={11} /></div>
      {loading ? (
        <div className="space-y-2" role="status" aria-label="Loading"><div className="skeleton h-16" /><div className="skeleton h-16" /><div className="skeleton h-16" /></div>
      ) : hospitals.length === 0 ? (
        <EmptyState title="No hospitals found" body="Try clearing the filters." />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {hospitals.map((h) => (
            <Link key={h.id} to={`/hospitals/${h.id}`} className="card card-link block no-underline">
              <div className="flex gap-2 items-center flex-wrap">
                <span className="font-semibold text-gray-900">{h.name}</span>
                {h.is_verified && <StatusBadge status="verified" />}
                {h.verification_status === 'pending' && <StatusBadge status="pending" />}
              </div>
              <p className="text-sm text-gray-500 mt-1">{h.address || ''} · {h.city}</p>
              <p className="text-sm text-gray-500">{h.phone || ''}{h.has_blood_bank ? ' · Blood bank available' : ''}</p>
            </Link>
          ))}
        </div>
      )}
    </div>
  )
}
