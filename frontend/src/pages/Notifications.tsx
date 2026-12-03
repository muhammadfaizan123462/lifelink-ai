import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { formatDateTime, notificationApi, AppNotification, NotificationPreferences } from '../api'
import { useAuth } from '../auth'
import { useLang } from '../i18n'
import EmptyState from '../components/EmptyState'
import LoadError from '../components/LoadError'

const PREF_FIELDS = [
  'blood_requests',
  'donor_invitations',
  'verification_updates',
  'community',
  'reminders',
] as const

export default function Notifications() {
  const { user, loading: authLoading } = useAuth()
  const { t } = useLang()
  const navigate = useNavigate()
  const [notifs, setNotifs] = useState<AppNotification[]>([])
  const [prefs, setPrefs] = useState<NotificationPreferences | null>(null)
  const [prefsMsg, setPrefsMsg] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)

  const load = () => {
    setLoading(true)
    setError('')
    notificationApi.list().then(setNotifs).catch((e) => setError(e instanceof Error ? e.message : t('auth.loadFailed'))).finally(() => setLoading(false))
    notificationApi.getPreferences().then(setPrefs).catch(() => {})
  }
  useEffect(() => { if (user) load() }, [user])

  const togglePref = async (field: (typeof PREF_FIELDS)[number], value: boolean) => {
    if (!prefs) return
    const prev = prefs
    const next = { ...prefs, [field]: value }
    setPrefs(next)
    try {
      await notificationApi.updatePreferences({ [field]: value })
      setPrefsMsg(t('phase1.notif.saved'))
    } catch {
      // Revert the optimistic toggle if the save failed.
      setPrefs(prev)
    }
  }

  const markAllRead = async () => {
    try {
      await notificationApi.markAllRead()
      setNotifs((ns) => ns.map((x) => ({ ...x, is_read: true })))
    } catch {
      // ignore
    }
  }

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
  if (!user) return <EmptyState title={t('auth.loginTitle')} body={t('auth.notificationsLoginBody')} action={<Link to="/login" className="btn btn-primary">{t('auth.login')}</Link>} />

  return (
    <div className="max-w-2xl mx-auto">
      <h1 className="page-title mb-4">{t('auth.notificationsTitle')}</h1>
      {error && <div className="mb-3"><LoadError message={error} onRetry={load} /></div>}
      {prefs && (
        <div className="card mb-4">
          <h2 className="font-semibold mb-2">{t('phase1.notif.preferencesTitle')}</h2>
          <div className="space-y-2 text-sm">
            {PREF_FIELDS.map((field) => (
              <label key={field} className="flex items-center gap-2">
                <input
                  type="checkbox"
                  checked={prefs[field]}
                  onChange={(e) => togglePref(field, e.target.checked)}
                />
                {t(`phase1.notif.${field}`)}
              </label>
            ))}
          </div>
          {prefsMsg && <p className="text-sm text-green-700 mt-2">{prefsMsg}</p>}
        </div>
      )}
      {/* Always visible (disabled when nothing is unread) so the control is
          discoverable even when the list is empty — it used to render only
          when notifications existed, which read as a missing feature. */}
      <div className="mb-3 flex justify-end">
        <button className="btn btn-outline btn-sm" onClick={markAllRead} disabled={notifs.filter((n) => !n.is_read).length === 0}>{t('phase1.notif.markAllRead')}</button>
      </div>
      {loading ? (
        <div className="space-y-2" role="status" aria-label="Loading"><div className="skeleton h-16" /><div className="skeleton h-16" /><div className="skeleton h-16" /></div>
      ) : notifs.length === 0 ? (
        <EmptyState title={t('auth.noNotificationsTitle')} body={t('auth.noNotificationsBody')} />
      ) : (
        <div className="space-y-2">
          {notifs.map((n) => (
            <button key={n.id} onClick={() => markRead(n)} className="card w-full text-left">
              <div className={`flex items-center gap-2 font-semibold text-sm ${n.is_read ? 'text-gray-600' : 'text-gray-900'}`}>
                {!n.is_read && <span className="inline-block w-2 h-2 rounded-full bg-brand-600 shrink-0" aria-label={t('auth.unread')} />}
                {n.title}
              </div>
              <div className="text-sm text-gray-500">{n.body}</div>
              <div className="text-xs text-gray-500">{n.type || ''}{n.created_at ? ` · ${formatDateTime(n.created_at)}` : ''}{n.is_read ? ` · ${t('auth.read')}` : ` · ${t('auth.unread')}`}</div>
            </button>
          ))}
        </div>
      )}
    </div>
  )
}
