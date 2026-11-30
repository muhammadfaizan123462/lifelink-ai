import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { formatDateTime, notificationApi, AppNotification } from '../api'
import { useAuth } from '../auth'
import EmptyState from '../components/EmptyState'

export default function Notifications() {
  const { user, loading: authLoading } = useAuth()
  const navigate = useNavigate()
  const [notifs, setNotifs] = useState<AppNotification[]>([])
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)

  const load = () => notificationApi.list().then(setNotifs).catch((e) => setError(e instanceof Error ? e.message : 'Failed to load notifications')).finally(() => setLoading(false))
  useEffect(() => { if (user) load() }, [user])

  const markRead = async (n: AppNotification) => {
    try {
      await notificationApi.markRead(n.id)
      setNotifs((ns) => ns.map((x) => (x.id === n.id ? { ...x, is_read: true } : x)))
      if (n.link) navigate(n.link)
    } catch {
      // ignore
    }
  }

  if (authLoading) return <p className="text-sm text-gray-500">Loading…</p>
  if (!user) return <EmptyState title="Please log in" body="Notifications are available when logged in." action={<Link to="/login" className="btn btn-primary">Log in</Link>} />

  return (
    <div className="max-w-2xl mx-auto">
      <h1 className="text-2xl font-bold mb-4">Notifications</h1>
      {error && <div className="bg-red-50 text-red-700 text-sm p-2 rounded mb-3">{error}</div>}
      {loading ? (
        <p className="text-sm text-gray-500">Loading...</p>
      ) : notifs.length === 0 ? (
        <EmptyState title="No notifications" body="Blood requests, chat messages, and moderation updates will appear here." />
      ) : (
        <div className="space-y-2">
          {notifs.map((n) => (
            <button key={n.id} onClick={() => markRead(n)} className="card w-full text-left">
              <div className={`font-semibold text-sm ${n.is_read ? 'text-gray-600' : 'text-gray-900'}`}>{n.title}</div>
              <div className="text-sm text-gray-500">{n.body}</div>
              <div className="text-xs text-gray-400">{n.type || ''}{n.created_at ? ` · ${formatDateTime(n.created_at)}` : ''}{n.is_read ? ' · read' : ' · unread'}</div>
            </button>
          ))}
        </div>
      )}
    </div>
  )
}
