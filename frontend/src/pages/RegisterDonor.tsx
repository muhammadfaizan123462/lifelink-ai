import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { bloodApi } from '../api'
import { BloodDisclaimer } from '../components/BloodDisclaimer'
import { useAuth } from '../auth'

const GROUPS = ['A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-']

export default function RegisterDonor() {
  const { user, loading: authLoading } = useAuth()
  const navigate = useNavigate()
  const [form, setForm] = useState({
    full_name: user?.name || '',
    blood_group: 'O+',
    city: user?.city || 'Peshawar',
    lat: '34.0080',
    lng: '71.5780',
    contact_preference: 'app',
    availability_status: 'available',
    last_donation_date: '',
    consent_to_requests: true,
  })
  const [error, setError] = useState('')
  const [done, setDone] = useState('')
  const [busy, setBusy] = useState(false)
  const set = (k: string, v: string | boolean) => setForm((f) => ({ ...f, [k]: v }))

  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    setBusy(true)
    try {
      await bloodApi.registerDonor({
        ...form,
        lat: parseFloat(form.lat) || undefined,
        lng: parseFloat(form.lng) || undefined,
        last_donation_date: form.last_donation_date || undefined,
      })
      setDone('Donor profile saved. You can now receive matched blood requests in the app.')
      setTimeout(() => navigate('/blood'), 1200)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to save donor profile')
    } finally {
      setBusy(false)
    }
  }

  if (authLoading) return <div className="space-y-2" role="status" aria-label="Loading"><div className="skeleton h-16" /><div className="skeleton h-16" /><div className="skeleton h-16" /></div>
  if (!user) return <p className="text-sm text-gray-600">Please <a href="/login">log in</a> to register as a donor.</p>

  return (
    <div className="max-w-lg mx-auto">
      <h1 className="page-title mb-4">Register as a Blood Donor</h1>
      <BloodDisclaimer />
      <form onSubmit={submit} className="card flex flex-col gap-3">
        {error && <div className="alert alert-error">{error}</div>}
        {done && <div className="alert alert-success">{done}</div>}
        <div><label className="label">Full name</label><input className="input" required value={form.full_name} onChange={(e) => set('full_name', e.target.value)} /></div>
        <div><label className="label">Blood group</label>
          <select className="input" value={form.blood_group} onChange={(e) => set('blood_group', e.target.value)}>
            {GROUPS.map((g) => <option key={g} value={g}>{g}</option>)}
          </select>
        </div>
        <div><label className="label">City</label><input className="input" required value={form.city} onChange={(e) => set('city', e.target.value)} /></div>
        <div className="grid grid-cols-2 gap-3">
          <div><label className="label">Latitude</label><input className="input" value={form.lat} onChange={(e) => set('lat', e.target.value)} /></div>
          <div><label className="label">Longitude</label><input className="input" value={form.lng} onChange={(e) => set('lng', e.target.value)} /></div>
        </div>
        <div><label className="label">Contact preference</label>
          <select className="input" value={form.contact_preference} onChange={(e) => set('contact_preference', e.target.value)}>
            <option value="app">In-app only</option>
            <option value="phone">Phone</option>
            <option value="email">Email</option>
          </select>
          <p className="text-xs text-gray-500 mt-1">Your phone and email are never shown publicly — only to matched donors through the app.</p>
        </div>
        <div><label className="label">Availability</label>
          <select className="input" value={form.availability_status} onChange={(e) => set('availability_status', e.target.value)}>
            <option value="available">Available</option>
            <option value="unavailable">Unavailable</option>
          </select>
        </div>
        <div><label className="label">Last donation date (optional)</label><input className="input" type="date" value={form.last_donation_date} onChange={(e) => set('last_donation_date', e.target.value)} /></div>
        <label className="text-sm flex gap-2 items-center">
          <input type="checkbox" checked={form.consent_to_requests} onChange={(e) => set('consent_to_requests', e.target.checked)} />
          I consent to receive blood requests in the app
        </label>
        <button className="btn btn-primary" disabled={busy}>{busy ? 'Saving…' : 'Save donor profile'}</button>
      </form>
    </div>
  )
}
