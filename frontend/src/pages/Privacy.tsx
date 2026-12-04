// Phase 3 — Privacy Centre: download my data, see my consent history,
// delete my account. Deletion is anonymisation + deactivation (the backend
// overwrites name/email/phone, deactivates the donor profile, removes push
// subscriptions and assistant history, and blocks future sign-in). It is
// irreversible, so it needs the current password AND the word DELETE typed
// exactly. The export never includes the password.
import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { formatDateTime, intelApi } from '../api'
import { useAuth } from '../auth'
import { useLang } from '../i18n'

interface Consents {
  audit: { action: string; entity_type?: string | null; created_at?: string | null; details?: unknown }[]
  organ_consent?: { consent_status: string; donation_intent?: string | null } | null
  emergency_profile?: { consent_given: boolean } | null
}

export default function Privacy() {
  const { t } = useLang()
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const [consents, setConsents] = useState<Consents | null>(null)
  const [exportError, setExportError] = useState(false)
  const [password, setPassword] = useState('')
  const [confirm, setConfirm] = useState('')
  const [deleteError, setDeleteError] = useState('')
  const [deleted, setDeleted] = useState(false)

  useEffect(() => {
    if (!user) return
    intelApi.privacyConsents().then(setConsents).catch(() => setConsents(null))
  }, [user])

  if (!user) {
    return (
      <div className="card max-w-xl">
        <h1 className="page-title mb-2">{t('phase3.privacy.loginTitle')}</h1>
        <p className="text-sm text-gray-600 mb-4">{t('phase3.privacy.loginBody')}</p>
        <Link to="/login" className="btn btn-primary">{t('phase3.privacy.login')}</Link>
      </div>
    )
  }

  const downloadExport = async () => {
    setExportError(false)
    try {
      const data = await intelApi.privacyExport()
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' })
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = 'lifelink-my-data.json'
      a.click()
      URL.revokeObjectURL(url)
    } catch {
      setExportError(true)
    }
  }

  const deleteAccount = async (e: React.FormEvent) => {
    e.preventDefault()
    if (confirm.trim() !== 'DELETE') {
      setDeleteError(t('phase3.privacy.deleteWrong'))
      return
    }
    setDeleteError('')
    try {
      await intelApi.privacyDelete(password)
      setDeleted(true)
      setTimeout(() => {
        logout()
        navigate('/')
      }, 2500)
    } catch {
      setDeleteError(t('phase3.privacy.deleteFailed'))
    }
  }

  return (
    <div>
      <h1 className="page-title mb-2">{t('phase3.privacy.title')}</h1>
      <p className="text-sm text-gray-600 mb-4">{t('phase3.privacy.sub')}</p>

      {deleted && (
        <p className="text-sm font-semibold text-green-800 bg-green-50 border border-green-200 rounded-lg px-3 py-2 mb-4" role="status">
          {t('phase3.privacy.deleted')}
        </p>
      )}

      <div className="card mb-4">
        <h2 className="section-title mb-1">{t('phase3.privacy.exportTitle')}</h2>
        <p className="text-sm text-gray-600 mb-3">{t('phase3.privacy.exportBody')}</p>
        <button type="button" className="btn btn-primary" onClick={downloadExport}>
          {t('phase3.privacy.exportButton')}
        </button>
        {exportError && <p className="text-sm text-red-700 mt-2">{t('phase3.privacy.exportFailed')}</p>}
      </div>

      <div className="card mb-4">
        <h2 className="section-title mb-1">{t('phase3.privacy.consentsTitle')}</h2>
        <p className="text-sm text-gray-600 mb-3">{t('phase3.privacy.consentsBody')}</p>
        <dl className="text-sm space-y-1.5 mb-3">
          <div className="flex gap-2">
            <dt className="font-semibold text-gray-800">{t('phase3.privacy.organConsent')}:</dt>
            <dd className="text-gray-600">
              {consents?.organ_consent
                ? `${consents.organ_consent.consent_status}${consents.organ_consent.donation_intent ? ` (${consents.organ_consent.donation_intent})` : ''}`
                : t('phase3.privacy.notSet')}
            </dd>
          </div>
          <div className="flex gap-2">
            <dt className="font-semibold text-gray-800">{t('phase3.privacy.emergencyConsent')}:</dt>
            <dd className="text-gray-600">
              {consents?.emergency_profile
                ? consents.emergency_profile.consent_given
                  ? '✓'
                  : t('phase3.privacy.notSet')
                : t('phase3.privacy.notSet')}
            </dd>
          </div>
        </dl>
        {consents && consents.audit.length === 0 && (
          <p className="text-sm text-gray-500">{t('phase3.privacy.consentsEmpty')}</p>
        )}
        {consents && consents.audit.length > 0 && (
          <ul className="space-y-2">
            {consents.audit.map((a, i) => (
              <li key={i} className="text-sm border-b border-gray-100 pb-2 last:border-0">
                <span className="font-semibold text-gray-800">{a.action}</span>
                {a.entity_type && <span className="text-gray-500"> · {a.entity_type}</span>}
                <span className="text-xs text-gray-500 block">{formatDateTime(a.created_at)}</span>
              </li>
            ))}
          </ul>
        )}
      </div>

      <div className="card border-red-200">
        <h2 className="section-title mb-1 text-red-800">{t('phase3.privacy.deleteTitle')}</h2>
        <p className="text-sm text-gray-600 mb-3">{t('phase3.privacy.deleteBody')}</p>
        <form onSubmit={deleteAccount} className="space-y-3 max-w-md">
          <div>
            <label htmlFor="delete-password" className="block text-sm font-medium text-gray-700 mb-1">
              {t('phase3.privacy.deletePassword')}
            </label>
            <input
              id="delete-password"
              type="password"
              className="input w-full"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              autoComplete="current-password"
              required
            />
          </div>
          <div>
            <label htmlFor="delete-confirm" className="block text-sm font-medium text-gray-700 mb-1">
              {t('phase3.privacy.deleteConfirm')}
            </label>
            <input
              id="delete-confirm"
              type="text"
              className="input w-full font-latin"
              value={confirm}
              onChange={(e) => setConfirm(e.target.value)}
              placeholder="DELETE"
              autoComplete="off"
              required
            />
          </div>
          {deleteError && <p className="text-sm text-red-700">{deleteError}</p>}
          <button type="submit" className="btn btn-danger" disabled={deleted}>
            {t('phase3.privacy.deleteButton')}
          </button>
        </form>
      </div>
    </div>
  )
}
