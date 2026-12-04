// Phase 3 — personal health timeline: screenings, vitals, reminders,
// appointments, blood requests, donor responses and donations in one
// chronological list (newest first). The user can print it to show a doctor.
// "Just me" filters family members' vitals/reminders out; "Everyone" shows
// the whole household the user manages. Nothing here is interpreted —
// vitals show the raw number, never a diagnosis.
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { formatDateTime, intelApi, TimelineItem } from '../api'
import { useAuth } from '../auth'
import { StatusBadge } from '../components/Badge'
import { useLang } from '../i18n'

const KIND_KEYS: Record<string, string> = {
  screening: 'phase3.timeline.kind.screening',
  vital: 'phase3.timeline.kind.vital',
  reminder: 'phase3.timeline.kind.reminder',
  appointment: 'phase3.timeline.kind.appointment',
  blood_request: 'phase3.timeline.kind.blood_request',
  donation_response: 'phase3.timeline.kind.donation_response',
  donation: 'phase3.timeline.kind.donation',
}

export default function Timeline() {
  const { t } = useLang()
  const { user } = useAuth()
  const [items, setItems] = useState<TimelineItem[]>([])
  const [loading, setLoading] = useState(true)
  const [filter, setFilter] = useState<'all' | 'me'>('all')

  useEffect(() => {
    if (!user) return
    setLoading(true)
    intelApi
      .timeline(filter === 'me' ? user.id : undefined)
      .then(setItems)
      .catch(() => setItems([]))
      .finally(() => setLoading(false))
  }, [user, filter])

  if (!user) {
    return (
      <div className="card max-w-xl">
        <h1 className="page-title mb-2">{t('phase3.timeline.loginTitle')}</h1>
        <p className="text-sm text-gray-600 mb-4">{t('phase3.timeline.loginBody')}</p>
        <Link to="/login" className="btn btn-primary">{t('phase3.timeline.login')}</Link>
      </div>
    )
  }

  return (
    <div>
      <div className="flex flex-wrap items-start justify-between gap-3 mb-4">
        <div>
          <h1 className="page-title mb-2">{t('phase3.timeline.title')}</h1>
          <p className="text-sm text-gray-600">{t('phase3.timeline.sub')}</p>
        </div>
        <button type="button" className="btn btn-secondary btn-sm" onClick={() => window.print()}>
          {t('phase3.timeline.print')}
        </button>
      </div>

      <div className="flex gap-2 mb-4" role="group" aria-label={t('phase3.timeline.title')}>
        <button
          type="button"
          className={`btn btn-sm ${filter === 'all' ? 'btn-primary' : 'btn-secondary'}`}
          onClick={() => setFilter('all')}
          aria-pressed={filter === 'all'}
        >
          {t('phase3.timeline.filterAll')}
        </button>
        <button
          type="button"
          className={`btn btn-sm ${filter === 'me' ? 'btn-primary' : 'btn-secondary'}`}
          onClick={() => setFilter('me')}
          aria-pressed={filter === 'me'}
        >
          {t('phase3.timeline.filterMe')}
        </button>
      </div>

      {loading ? (
        <div className="card" role="status" aria-label="Loading">
          <div className="skeleton h-6 w-1/2 mb-3" />
          <div className="skeleton h-4 w-full mb-2" />
          <div className="skeleton h-4 w-3/4" />
        </div>
      ) : items.length === 0 ? (
        <div className="card">
          <p className="text-sm text-gray-600">{t('phase3.timeline.empty')}</p>
        </div>
      ) : (
        <ol className="space-y-3">
          {items.map((item, i) => (
            <li key={`${item.kind}-${i}`} className="card">
              <div className="flex flex-wrap items-center gap-2 mb-1">
                <span className="inline-flex items-center text-xs font-bold px-2 py-0.5 rounded-full bg-brand-50 text-brand-700 border border-brand-100">
                  {t(KIND_KEYS[item.kind] ?? 'phase3.timeline.kind.screening')}
                </span>
                {item.member_name && <span className="text-xs text-gray-500">{item.member_name}</span>}
                <span className="text-xs text-gray-500 ms-auto">{formatDateTime(item.date)}</span>
              </div>
              <div className="font-semibold text-gray-900 text-sm">{item.title}</div>
              {item.detail && <div className="text-sm text-gray-600 mt-0.5">{item.detail}</div>}
              {item.status && <div className="mt-1"><StatusBadge status={item.status} /></div>}
              {item.link && (
                <Link to={item.link} className="text-sm">
                  {t('phase3.timeline.viewDetails')}
                </Link>
              )}
            </li>
          ))}
        </ol>
      )}
    </div>
  )
}
