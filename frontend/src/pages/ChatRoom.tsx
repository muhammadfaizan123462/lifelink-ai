import { useEffect, useRef, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { chatApi, formatDateTime, ChatMessage, Conversation } from '../api'
import { useAuth } from '../auth'
import { useLang } from '../i18n'
import LoadError from '../components/LoadError'
import PageHeader from '../components/PageHeader'

export default function ChatRoom() {
  const { id } = useParams()
  const { user, loading: authLoading } = useAuth()
  const { t } = useLang()
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [convs, setConvs] = useState<Conversation[]>([])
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
      setError(err instanceof Error ? err.message : t('chat.loadMessagesFailed'))
    } finally {
      setLoading(false)
    }
  }
  useEffect(() => { load() }, [id])
  useEffect(() => {
    chatApi.conversations().then(setConvs).catch(() => {})
  }, [])
  useEffect(() => { bottomRef.current?.scrollIntoView({ behavior: 'smooth' }) }, [messages])

  const send = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!id || !body.trim()) return
    try {
      await chatApi.sendMessage(id, { body })
      setBody('')
      load()
    } catch (err) {
      setError(err instanceof Error ? err.message : t('chat.sendFailed'))
    }
  }

  const act = async (fn: () => Promise<unknown>, label: string, confirmText: string) => {
    if (!id) return
    if (!window.confirm(confirmText)) return
    try {
      await fn()
      setMsg(label)
    } catch (err) {
      setError(err instanceof Error ? err.message : t('chat.actionFailed'))
    }
  }

  if (authLoading) return <div className="space-y-2" role="status" aria-label="Loading"><div className="skeleton h-16" /><div className="skeleton h-16" /><div className="skeleton h-16" /></div>
  if (!user) return <p className="text-sm text-gray-600">{t('chat.loginTitle')} — <Link to="/login">{t('chat.login')}</Link></p>

  const convName = (c: Conversation) =>
    (c.participants || []).map((p) => p.name).join(', ') || t('chat.conversationFallback', { id: c.id })

  return (
    <div className="lg:grid lg:grid-cols-[280px_minmax(0,1fr)] lg:gap-6 lg:items-start">
      {/* Conversations sidebar — desktop only; on mobile the Chat list page is the entry point. */}
      <aside className="hidden lg:block card p-0 overflow-hidden" aria-label={t('chat.conversations')}>
        <div className="px-4 py-3 border-b border-gray-200 font-semibold text-gray-900">{t('chat.conversations')}</div>
        <nav className="max-h-[70vh] overflow-auto">
          {convs.length === 0 ? (
            <p className="text-sm text-gray-500 px-4 py-3">{t('chat.emptyTitle')}</p>
          ) : (
            convs.map((c) => {
              const active = String(c.id) === String(id)
              return (
                <Link
                  key={c.id}
                  to={`/chat/${c.id}`}
                  aria-current={active ? 'true' : undefined}
                  className={`block px-4 py-3 text-sm no-underline border-b border-gray-100 ${active ? 'bg-red-50 font-semibold text-gray-900' : 'text-gray-700 hover:bg-gray-50'}`}
                >
                  <span className="block truncate">{convName(c)}</span>
                  {c.last_message && <span className="block truncate text-xs text-gray-500 font-normal">{c.last_message}</span>}
                </Link>
              )
            })
          )}
        </nav>
      </aside>

      <div className="min-w-0">
        <Link to="/chat" className="lg:hidden text-sm text-brand-600 inline-block mb-2">← {t('chat.backToChats')}</Link>
        <PageHeader
          title={t('chat.roomTitle')}
          actions={
            <>
              <button className="btn btn-secondary btn-sm" onClick={() => act(() => chatApi.report(String(id)), t('chat.reported'), t('chat.reportConfirm'))}>{t('chat.report')}</button>
              <button className="btn btn-secondary btn-sm" onClick={() => act(() => chatApi.block(String(id)), t('chat.blocked'), t('chat.blockConfirm'))}>{t('chat.block')}</button>
            </>
          }
        />
        <p className="text-sm text-gray-600 mb-3">{t('chat.privacyNote')}</p>
        {error && <div className="mb-3"><LoadError message={error} onRetry={load} /></div>}
        {msg && <div className="alert alert-success mb-3">{msg}</div>}
        <div className="card mb-3 max-h-[60vh] overflow-auto space-y-2">
          {loading ? <div className="space-y-2" role="status" aria-label="Loading"><div className="skeleton h-16" /><div className="skeleton h-16" /><div className="skeleton h-16" /></div> : messages.length === 0 && <p className="text-sm text-gray-500">{t('chat.noMessages')}</p>}
          {messages.map((m) => {
            const mine = m.sender_id === user.id
            return (
              <div key={m.id} className={`flex ${mine ? 'justify-end' : 'justify-start'}`}>
                <div className={`max-w-[80%] rounded-lg px-3 py-2 text-sm ${mine ? 'bg-brand-600 text-white' : 'bg-gray-100 text-gray-800'}`}>
                  {!mine && <div className="text-xs font-semibold text-gray-500">{m.sender_name || t('chat.userFallback', { id: m.sender_id })}</div>}
                  <div>{m.body}</div>
                  {m.attachment_url && <a href={m.attachment_url} target="_blank" rel="noreferrer" className={mine ? 'text-white underline' : ''}>{t('chat.attachment')}</a>}
                  <div className={`text-xs mt-1 ${mine ? 'text-red-100' : 'text-gray-500'}`}>
                    {m.created_at ? formatDateTime(m.created_at) : ''}{mine && m.is_read ? ` · ${t('chat.read')}` : ''}
                  </div>
                </div>
              </div>
            )
          })}
          <div ref={bottomRef} />
        </div>
        <form onSubmit={send} className="flex gap-2">
          <input className="input" placeholder={t('chat.typeMessage')} value={body} onChange={(e) => setBody(e.target.value)} />
          <button className="btn btn-primary">{t('chat.send')}</button>
        </form>
      </div>
    </div>
  )
}
