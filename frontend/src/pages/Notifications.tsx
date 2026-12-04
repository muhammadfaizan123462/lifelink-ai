import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { formatDateTime, intelApi, notificationApi, AppNotification, NotificationPreferences, PushStatus } from '../api'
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

// Web Push helpers (Phase 3). VAPID public key is base64url; the Push API
// wants it as a Uint8Array. Subscription keys go back as base64url strings.
// The return type is Uint8Array<ArrayBuffer> (not plain Uint8Array) because
// the PushManager lib types require a BufferSource over ArrayBuffer.
function urlBase64ToUint8Array(base64String: string): Uint8Array<ArrayBuffer> {
  const padding = '='.repeat((4 - (base64String.length % 4)) % 4)
  const base64 = (base64String + padding).replace(/-/g, '+').replace(/_/g, '/')
  const rawData = window.atob(base64)
  const outputArray = new Uint8Array(rawData.length)
  for (let i = 0; i < rawData.length; ++i) outputArray[i] = rawData.charCodeAt(i)
  return outputArray
}
function arrayBufferToBase64Url(buf: ArrayBuffer | null): string {
  if (!buf) return ''
  const bytes = new Uint8Array(buf)
  let s = ''
  bytes.forEach((b) => {
    s += String.fromCharCode(b)
  })
  return window.btoa(s).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '')
}
function pushSupported(): boolean {
  return 'serviceWorker' in navigator && 'PushManager' in window
}

export default function Notifications() {
  const { user, loading: authLoading } = useAuth()
  const { t } = useLang()
  const navigate = useNavigate()
  const [notifs, setNotifs] = useState<AppNotification[]>([])
  const [prefs, setPrefs] = useState<NotificationPreferences | null>(null)
  const [prefsMsg, setPrefsMsg] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)
  // Phase 3 — web push state.
  const [pushStatus, setPushStatus] = useState<PushStatus | null>(null)
  const [pushBusy, setPushBusy] = useState(false)
  const [pushMsg, setPushMsg] = useState('')

  const load = () => {
    setLoading(true)
    setError('')
    notificationApi.list().then(setNotifs).catch((e) => setError(e instanceof Error ? e.message : t('auth.loadFailed'))).finally(() => setLoading(false))
    notificationApi.getPreferences().then(setPrefs).catch(() => {})
    intelApi.pushStatus().then(setPushStatus).catch(() => setPushStatus(null))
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

  // Phase 3 — web push: enable/disable/test. Honest states: if the server
  // has no VAPID keys, or the browser has no Push API, the card says so
  // instead of pretending to work.
  const enablePush = async () => {
    if (!pushStatus?.public_key) return
    setPushBusy(true)
    setPushMsg('')
    try {
      const registration = await navigator.serviceWorker.ready
      const subscription = await registration.pushManager.subscribe({
        userVisibleOnly: true,
        applicationServerKey: urlBase64ToUint8Array(pushStatus.public_key),
      })
      const key = subscription.getKey('p256dh')
      const auth = subscription.getKey('auth')
      const status = await intelApi.pushSubscribe({
        endpoint: subscription.endpoint,
        p256dh: arrayBufferToBase64Url(key),
        auth: arrayBufferToBase64Url(auth),
      })
      setPushStatus(status)
      await notificationApi.updatePreferences({ web_push: true })
      setPrefs((p) => (p ? { ...p, web_push: true } : p))
      setPushMsg(t('phase3.push.enabled'))
    } catch {
      setPushMsg(t('phase3.push.failed'))
    } finally {
      setPushBusy(false)
    }
  }
  const disablePush = async () => {
    setPushBusy(true)
    setPushMsg('')
    try {
      const registration = await navigator.serviceWorker.ready
      const subscription = await registration.pushManager.getSubscription()
      if (subscription) {
        await intelApi.pushUnsubscribe(subscription.endpoint)
        await subscription.unsubscribe()
      }
      const status = await intelApi.pushStatus()
      setPushStatus(status)
      await notificationApi.updatePreferences({ web_push: false })
      setPrefs((p) => (p ? { ...p, web_push: false } : p))
      setPushMsg(t('phase3.push.disabled'))
    } catch {
      setPushMsg(t('phase3.push.failed'))
    } finally {
      setPushBusy(false)
    }
  }
  const testPush = async () => {
    setPushBusy(true)
    setPushMsg('')
    try {
      const result = await intelApi.pushTest()
      setPushMsg(result.sent > 0 ? t('phase3.push.testSent') : t('phase3.push.testFailed'))
    } catch {
      setPushMsg(t('phase3.push.testFailed'))
    } finally {
      setPushBusy(false)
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
      {/* Phase 3 — web push (browser notifications for reminders). */}
      <div className="card mb-4">
        <h2 className="font-semibold mb-1">{t('phase3.push.title')}</h2>
        <p className="text-sm text-gray-600 mb-3">{t('phase3.push.sub')}</p>
        {!pushSupported() ? (
          <p className="text-sm text-gray-500">{t('phase3.push.notSupported')}</p>
        ) : !pushStatus ? (
          <p className="text-sm text-gray-500">{t('phase3.push.notConfigured')}</p>
        ) : !pushStatus.vapid_configured ? (
          <p className="text-sm text-gray-500">{t('phase3.push.notConfigured')}</p>
        ) : (
          <>
            <div className="flex flex-wrap gap-2">
              {pushStatus.subscribed ? (
                <button className="btn btn-secondary btn-sm" onClick={disablePush} disabled={pushBusy}>
                  {t('phase3.push.disable')}
                </button>
              ) : (
                <button className="btn btn-primary btn-sm" onClick={enablePush} disabled={pushBusy}>
                  {t('phase3.push.enable')}
                </button>
              )}
              <button className="btn btn-outline btn-sm" onClick={testPush} disabled={pushBusy || !pushStatus.subscribed}>
                {t('phase3.push.test')}
              </button>
            </div>
            {!pushStatus.subscribed && (
              <p className="text-sm text-gray-500 mt-2">{t('phase3.push.testNoSub')}</p>
            )}
          </>
        )}
        {pushMsg && <p className="text-sm text-gray-700 mt-2">{pushMsg}</p>}
      </div>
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
