import { useEffect, useState } from 'react'
import { useParams } from 'react-router-dom'
import { marketplaceApi, formatDate, type MarketplaceItem as MarketplaceItemType, MarketplaceRequestItem } from '../api'
import { useAuth } from '../auth'
import { useLang } from '../i18n'
import { StatusBadge } from '../components/Badge'
import LoadError from '../components/LoadError'
import { ItemPhotoPlaceholder } from './Marketplace'

export default function MarketplaceItem() {
  const { id } = useParams()
  const { user } = useAuth()
  const { t } = useLang()
  const [item, setItem] = useState<MarketplaceItemType | null>(null)
  const [message, setMessage] = useState('')
  const [myRequests, setMyRequests] = useState<MarketplaceRequestItem[]>([])
  const [error, setError] = useState('')
  const [msg, setMsg] = useState('')

  const load = async () => {
    if (!id) return
    try {
      setItem(await marketplaceApi.getItem(id))
    } catch (err) {
      setError(err instanceof Error ? err.message : t('common.loadError'))
    }
    if (user) {
      marketplaceApi.myRequests().then((r) => setMyRequests(r.filter((x) => String(x.item_id) === String(id)))).catch(() => {})
    }
  }
  useEffect(() => { load() }, [id, user?.id])

  const request = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!id) return
    try {
      await marketplaceApi.requestItem(id, { message })
      setMsg(t('marketplace.item.requestSent'))
      load()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Request failed')
    }
  }

  const act = async (reqId: number, fn: (id: number) => Promise<unknown>, label: string) => {
    try {
      await fn(reqId)
      setMsg(label)
      load()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Action failed')
    }
  }

  if (error && !item) return <LoadError message={error} onRetry={load} />
  if (!item) return <div className="card" role="status" aria-label={t('marketplace.item.loading')}><div className="skeleton h-6 w-1/2 mb-3" /><div className="skeleton h-4 w-full mb-2" /><div className="skeleton h-4 w-3/4" /></div>

  const isDonor = user && item.donor_id === user.id
  const conditionKey = item.condition ? `marketplace.condition.${item.condition.toLowerCase()}` : ''
  const conditionLabel = conditionKey && t(conditionKey) !== conditionKey ? t(conditionKey) : (item.condition || '')

  return (
    <div className="max-w-2xl mx-auto">
      <div className="mb-4 overflow-hidden rounded-xl border border-gray-200 bg-white shadow-sm">
        {item.image_url ? (
          <img src={item.image_url} alt={item.title} className="w-full h-56 object-cover" />
        ) : (
          <ItemPhotoPlaceholder label={t('marketplace.item.noPhoto')} />
        )}
        <div className="p-4">
          <div className="flex gap-2 items-center flex-wrap">
            <h1 className="page-title">{item.title}</h1>
            <StatusBadge status={item.status} />
          </div>
          <p className="text-sm text-gray-500">{item.category}{conditionLabel ? ` · ${conditionLabel}` : ''}{item.city ? ` · ${item.city}` : ''}</p>
          <p className="text-gray-700 mt-3">{item.description || ''}</p>
          <p className="text-sm text-gray-500 mt-2">{t('marketplace.item.donatedBy')}: {item.donor_name || t('marketplace.item.communityMember')}</p>
          <p className="text-xs text-gray-500 mt-3">{t('marketplace.item.safetyNote')}</p>
        </div>
      </div>
      {error && <div className="alert alert-error mb-3">{error}</div>}
      {msg && <div className="alert alert-success mb-3">{msg}</div>}

      {/* Phase 2 safeguard: the donor can mark an item as given away
          directly (given to someone outside the app), so it leaves the
          available list instead of lingering. */}
      {isDonor && item.status === 'available' && (
        <button
          className="btn btn-outline mb-4"
          onClick={async () => {
            try {
              await marketplaceApi.markGiven(item.id)
              setMsg(t('marketplace.item.markedGiven'))
              load()
            } catch (err) {
              setError(err instanceof Error ? err.message : t('common.loadError'))
            }
          }}
        >
          {t('marketplace.item.markGiven')}
        </button>
      )}

      {user && !isDonor && item.status === 'available' && (
        <form onSubmit={request} className="card mb-4">
          <h2 className="font-semibold mb-2">{t('marketplace.item.requestTitle')}</h2>
          <textarea className="input mb-2" rows={3} placeholder={t('marketplace.item.requestPlaceholder')} value={message} onChange={(e) => setMessage(e.target.value)} />
          <button className="btn btn-primary">{t('marketplace.item.sendRequest')}</button>
        </form>
      )}

      {myRequests.length > 0 && (
        <div className="card">
          <h2 className="font-semibold mb-2">{t('marketplace.item.requestsTitle')}</h2>
          {myRequests.map((r) => (
            <div key={r.id} className="border border-gray-200 rounded-lg p-3 text-sm mb-2 flex justify-between gap-2 flex-wrap">
              <span>{t('marketplace.item.requestLabel')} #{r.id} — <StatusBadge status={r.status} /> {r.handover_status ? `· ${t('marketplace.item.handover')}: ${r.handover_status}` : ''}{r.handover_at ? ` · ${formatDate(r.handover_at)}` : ''}{r.message ? ` · “${r.message}”` : ''}</span>
              {isDonor && (
                <span className="flex gap-1">
                  {r.status === 'pending' && (
                    <>
                      <button className="btn btn-outline btn-sm" onClick={() => act(r.id, marketplaceApi.acceptRequest, t('marketplace.item.accepted'))}>{t('marketplace.item.accept')}</button>
                      <button className="btn btn-outline btn-sm" onClick={() => act(r.id, marketplaceApi.declineRequest, t('marketplace.item.declined'))}>{t('marketplace.item.decline')}</button>
                    </>
                  )}
                  {r.status === 'accepted' && (
                    <button className="btn btn-primary btn-sm" onClick={() => act(r.id, marketplaceApi.completeRequest, t('marketplace.item.completed'))}>{t('marketplace.item.completeHandover')}</button>
                  )}
                </span>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
