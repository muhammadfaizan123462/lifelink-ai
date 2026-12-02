import { useEffect, useRef, useState } from 'react'
import { useParams } from 'react-router-dom'
import { chatApi, formatDateTime, ChatMessage } from '../api'
import { useAuth } from '../auth'
import PageHeader from '../components/PageHeader'

export default function ChatRoom() {
  const { id } = useParams()
  const { user, loading: authLoading } = useAuth()
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [body, setBody] = useState('')
  const [error, setError] = useState('')
  const [msg, setMsg] = useState('')
  const [loading, setLoading] = useState(true)
  const bottomRef = useRef<HTMLDivElement>(null)

  const load = async () => {
    if (!id) return
    setLoading(true)
    try {
      setMessages(await chatApi.messages(id))
      chatApi.markRead(id).catch(() => {})
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load messages')
    } finally {
      setLoading(false)
    }
  }
  useEffect(() => { load() }, [id])
  useEffect(() => { bottomRef.current?.scrollIntoView({ behavior: 'smooth' }) }, [messages])

  const send = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!id || !body.trim()) return
    try {
      await chatApi.sendMessage(id, { body })
      setBody('')
      load()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to send message')
    }
  }

  const act = async (fn: () => Promise<unknown>, label: string) => {
    if (!id) return
    try {
      await fn()
      setMsg(label)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Action failed')
    }
  }

  if (authLoading) return <div className="space-y-2" role="status" aria-label="Loading"><div className="skeleton h-16" /><div className="skeleton h-16" /><div className="skeleton h-16" /></div>
  if (!user) return <p className="text-sm text-gray-600">Please <a href="/login">log in</a> to chat.</p>

  return (
    <div className="max-w-2xl mx-auto">
      <PageHeader
        title="Conversation"
        actions={
          <>
            <button className="btn btn-secondary btn-sm" onClick={() => act(() => chatApi.report(String(id)), 'Conversation reported for moderation.')}>Report</button>
            <button className="btn btn-secondary btn-sm" onClick={() => act(() => chatApi.block(String(id)), 'User blocked.')}>Block</button>
          </>
        }
      />
      {error && <div className="alert alert-error mb-3">{error}</div>}
      {msg && <div className="alert alert-success mb-3">{msg}</div>}
      <div className="card mb-3 max-h-[60vh] overflow-auto space-y-2">
        {loading ? <div className="space-y-2" role="status" aria-label="Loading"><div className="skeleton h-16" /><div className="skeleton h-16" /><div className="skeleton h-16" /></div> : messages.length === 0 && <p className="text-sm text-gray-500">No messages yet. Say hello.</p>}
        {messages.map((m) => {
          const mine = m.sender_id === user.id
          return (
            <div key={m.id} className={`flex ${mine ? 'justify-end' : 'justify-start'}`}>
              <div className={`max-w-[80%] rounded-lg px-3 py-2 text-sm ${mine ? 'bg-brand-600 text-white' : 'bg-gray-100 text-gray-800'}`}>
                {!mine && <div className="text-xs font-semibold text-gray-500">{m.sender_name || `User ${m.sender_id}`}</div>}
                <div>{m.body}</div>
                {m.attachment_url && <a href={m.attachment_url} target="_blank" rel="noreferrer" className={mine ? 'text-white underline' : ''}>Attachment</a>}
                <div className={`text-xs mt-1 ${mine ? 'text-red-100' : 'text-gray-500'}`}>
                  {m.created_at ? formatDateTime(m.created_at) : ''}{mine && m.is_read ? ' · Read' : ''}
                </div>
              </div>
            </div>
          )
        })}
        <div ref={bottomRef} />
      </div>
      <form onSubmit={send} className="flex gap-2">
        <input className="input" placeholder="Type a message…" value={body} onChange={(e) => setBody(e.target.value)} />
        <button className="btn btn-primary">Send</button>
      </form>
    </div>
  )
}
