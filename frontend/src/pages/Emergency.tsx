import { useEffect, useState } from 'react'
import { emergencyApi, formatDateTime, hospitalApi, EmergencyRequest, Hospital } from '../api'
import { useAuth } from '../auth'
import { StatusBadge } from '../components/Badge'
import EmptyState from '../components/EmptyState'

export default function Emergency() {
  const { user, loading: authLoading } = useAuth()
  const [list, setList] = useState<EmergencyRequest[]>([])
  const [loading, setLoading] = useState(true)
  const [hospitals, setHospitals] = useState<Hospital[]>([])
  const [form, setForm] = useState({
    emergency_type: 'blood_needed', patient_location: '', hospital_id: '', hospital_name: '',
    blood_group: '', units: 1, supply_needed: '', contact_person: '', contact_phone: '',
    urgency: 'critical', instructions: '',
  })
  const [error, setError] = useState('')
  const [msg, setMsg] = useState('')
  const [busy, setBusy] = useState(false)
  const set = (k: string, v: string | number) => setForm((f) => ({ ...f, [k]: v }))

  const load = () => {
    setLoading(true)
    emergencyApi.list({}).then(setList).catch(() => {}).finally(() => setLoading(false))
    hospitalApi.list({}).then(setHospitals).catch(() => {})
  }
  useEffect(load, [])

  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    setMsg('')
    setBusy(true)
    try {
      const hospital = hospitals.find((h) => String(h.id) === form.hospital_id)
      await emergencyApi.create({
        ...form,
        units: Number(form.units),
        hospital_id: form.hospital_id ? Number(form.hospital_id) : undefined,
        hospital_name: hospital?.name || form.hospital_name || undefined,
        blood_group: form.blood_group || undefined,
        lat: 34.008,
        lng: 71.578,
      })
      setMsg('Emergency request created. Hospital staff have been notified in-app.')
      load()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to create emergency request')
    } finally {
      setBusy(false)
    }
  }

  const setStatus = async (id: number, status: string) => {
    try {
      await emergencyApi.setStatus(id, { status })
      load()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to update status')
    }
  }

  return (
    <div>
      <h1 className="page-title mb-4">Emergency Assistance</h1>
      <div className="bg-brand-700 text-white rounded-xl p-5 mb-4">
        <p className="font-bold">LifeLink AI is NOT an emergency service and does not replace emergency medical care.</p>
        <p className="text-sm text-red-100 mt-1">If someone is in immediate danger, call your local emergency number first. This form only alerts nearby hospitals and volunteers inside the app.</p>
      </div>
      {error && <div className="alert alert-error mb-3">{error}</div>}
      {msg && <div className="alert alert-success mb-3">{msg}</div>}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <form onSubmit={submit} className="card flex flex-col gap-3">
          <h2 className="font-semibold">Create an emergency request</h2>
          {!authLoading && !user && <p className="alert alert-warning">You need to be logged in to create a request.</p>}
          <div><label className="label">Emergency type</label>
            <select className="input" value={form.emergency_type} onChange={(e) => set('emergency_type', e.target.value)}>
              <option value="blood_needed">Blood needed</option>
              <option value="oxygen_needed">Oxygen needed</option>
              <option value="equipment_needed">Equipment needed</option>
              <option value="transport">Transport / ambulance help</option>
              <option value="other">Other</option>
            </select>
          </div>
          <div><label className="label">Patient location</label><input className="input" required value={form.patient_location} onChange={(e) => set('patient_location', e.target.value)} placeholder="e.g. Lady Reading Hospital, Emergency Ward" /></div>
          <div><label className="label">Hospital (optional)</label>
            <select className="input" value={form.hospital_id} onChange={(e) => set('hospital_id', e.target.value)}>
              <option value="">Select…</option>
              {hospitals.map((h) => <option key={h.id} value={h.id}>{h.name}</option>)}
            </select>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div><label className="label">Blood group (if any)</label><input className="input" value={form.blood_group} onChange={(e) => set('blood_group', e.target.value)} placeholder="O+" /></div>
            <div><label className="label">Units</label><input className="input" type="number" min={1} value={form.units} onChange={(e) => set('units', Number(e.target.value))} /></div>
          </div>
          <div><label className="label">Supply needed</label><input className="input" value={form.supply_needed} onChange={(e) => set('supply_needed', e.target.value)} placeholder="e.g. oxygen cylinder" /></div>
          <div><label className="label">Contact person</label><input className="input" required value={form.contact_person} onChange={(e) => set('contact_person', e.target.value)} /></div>
          <div><label className="label">Contact phone</label><input className="input" value={form.contact_phone} onChange={(e) => set('contact_phone', e.target.value)} /></div>
          <div><label className="label">Instructions</label><textarea className="input" value={form.instructions} onChange={(e) => set('instructions', e.target.value)} /></div>
          <button className="btn btn-primary" disabled={busy || !user}>{busy ? 'Sending…' : 'Send emergency request'}</button>
        </form>
        <div>
          <h2 className="font-semibold mb-2">Open emergency requests</h2>
          {loading ? (
            <div className="space-y-2" role="status" aria-label="Loading"><div className="skeleton h-16" /><div className="skeleton h-16" /><div className="skeleton h-16" /></div>
          ) : list.length === 0 ? (
            <EmptyState title="No emergency requests" />
          ) : (
            <div className="space-y-2">
              {list.map((r) => (
                <div key={r.id} className="card text-sm">
                  <div className="flex gap-2 flex-wrap items-center">
                    <span className="font-semibold">{r.emergency_type.replace(/_/g, ' ')}</span>
                    <StatusBadge status={r.status} /> <StatusBadge status={r.urgency || 'critical'} />
                  </div>
                  <p className="text-gray-500 mt-1">{r.patient_location || ''}{r.hospital_name ? ` · ${r.hospital_name}` : ''}{r.blood_group ? ` · ${r.blood_group}` : ''}{r.created_at ? ` · ${formatDateTime(r.created_at)}` : ''}</p>
                  {r.instructions && <p className="text-gray-600">{r.instructions}</p>}
                  {(user?.role === 'hospital_staff' || user?.role === 'admin' || user?.is_admin) && r.status === 'open' && (
                    <div className="flex gap-2 mt-2">
                      <button className="btn btn-outline btn-sm" onClick={() => setStatus(r.id, 'dispatched')}>Mark dispatched</button>
                      <button className="btn btn-outline btn-sm" onClick={() => setStatus(r.id, 'resolved')}>Mark resolved</button>
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
