import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { marketplaceApi } from '../api'
import { useAuth } from '../auth'

export default function MarketplaceNew() {
  const { user, loading: authLoading } = useAuth()
  const navigate = useNavigate()
  const [form, setForm] = useState({ title: '', category: 'wheelchair', description: '', condition: 'good', city: 'Peshawar' })
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const set = (k: string, v: string) => setForm((f) => ({ ...f, [k]: v }))

  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    setBusy(true)
    setError('')
    try {
      const item = await marketplaceApi.createItem({ ...form, status: 'available' })
      navigate(`/marketplace/${item.id}`)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to list item')
    } finally {
      setBusy(false)
    }
  }

  if (authLoading) return <div className="space-y-2" role="status" aria-label="Loading"><div className="skeleton h-16" /><div className="skeleton h-16" /><div className="skeleton h-16" /></div>
  if (!user) return <p className="text-sm text-gray-600">Please <a href="/login">log in</a> to donate an item.</p>

  return (
    <div className="max-w-lg mx-auto">
      <h1 className="page-title mb-4">Donate a Medical Item</h1>
      <form onSubmit={submit} className="card flex flex-col gap-3">
        {error && <div className="alert alert-error">{error}</div>}
        <div><label className="label">Title</label><input className="input" required placeholder="e.g. Wheelchair, good condition" value={form.title} onChange={(e) => set('title', e.target.value)} /></div>
        <div><label className="label">Category</label>
          <select className="input" value={form.category} onChange={(e) => set('category', e.target.value)}>
            <option value="wheelchair">Wheelchair</option>
            <option value="oxygen">Oxygen equipment</option>
            <option value="crutches">Crutches</option>
            <option value="hospital_bed">Hospital bed</option>
            <option value="other">Other</option>
          </select>
        </div>
        <div><label className="label">Description</label><textarea className="input" rows={3} value={form.description} onChange={(e) => set('description', e.target.value)} /></div>
        <div><label className="label">Condition</label>
          <select className="input" value={form.condition} onChange={(e) => set('condition', e.target.value)}>
            <option value="new">New</option><option value="good">Good</option><option value="used">Used</option>
          </select>
        </div>
        <div><label className="label">City</label><input className="input" value={form.city} onChange={(e) => set('city', e.target.value)} /></div>
        <button className="btn btn-primary" disabled={busy}>{busy ? 'Listing…' : 'List item'}</button>
      </form>
    </div>
  )
}
