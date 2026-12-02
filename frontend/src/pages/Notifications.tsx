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

  if (authLoading) return <div className="space-y-2" role="status" aria-label="Loading"><div className="skeleton h-16" /><div className="skeleton h-16" /><div className="skeleton h-16" /></div>
  if (!user) return <EmptyState title="Please log in" body="Notifications are available when logged in." action={<Link to="/login" className="btn btn-primary">Log in</Link>} />

  return (
    <div className="max-w-2xl mx-auto">
      <h1 className="page-title mb-4">Notifications</h1>
      {error && <div className="alert alert-error mb-3">{error}</div>}
      {loading ? (
        <div className="space-y-2" role="status" aria-label="Loading"><div className="skeleton h-16" /><div className="skeleton h-16" /><div className="skeleton h-16" /></div>
      ) : notifs.length === 0 ? (
        <EmptyState title="No notifications" body="Blood requests, chat messages, and moderation updates will appear here." />
      ) : (
        <div className="space-y-2">
          {notifs.map((n) => (
            <button key={n.id} onClick={() => markRead(n)} className="card w-full text-left">
              <div className={`flex items-center gap-2 font-semibold text-sm ${n.is_read ? 'text-gray-600' : 'text-gray-900'}`}>
                {!n.is_read && <span className="inline-block w-2 h-2 rounded-full bg-brand-600 shrink-0" aria-label="Unread" />}
                {n.title}
              </div>
              <div className="text-sm text-gray-500">{n.body}</div>
              <div className="text-xs text-gray-500">{n.type || ''}{n.created_at ? ` · ${formatDateTime(n.created_at)}` : ''}{n.is_read ? ' · read' : ' · unread'}</div>
            </button>
          ))}
        </div>
      )}
    </div>
  )
}
