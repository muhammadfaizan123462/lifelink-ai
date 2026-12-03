import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { marketplaceApi, MarketplaceItem } from '../api'
import { useLang } from '../i18n'
import EmptyState from '../components/EmptyState'
import LoadError from '../components/LoadError'
import { StatusBadge } from '../components/Badge'
import PageHeader from '../components/PageHeader'

const CONDITIONS = ['new', 'good', 'used'] as const
const STATUSES = ['available', 'reserved', 'donated'] as const

/** Neutral placeholder for items with no photo — never a fake photo, and
 * nothing that implies the item was inspected. */
export function ItemPhotoPlaceholder({ label }: { label: string }) {
  return (
    <div className="w-full h-40 bg-gray-100 flex flex-col items-center justify-center gap-2 text-gray-400" aria-hidden="true">
      <svg width="40" height="40" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
        <path d="M21 8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16Z" />
        <path d="m3.3 7 8.7 5 8.7-5" />
        <path d="M12 22V12" />
      </svg>
      <span className="text-xs font-medium">{label}</span>
    </div>
  )
}

export default function Marketplace() {
  const { t } = useLang()
  const [items, setItems] = useState<MarketplaceItem[]>([])
  const [category, setCategory] = useState('')
  const [city, setCity] = useState('')
  const [condition, setCondition] = useState('')
  const [status, setStatus] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)

  const load = async () => {
    setLoading(true)
    setError('')
    try {
      // The backend list endpoint accepts a status param, so status is
      // filtered server-side (same as category and city).
      const params: Record<string, string> = {}
      if (category) params.category = category
      if (city) params.city = city
      if (status) params.status = status
      setItems(await marketplaceApi.items(params))
    } catch (err) {
      setError(err instanceof Error ? err.message : t('common.loadError'))
    } finally {
      setLoading(false)
    }
  }
  useEffect(() => { load() }, [])

  // Condition is NOT a backend filter on the list endpoint, so it is applied
  // client-side to the fetched items.
  const visible = condition ? items.filter((it) => (it.condition || '').toLowerCase() === condition) : items

  const conditionLabel = (c?: string) => {
    if (!c) return ''
    const key = `marketplace.condition.${c.toLowerCase()}`
    const label = t(key)
    return label === key ? c : label
  }

  return (
    <div>
      <PageHeader
        title={t('marketplace.list.title')}
        sub={t('marketplace.list.sub')}
        actions={<Link to="/marketplace/new" className="btn btn-primary">{t('marketplace.list.donate')}</Link>}
      />
      <div className="card flex gap-3 flex-wrap items-end mb-4">
        <div><label className="label">{t('marketplace.list.category')}</label>
          <input className="input" placeholder={t('marketplace.list.categoryPlaceholder')} value={category} onChange={(e) => setCategory(e.target.value)} />
        </div>
        <div><label className="label">{t('marketplace.list.city')}</label><input className="input" placeholder={t('marketplace.list.cityPlaceholder')} value={city} onChange={(e) => setCity(e.target.value)} /></div>
        <div><label className="label">{t('marketplace.list.condition')}</label>
          <select className="input" value={condition} onChange={(e) => setCondition(e.target.value)}>
            <option value="">{t('marketplace.list.conditionAll')}</option>
            {CONDITIONS.map((c) => <option key={c} value={c}>{conditionLabel(c)}</option>)}
          </select>
        </div>
        <div><label className="label">{t('marketplace.list.status')}</label>
          <select className="input" value={status} onChange={(e) => setStatus(e.target.value)}>
            <option value="">{t('marketplace.list.statusAll')}</option>
            {STATUSES.map((s) => <option key={s} value={s}>{t(`marketplace.list.status${s[0].toUpperCase()}${s.slice(1)}`)}</option>)}
          </select>
        </div>
        <button className="btn btn-primary" onClick={load}>{t('marketplace.list.filter')}</button>
      </div>
      <p className="text-xs text-gray-500 mb-4">{t('marketplace.list.safetyNote')}</p>
      {error && <div className="mb-4"><LoadError message={error} onRetry={load} /></div>}
      {loading ? (
        <div className="space-y-2" role="status" aria-label={t('marketplace.list.loading')}><div className="skeleton h-16" /><div className="skeleton h-16" /><div className="skeleton h-16" /></div>
      ) : visible.length === 0 ? (
        <EmptyState title={t('marketplace.list.noItems')} body={t('marketplace.list.noItemsBody')} action={<Link to="/marketplace/new" className="btn btn-primary">{t('marketplace.list.donateItem')}</Link>} />
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {visible.map((it) => (
            <Link key={it.id} to={`/marketplace/${it.id}`} className="card-link block no-underline overflow-hidden rounded-xl border border-gray-200 bg-white shadow-sm">
              {it.image_url ? (
                <img src={it.image_url} alt={it.title} className="w-full h-40 object-cover" />
              ) : (
                <ItemPhotoPlaceholder label={t('marketplace.list.noPhoto')} />
              )}
              <div className="p-4">
                <div className="flex gap-2 items-center flex-wrap">
                  <span className="font-semibold text-gray-900">{it.title}</span>
                  <StatusBadge status={it.status} />
                </div>
                <p className="text-sm text-gray-500 mt-1">{it.category}{conditionLabel(it.condition) ? ` · ${conditionLabel(it.condition)}` : ''}{it.city ? ` · ${it.city}` : ''}</p>
                <p className="text-sm text-gray-700 mt-1 line-clamp-2">{it.description || ''}</p>
              </div>
            </Link>
          ))}
        </div>
      )}
    </div>
  )
}
