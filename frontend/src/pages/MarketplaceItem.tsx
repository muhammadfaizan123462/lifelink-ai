import { useEffect, useState } from 'react'
import { useParams } from 'react-router-dom'
import { marketplaceApi, formatDate, type MarketplaceItem as MarketplaceItemType, MarketplaceRequestItem } from '../api'
import { useAuth } from '../auth'
import { StatusBadge } from '../components/Badge'

export default function MarketplaceItem() {
  const { id } = useParams()
  const { user } = useAuth()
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
      setError(err instanceof Error ? err.message : 'Failed to load item')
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
      setMsg('Request sent to the donor.')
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

  if (error && !item) return <div className="alert alert-error">{error}</div>
  if (!item) return <div className="card" role="status" aria-label="Loading"><div className="skeleton h-6 w-1/2 mb-3" /><div className="skeleton h-4 w-full mb-2" /><div className="skeleton h-4 w-3/4" /></div>

  const isDonor = user && item.donor_id === user.id

  return (
    <div className="max-w-2xl mx-auto">
      <div className="card mb-4">
        <div className="flex gap-2 items-center flex-wrap">
          <h1 className="page-title">{item.title}</h1>
          <StatusBadge status={item.status} />
        </div>
        <p className="text-sm text-gray-500">{item.category} · {item.condition || ''} · {item.city || ''}</p>
        <p className="text-gray-700 mt-3">{item.description || ''}</p>
        <p className="text-sm text-gray-500 mt-2">Donated by: {item.donor_name || 'a community member'}</p>
      </div>
      {error && <div className="alert alert-error mb-3">{error}</div>}
      {msg && <div className="alert alert-success mb-3">{msg}</div>}

      {user && !isDonor && item.status === 'available' && (
        <form onSubmit={request} className="card mb-4">
          <h2 className="font-semibold mb-2">Request this item</h2>
          <textarea className="input mb-2" rows={3} placeholder="Why do you need it? (optional)" value={message} onChange={(e) => setMessage(e.target.value)} />
          <button className="btn btn-primary">Send request</button>
        </form>
      )}

      {myRequests.length > 0 && (
        <div className="card">
          <h2 className="font-semibold mb-2">Requests for this item</h2>
          {myRequests.map((r) => (
            <div key={r.id} className="border border-gray-200 rounded-lg p-3 text-sm mb-2 flex justify-between gap-2 flex-wrap">
              <span>Request #{r.id} — <StatusBadge status={r.status} /> {r.handover_status ? `· handover: ${r.handover_status}` : ''}{r.handover_at ? ` · ${formatDate(r.handover_at)}` : ''}{r.message ? ` · “${r.message}”` : ''}</span>
              {isDonor && (
                <span className="flex gap-1">
                  {r.status === 'pending' && (
                    <>
                      <button className="btn btn-outline btn-sm" onClick={() => act(r.id, marketplaceApi.acceptRequest, 'Request accepted.')}>Accept</button>
                      <button className="btn btn-outline btn-sm" onClick={() => act(r.id, marketplaceApi.declineRequest, 'Request declined.')}>Decline</button>
                    </>
                  )}
                  {r.status === 'accepted' && (
                    <button className="btn btn-primary btn-sm" onClick={() => act(r.id, marketplaceApi.completeRequest, 'Handover completed.')}>Complete handover</button>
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
