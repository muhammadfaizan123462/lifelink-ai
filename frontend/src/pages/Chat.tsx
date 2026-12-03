import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { chatApi, formatDateTime, Conversation } from '../api'
import { useAuth } from '../auth'
import { useLang } from '../i18n'
import EmptyState from '../components/EmptyState'
import LoadError from '../components/LoadError'
import PageHeader from '../components/PageHeader'

export default function Chat() {
  const { user, loading: authLoading } = useAuth()
  const { t } = useLang()
  const [convs, setConvs] = useState<Conversation[]>([])
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)

  const load = () => {
    if (!user) return
    setLoading(true)
    setError('')
    chatApi.conversations().then(setConvs).catch((e) => setError(e instanceof Error ? e.message : t('chat.loadConversationsFailed'))).finally(() => setLoading(false))
  }
  useEffect(() => { load() }, [user])

  if (authLoading) return <div className="space-y-2" role="status" aria-label="Loading"><div className="skeleton h-16" /><div className="skeleton h-16" /><div className="skeleton h-16" /></div>
  if (!user) return <EmptyState title={t('chat.loginTitle')} body={t('chat.loginBody')} action={<Link to="/login" className="btn btn-primary">{t('chat.login')}</Link>} />

  return (
    <div className="max-w-2xl mx-auto">
      <PageHeader title={t('chat.title')} />
      <p className="text-sm text-gray-600 mb-4">{t('chat.privacyNote')}</p>
      {error && <div className="mb-3"><LoadError message={error} onRetry={load} /></div>}
      {loading ? (
        <div className="space-y-2" role="status" aria-label="Loading"><div className="skeleton h-16" /><div className="skeleton h-16" /><div className="skeleton h-16" /></div>
      ) : convs.length === 0 ? (
        <EmptyState
          title={t('chat.emptyTitle')}
          body={t('chat.emptyBody')}
          action={<Link to="/hospitals" className="btn btn-primary">{t('chat.findHospital')}</Link>}
        />
      ) : (
        <div className="space-y-2">
          {convs.map((c) => (
            <Link key={c.id} to={`/chat/${c.id}`} className="card card-link block no-underline">
              <span className="font-semibold text-gray-900">
                {(c.participants || []).map((p) => p.name).join(', ') || t('chat.conversationFallback', { id: c.id })}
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
