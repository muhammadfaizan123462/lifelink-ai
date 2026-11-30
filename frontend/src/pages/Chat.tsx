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

  if (authLoading) return <p className="text-sm text-gray-500">Loading…</p>
  if (!user) return <EmptyState title="Please log in" body="Chat is available when logged in." action={<Link to="/login" className="btn btn-primary">Log in</Link>} />

  return (
    <div className="max-w-2xl mx-auto">
      <h1 className="text-2xl font-bold mb-4">Chat</h1>
      {error && <div className="bg-red-50 text-red-700 text-sm p-2 rounded mb-3">{error}</div>}
      {loading ? (
        <p className="text-sm text-gray-500">Loading...</p>
      ) : convs.length === 0 ? (
        <EmptyState title="No conversations yet" body="Start a conversation from a donor, hospital, or organization." />
      ) : (
        <div className="space-y-2">
          {convs.map((c) => (
            <Link key={c.id} to={`/chat/${c.id}`} className="card block no-underline">
              <span className="font-semibold text-gray-900">
                {(c.participants || []).map((p) => p.name).join(', ') || `Conversation ${c.id}`}
              </span>
              {c.last_message && <p className="text-sm text-gray-500">{c.last_message}</p>}
              <p className="text-xs text-gray-400">{c.updated_at ? formatDateTime(c.updated_at) : ''}</p>
            </Link>
          ))}
        </div>
      )}
    </div>
  )
}
