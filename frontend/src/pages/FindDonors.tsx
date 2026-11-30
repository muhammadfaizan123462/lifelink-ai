import { useState } from 'react'
import { Link } from 'react-router-dom'
import { bloodApi, BloodDonor } from '../api'
import { BloodDisclaimer } from '../components/BloodDisclaimer'
import MapView from '../components/MapView'
import EmptyState from '../components/EmptyState'
import { StatusBadge } from '../components/Badge'

const GROUPS = ['A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-']
const PESH = { lat: 34.008, lng: 71.578 }

export default function FindDonors() {
  const [group, setGroup] = useState('O+')
  const [city, setCity] = useState('Peshawar')
  const [results, setResults] = useState<BloodDonor[] | null>(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const search = async (e?: React.FormEvent) => {
    e?.preventDefault()
    setError('')
    setBusy(true)
    try {
      const res = await bloodApi.listDonors({ blood_group: group, city, lat: String(PESH.lat), lng: String(PESH.lng), radius_km: '50' })
      setResults(res)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Search failed')
    } finally {
      setBusy(false)
    }
  }

  const markers = (results || []).filter((d) => d.lat && d.lng).map((d) => ({ lat: d.lat!, lng: d.lng!, label: `${d.full_name || d.name || 'Donor'} — ${d.blood_group}` }))

  return (
    <div>
      <h1 className="text-2xl font-bold mb-4">Find Donors</h1>
      <BloodDisclaimer />
      <form onSubmit={search} className="card flex gap-3 flex-wrap items-end mb-4">
        <div><label className="label">Blood group</label>
          <select className="input" value={group} onChange={(e) => setGroup(e.target.value)}>
            {GROUPS.map((g) => <option key={g} value={g}>{g}</option>)}
          </select>
        </div>
        <div><label className="label">City</label><input className="input" value={city} onChange={(e) => setCity(e.target.value)} /></div>
        <button className="btn btn-primary" disabled={busy}>{busy ? 'Searching…' : 'Search'}</button>
      </form>
      {error && <div className="bg-red-50 text-red-700 text-sm p-2 rounded mb-4">{error}</div>}
      {results !== null && (
        <>
          <div className="mb-4"><MapView markers={markers} center={[PESH.lat, PESH.lng]} zoom={11} /></div>
          {results.length === 0 ? (
            <EmptyState title="No donors found" body="Try another blood group or city." />
          ) : (
            <div className="space-y-2">
              {results.map((d, i) => (
                <div key={d.id || i} className="card flex justify-between items-center gap-3 flex-wrap">
                  <div>
                    <span className="font-bold text-red-700">{d.blood_group}</span>{' '}
                    <span className="font-semibold">{d.full_name || d.name || 'Donor'}</span>{' '}
                    <StatusBadge status={d.availability_status || 'available'} />
                    <div className="text-sm text-gray-500">
                      {d.city}
                      {d.distance_km !== undefined && d.distance_km !== null ? ` · ${Number(d.distance_km).toFixed(1)} km away` : ''}
                      {d.last_donation_date ? ` · last donation ${d.last_donation_date}` : ''}
                    </div>
                    <p className="text-xs text-gray-400">Contact details are private — contact donors through a blood request.</p>
                  </div>
                  <Link to="/blood/request" className="btn btn-outline">Contact via request</Link>
                </div>
              ))}
            </div>
          )}
        </>
      )}
    </div>
  )
}
