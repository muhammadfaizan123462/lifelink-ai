import { useState } from 'react'
import { Link } from 'react-router-dom'
import { bloodApi, BloodDonor, formatDate } from '../api'
import { BloodDisclaimer } from '../components/BloodDisclaimer'
import MapView, { MapMarker } from '../components/MapView'
import EmptyState from '../components/EmptyState'
import { StatusBadge } from '../components/Badge'

const GROUPS = ['A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-']
const PESH = { lat: 34.008, lng: 71.578 }

export default function FindDonors() {
  const [group, setGroup] = useState('O+')
  const [city, setCity] = useState('Peshawar')
  const [results, setResults] = useState<BloodDonor[] | null>(null)
  // City the results actually belong to — captured at search time, so the
  // heading stays correct even if the user edits the input afterwards.
  const [searchedCity, setSearchedCity] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const search = async (e?: React.FormEvent) => {
    e?.preventDefault()
    setError('')
    setBusy(true)
    try {
      const res = await bloodApi.listDonors({ blood_group: group, city, lat: String(PESH.lat), lng: String(PESH.lng), radius_km: '50' })
      setResults(res)
      setSearchedCity(city)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Search failed')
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
      .map((d) => ({ lat: d.lat!, lng: d.lng!, label: `${d.full_name || d.name || 'Donor'} — ${d.blood_group}`, kind: 'donor' as const })),
    ...(results !== null
      ? [{ lat: PESH.lat, lng: PESH.lng, label: `Searched location: ${searchedCity || city}`, kind: 'place' as const }]
      : []),
  ]

  return (
    <div>
      <h1 className="page-title mb-4">Find Donors</h1>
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
      {error && <div className="alert alert-error mb-4">{error}</div>}
      {busy && <div className="space-y-2 mb-4" role="status" aria-label="Searching for donors"><div className="skeleton h-16" /><div className="skeleton h-16" /></div>}
      {results !== null && !busy && (
        <>
          <div className="mb-4"><MapView markers={markers} center={[PESH.lat, PESH.lng]} zoom={11} /></div>
          <h2 className="section-title mb-3">
            Donors near {searchedCity || city}{results.length > 0 ? ` (${results.length})` : ''}
          </h2>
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
                      {d.last_donation_date ? ` · last donation ${formatDate(d.last_donation_date)}` : ''}
                    </div>
                    <p className="text-xs text-gray-500">Contact details are private — contact donors through a blood request.</p>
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
