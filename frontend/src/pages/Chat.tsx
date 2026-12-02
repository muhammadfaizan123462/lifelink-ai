import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { chatApi, formatDateTime, Conversation } from '../api'
import { useAuth } from '../auth'
import EmptyState from '../components/EmptyState'

export default function Chat() {
  const { user, loading: authLoading } = useAuth()
  const [convs, setConvs] = useState<Conversation[]>([])
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    if (!user) return
    chatApi.conversations().then(setConvs).catch((e) => setError(e instanceof Error ? e.message : 'Failed to load conversations')).finally(() => setLoading(false))
  }, [user])

  if (authLoading) return <div className="space-y-2" role="status" aria-label="Loading"><div className="skeleton h-16" /><div className="skeleton h-16" /><div className="skeleton h-16" /></div>
  if (!user) return <EmptyState title="Please log in" body="Chat is available when logged in." action={<Link to="/login" className="btn btn-primary">Log in</Link>} />

  return (
    <div className="max-w-2xl mx-auto">
      <h1 className="page-title mb-4">Chat</h1>
      {error && <div className="alert alert-error mb-3">{error}</div>}
      {loading ? (
        <div className="space-y-2" role="status" aria-label="Loading"><div className="skeleton h-16" /><div className="skeleton h-16" /><div className="skeleton h-16" /></div>
      ) : convs.length === 0 ? (
        <EmptyState title="No conversations yet" body="Start a conversation from a donor, hospital, or organization." />
      ) : (
        <div className="space-y-2">
          {convs.map((c) => (
            <Link key={c.id} to={`/chat/${c.id}`} className="card card-link block no-underline">
              <span className="font-semibold text-gray-900">
                {(c.participants || []).map((p) => p.name).join(', ') || `Conversation ${c.id}`}
              </span>
              {c.last_message && <p className="text-sm text-gray-500">{c.last_message}</p>}
              <p className="text-xs text-gray-500">{c.updated_at ? formatDateTime(c.updated_at) : ''}</p>
            </Link>
          ))}
        </div>
      )}
    </div>
  )
}
