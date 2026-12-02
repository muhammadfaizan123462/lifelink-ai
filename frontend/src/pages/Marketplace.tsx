import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { marketplaceApi, MarketplaceItem } from '../api'
import EmptyState from '../components/EmptyState'
import { StatusBadge } from '../components/Badge'
import PageHeader from '../components/PageHeader'

export default function Marketplace() {
  const [items, setItems] = useState<MarketplaceItem[]>([])
  const [category, setCategory] = useState('')
  const [city, setCity] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)

  const load = async () => {
    setLoading(true)
    try {
      const params: Record<string, string> = { status: 'available' }
      if (category) params.category = category
      if (city) params.city = city
      setItems(await marketplaceApi.items(params))
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load items')
    } finally {
      setLoading(false)
    }
  }
  useEffect(() => { load() }, [])

  return (
    <div>
      <PageHeader
        title="Marketplace — Donated Medical Items"
        actions={<Link to="/marketplace/new" className="btn btn-primary">Donate an Item</Link>}
      />
      <div className="card flex gap-3 flex-wrap items-end mb-4">
        <div><label className="label">Category</label>
          <input className="input" placeholder="e.g. wheelchair" value={category} onChange={(e) => setCategory(e.target.value)} />
        </div>
        <div><label className="label">City</label><input className="input" placeholder="Peshawar" value={city} onChange={(e) => setCity(e.target.value)} /></div>
        <button className="btn btn-primary" onClick={load}>Filter</button>
      </div>
      {error && <div className="alert alert-error mb-4">{error}</div>}
      {loading ? (
        <div className="space-y-2" role="status" aria-label="Loading"><div className="skeleton h-16" /><div className="skeleton h-16" /><div className="skeleton h-16" /></div>
      ) : items.length === 0 ? (
        <EmptyState title="No items available" body="Donated medical items will appear here." action={<Link to="/marketplace/new" className="btn btn-primary">Donate an item</Link>} />
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {items.map((it) => (
            <Link key={it.id} to={`/marketplace/${it.id}`} className="card card-link block no-underline">
              <div className="flex gap-2 items-center flex-wrap">
                <span className="font-semibold text-gray-900">{it.title}</span>
                <StatusBadge status={it.status} />
              </div>
              <p className="text-sm text-gray-500 mt-1">{it.category} · {it.condition || ''} · {it.city || ''}</p>
              <p className="text-sm text-gray-700 mt-1 line-clamp-2">{it.description || ''}</p>
            </Link>
          ))}
        </div>
      )}
    </div>
  )
}
