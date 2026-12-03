// Phase 2 — Community help requests (transport, wheelchair, accompany).
// Phone numbers are never shown; contact goes through the app.
import { useEffect, useState } from 'react'
import { ecoApi, HelpRequest } from '../api'
import { useAuth } from '../auth'
import Badge from '../components/Badge'
import EmptyState from '../components/EmptyState'
import LoadError from '../components/LoadError'
import { useLang } from '../i18n'

const KINDS = ['transport', 'wheelchair', 'accompany', 'lab', 'other']

export default function HelpRequests() {
  const { t } = useLang()
  const { user } = useAuth()
  const [reqs, setReqs] = useState<HelpRequest[]>([])
  const [title, setTitle] = useState('')
  const [kind, setKind] = useState('transport')
  const [city, setCity] = useState('')
  const [details, setDetails] = useState('')
  const [showForm, setShowForm] = useState(false)
  const [msg, setMsg] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)

  const load = () => {
    setLoading(true)
    setError('')
    ecoApi.helpRequests()
      .then(setReqs)
      .catch((e) => setError(e instanceof Error ? e.message : t('phase2.common.loadFailed')))
      .finally(() => setLoading(false))
  }
  useEffect(() => { load() }, [])

  const submit = async () => {
    setMsg('')
    setError('')
    try {
      await ecoApi.createHelpRequest({
        title,
        kind,
        city: city || undefined,
        details: details || undefined,
      })
      setMsg(t('phase2.help.created'))
      setTitle('')
      setCity('')
      setDetails('')
      setShowForm(false)
      load()
    } catch (err) {
      setError(err instanceof Error ? err.message : t('phase2.common.loadFailed'))
    }
  }

  const kindLabel = (k: string) => {
    const key = `phase2.help.kind.${k}`
    const v = t(key)
    return v === key ? k : v
  }

  return (
    <div>
      <h1 className="page-title mb-2">{t('phase2.help.title')}</h1>
      <p className="text-sm text-gray-600 mb-4">{t('phase2.help.sub')}</p>
      {msg && <div className="alert alert-success mb-3">{msg}</div>}
      {error && <div className="mb-3"><LoadError message={error} onRetry={load} /></div>}

      <button className="btn btn-primary mb-4" onClick={() => setShowForm(!showForm)}>
        {t('phase2.help.create')}
      </button>

      {showForm && (
        <div className="card mb-4">
          <div className="mb-3">
            <label className="label">{t('phase2.help.titleField')}</label>
            <input className="input" value={title} onChange={(e) => setTitle(e.target.value)} placeholder={t('phase2.help.titlePlaceholder')} />
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 mb-3">
            <div>
              <label className="label">{t('phase2.help.kind')}</label>
              <select className="input" value={kind} onChange={(e) => setKind(e.target.value)}>
                {KINDS.map((k) => <option key={k} value={k}>{kindLabel(k)}</option>)}
              </select>
            </div>
            <div>
              <label className="label">{t('phase2.help.city')}</label>
              <input className="input" value={city} onChange={(e) => setCity(e.target.value)} placeholder="Peshawar" />
            </div>
          </div>
          <div className="mb-3">
            <label className="label">{t('phase2.help.details')}</label>
            <textarea className="input" value={details} onChange={(e) => setDetails(e.target.value)} placeholder={t('phase2.help.detailsPlaceholder')} rows={3} />
          </div>
          <button className="btn btn-primary" onClick={submit} disabled={!user || !title}>{t('phase2.help.submit')}</button>
          {!user && <p className="text-sm text-gray-500 mt-2">{t('phase2.common.signInRequired')}</p>}
        </div>
      )}

      {loading ? (
        <div className="space-y-2" role="status" aria-label={t('common.loading')}><div className="skeleton h-16" /><div className="skeleton h-16" /></div>
      ) : reqs.length === 0 ? (
        <EmptyState title={t('phase2.help.empty')} />
      ) : (
        <div className="space-y-2">
          {reqs.map((r) => (
            <div key={r.id} className="card">
              <div className="flex justify-between gap-2 flex-wrap items-start">
                <div>
                  <span className="font-semibold text-gray-900">{r.title}</span>{' '}
                  <Badge tone={r.status === 'open' ? 'green' : 'gray'}>
                    {r.status === 'open' ? t('phase2.help.open') : t(`phase2.help.status.${r.status}`)}
                  </Badge>
                  {r.is_demo && <span className="ml-1"><Badge tone="gray">{t('common.demoData')}</Badge></span>}
                  <p className="text-sm text-gray-600 mt-1">
                    {kindLabel(r.kind)}{r.city ? ` · ${r.city}` : ''} · {t('phase2.help.by')} {r.user_name || '—'}
                  </p>
                  {r.details && <p className="text-sm text-gray-700 mt-1">{r.details}</p>}
                </div>
                {user && user.id === r.user_id && r.status === 'open' && (
                  <div className="flex gap-2">
                    <button
                      className="btn btn-outline btn-sm"
                      onClick={async () => {
                        try {
                          await ecoApi.fulfillHelpRequest(r.id)
                          setMsg(t('phase2.help.fulfilled'))
                          load()
                        } catch (err) {
                          setError(err instanceof Error ? err.message : t('phase2.common.loadFailed'))
                        }
                      }}
                    >
                      {t('phase2.help.fulfill')}
                    </button>
                    <button
                      className="btn btn-outline btn-sm"
                      onClick={async () => {
                        try {
                          await ecoApi.cancelHelpRequest(r.id)
                          setMsg(t('phase2.help.cancelled'))
                          load()
                        } catch (err) {
                          setError(err instanceof Error ? err.message : t('phase2.common.loadFailed'))
                        }
                      }}
                    >
                      {t('phase2.help.cancel')}
                    </button>
                  </div>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
