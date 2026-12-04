// Phase 2 — Personal health dashboard: screening history, vitals log
// (with a simple trend chart), reminders, print summary.
import { useEffect, useMemo, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { ecoApi, healthLabApi, VitalReading, HealthReminder, Screening, FamilyMember, formatDate, formatDateTime } from '../api'
import { useAuth } from '../auth'
import EmptyState from '../components/EmptyState'
import LoadError from '../components/LoadError'
import { useLang } from '../i18n'

function TrendChart({ readings, kind }: { readings: VitalReading[]; kind: string }) {
  // Simple SVG line chart of the last 10 readings of one kind. BP uses the
  // systolic number; sugar/weight use the value. No interpretation — a line
  // of the user's own numbers only.
  const points = useMemo(() => {
    const rows = readings
      .filter((r) => r.kind === kind)
      .slice(0, 10)
      .reverse()
    return rows.map((r) => (r.kind === 'bp' ? r.systolic ?? 0 : r.value ?? 0))
  }, [readings, kind])
  if (points.length < 2) return null
  const min = Math.min(...points)
  const max = Math.max(...points)
  const span = max - min || 1
  const w = 320
  const h = 80
  const xy = points.map((v, i) => {
    const x = (i / (points.length - 1)) * (w - 16) + 8
    const y = h - 8 - ((v - min) / span) * (h - 16)
    return `${x},${y}`
  })
  return (
    <svg viewBox={`0 0 ${w} ${h}`} className="w-full max-w-md" role="img" aria-label={kind}>
      <polyline points={xy.join(' ')} fill="none" stroke="#991b1b" strokeWidth="2" />
      {xy.map((p, i) => {
        const [x, y] = p.split(',').map(Number)
        return <circle key={i} cx={x} cy={y} r="3" fill="#991b1b" />
      })}
    </svg>
  )
}

export default function MyHealth() {
  const { t } = useLang()
  const { user } = useAuth()
  const [searchParams] = useSearchParams()
  const [screenings, setScreenings] = useState<Screening[]>([])
  const [vitals, setVitals] = useState<VitalReading[]>([])
  const [reminders, setReminders] = useState<HealthReminder[]>([])
  const [members, setMembers] = useState<FamilyMember[]>([])
  const [memberId, setMemberId] = useState(searchParams.get('member') || '')
  const [kind, setKind] = useState('bp')
  const [systolic, setSystolic] = useState('')
  const [diastolic, setDiastolic] = useState('')
  const [value, setValue] = useState('')
  const [vitalDate, setVitalDate] = useState('')
  const [vitalNotes, setVitalNotes] = useState('')
  const [remTitle, setRemTitle] = useState('')
  const [remKind, setRemKind] = useState('medication')
  const [remAt, setRemAt] = useState('')
  const [remRepeat, setRemRepeat] = useState('once')
  const [remMemberId, setRemMemberId] = useState('')
  const [msg, setMsg] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)

  const load = () => {
    setLoading(true)
    setError('')
    Promise.all([
      healthLabApi.myScreenings().then(setScreenings).catch(() => setScreenings([])),
      ecoApi.vitals().then(setVitals).catch(() => setVitals([])),
      ecoApi.reminders().then(setReminders).catch(() => setReminders([])),
      ecoApi.family().then(setMembers).catch(() => setMembers([])),
    ])
      .catch((e) => setError(e instanceof Error ? e.message : t('phase2.common.loadFailed')))
      .finally(() => setLoading(false))
  }
  useEffect(() => { load() }, [])

  const addVital = async () => {
    setMsg('')
    setError('')
    try {
      const data: Record<string, unknown> = { kind, member_id: memberId ? Number(memberId) : null }
      if (kind === 'bp') {
        data.systolic = Number(systolic)
        data.diastolic = Number(diastolic)
      } else {
        data.value = Number(value)
        data.unit = kind === 'sugar' ? 'mg/dL' : 'kg'
      }
      if (vitalDate) data.recorded_at = new Date(vitalDate).toISOString()
      if (vitalNotes) data.notes = vitalNotes
      await ecoApi.addVital(data)
      setMsg(t('phase2.myhealth.added'))
      setSystolic('')
      setDiastolic('')
      setValue('')
      setVitalNotes('')
      load()
    } catch (err) {
      setError(err instanceof Error ? err.message : t('phase2.common.loadFailed'))
    }
  }

  const addReminder = async () => {
    setMsg('')
    setError('')
    try {
      await ecoApi.addReminder({
        kind: remKind,
        title: remTitle,
        remind_at: new Date(remAt).toISOString(),
        repeat: remRepeat,
        member_id: remMemberId ? Number(remMemberId) : null,
      })
      setMsg(t('phase2.myhealth.reminderAdded'))
      setRemTitle('')
      setRemAt('')
      load()
    } catch (err) {
      setError(err instanceof Error ? err.message : t('phase2.common.loadFailed'))
    }
  }

  const vitalLabel = (v: VitalReading) =>
    v.kind === 'bp'
      ? `${v.systolic}/${v.diastolic}`
      : `${v.value ?? '—'}${v.unit ? ` ${v.unit}` : ''}`

  const kindLabel = (k: string) => {
    const key = `phase2.myhealth.kind.${k}`
    const v = t(key)
    return v === key ? k : v
  }

  return (
    <div>
      <h1 className="page-title mb-2">{t('phase2.myhealth.title')}</h1>
      <p className="text-sm text-gray-600 mb-4">{t('phase2.myhealth.sub')}</p>
      {msg && <div className="alert alert-success mb-3">{msg}</div>}
      {error && <div className="mb-3"><LoadError message={error} onRetry={load} /></div>}

      <div className="flex gap-2 flex-wrap mb-4">
        <button className="btn btn-outline" onClick={() => window.print()}>
          {t('phase2.myhealth.print')}
        </button>
        {/* Phase 3 — the full chronological view (screenings, vitals,
            donations, requests, appointments) lives on the timeline page. */}
        <Link to="/timeline" className="btn btn-outline">{t('phase3.timeline.title')}</Link>
      </div>
      <p className="text-xs text-gray-500 mb-4">{t('phase2.myhealth.printDisclaimer')}</p>

      {loading ? (
        <div className="space-y-2" role="status" aria-label={t('common.loading')}><div className="skeleton h-16" /><div className="skeleton h-16" /></div>
      ) : (
        <>
          <h2 className="section-title mb-3">{t('phase2.myhealth.screeningsTitle')}</h2>
          {screenings.length === 0 ? (
            <EmptyState title={t('phase2.myhealth.screeningsEmpty')} />
          ) : (
            <div className="space-y-2 mb-6">
              {screenings.slice(0, 5).map((s) => (
                <div key={s.id} className="card flex justify-between gap-2 flex-wrap">
                  <div>
                    <span className="font-semibold text-gray-900">{s.screener_id}</span>
                    <p className="text-sm text-gray-600">{s.result_band} — {s.result_text}</p>
                    <p className="text-xs text-gray-500">{s.created_at ? formatDateTime(s.created_at) : ''}</p>
                  </div>
                </div>
              ))}
              <p className="text-sm"><Link to="/health-lab">{t('phase2.myhealth.screeningsView')}</Link></p>
            </div>
          )}

          <h2 className="section-title mb-3">{t('phase2.myhealth.vitalsTitle')}</h2>
          <p className="text-sm text-gray-600 mb-3">{t('phase2.myhealth.vitalsSub')}</p>
          <div className="card mb-4">
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 mb-3">
              <div>
                <label className="label">{t('phase2.myhealth.forMember')}</label>
                <select className="input" value={memberId} onChange={(e) => setMemberId(e.target.value)}>
                  <option value="">{t('phase2.myhealth.myself')}</option>
                  {members.map((m) => <option key={m.id} value={m.id}>{m.name}</option>)}
                </select>
              </div>
              <div>
                <label className="label">{t('phase2.myhealth.kind')}</label>
                <select className="input" value={kind} onChange={(e) => setKind(e.target.value)}>
                  <option value="bp">{t('phase2.myhealth.kind.bp')}</option>
                  <option value="sugar">{t('phase2.myhealth.kind.sugar')}</option>
                  <option value="weight">{t('phase2.myhealth.kind.weight')}</option>
                </select>
              </div>
              {kind === 'bp' ? (
                <>
                  <div>
                    <label className="label">{t('phase2.myhealth.systolic')}</label>
                    <input type="number" className="input" value={systolic} onChange={(e) => setSystolic(e.target.value)} />
                  </div>
                  <div>
                    <label className="label">{t('phase2.myhealth.diastolic')}</label>
                    <input type="number" className="input" value={diastolic} onChange={(e) => setDiastolic(e.target.value)} />
                  </div>
                </>
              ) : (
                <div>
                  <label className="label">{t('phase2.myhealth.value')} ({kind === 'sugar' ? t('phase2.myhealth.unitSugar') : t('phase2.myhealth.unitWeight')})</label>
                  <input type="number" step="any" className="input" value={value} onChange={(e) => setValue(e.target.value)} />
                </div>
              )}
              <div>
                <label className="label">{t('phase2.myhealth.date')}</label>
                <input type="date" className="input" value={vitalDate} onChange={(e) => setVitalDate(e.target.value)} />
              </div>
            </div>
            <div className="mb-3">
              <label className="label">{t('phase2.myhealth.notes')}</label>
              <input className="input" value={vitalNotes} onChange={(e) => setVitalNotes(e.target.value)} />
            </div>
            <button className="btn btn-primary" onClick={addVital} disabled={!user}>{t('phase2.myhealth.addReading')}</button>
          </div>

          {vitals.length === 0 ? (
            <EmptyState title={t('phase2.myhealth.vitalsEmpty')} />
          ) : (
            <div className="space-y-2 mb-4">
              <h3 className="font-semibold text-gray-900">{t('phase2.myhealth.chartTitle')}</h3>
              {vitals.filter((v) => v.kind === 'bp').length >= 2 && (
                <div className="card mb-2"><TrendChart readings={vitals} kind="bp" /></div>
              )}
              {vitals.slice(0, 10).map((v) => (
                <div key={v.id} className="card flex justify-between gap-2 flex-wrap items-center">
                  <div>
                    <span className="font-semibold text-gray-900">{kindLabel(v.kind)}</span>{' '}
                    <span>{vitalLabel(v)}</span>
                    <span className="text-sm text-gray-500">
                      {v.member_name ? ` · ${v.member_name}` : ''} · {v.recorded_at ? formatDate(v.recorded_at) : ''}
                    </span>
                    {v.notes && <p className="text-sm text-gray-600">{v.notes}</p>}
                  </div>
                  <button
                    className="btn btn-outline btn-sm"
                    onClick={async () => {
                      try {
                        await ecoApi.deleteVital(v.id)
                        setMsg(t('phase2.myhealth.deleted'))
                        load()
                      } catch (err) {
                        setError(err instanceof Error ? err.message : t('phase2.common.loadFailed'))
                      }
                    }}
                  >
                    {t('common.delete')}
                  </button>
                </div>
              ))}
            </div>
          )}

          <h2 className="section-title mb-3">{t('phase2.myhealth.remindersTitle')}</h2>
          <p className="text-sm text-gray-600 mb-3">{t('phase2.myhealth.remindersSub')}</p>
          <div className="card mb-4">
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 mb-3">
              <div>
                <label className="label">{t('phase2.myhealth.reminderTitle')}</label>
                <input className="input" value={remTitle} onChange={(e) => setRemTitle(e.target.value)} placeholder={t('phase2.myhealth.reminderTitlePlaceholder')} />
              </div>
              <div>
                <label className="label">{t('phase2.myhealth.reminderKind')}</label>
                <select className="input" value={remKind} onChange={(e) => setRemKind(e.target.value)}>
                  <option value="medication">{t('phase2.myhealth.reminderKind.medication')}</option>
                  <option value="appointment">{t('phase2.myhealth.reminderKind.appointment')}</option>
                  <option value="vaccination">{t('phase2.myhealth.reminderKind.vaccination')}</option>
                  <option value="checkup">{t('phase2.myhealth.reminderKind.checkup')}</option>
                </select>
              </div>
              <div>
                <label className="label">{t('phase2.myhealth.remindAt')}</label>
                <input type="datetime-local" className="input" value={remAt} onChange={(e) => setRemAt(e.target.value)} />
              </div>
              <div>
                <label className="label">{t('phase2.myhealth.repeat')}</label>
                <select className="input" value={remRepeat} onChange={(e) => setRemRepeat(e.target.value)}>
                  <option value="once">{t('phase2.myhealth.repeat.once')}</option>
                  <option value="daily">{t('phase2.myhealth.repeat.daily')}</option>
                  <option value="weekly">{t('phase2.myhealth.repeat.weekly')}</option>
                </select>
              </div>
              <div>
                <label className="label">{t('phase2.myhealth.forMember')}</label>
                <select className="input" value={remMemberId} onChange={(e) => setRemMemberId(e.target.value)}>
                  <option value="">{t('phase2.myhealth.myself')}</option>
                  {members.map((m) => <option key={m.id} value={m.id}>{m.name}</option>)}
                </select>
              </div>
            </div>
            <button className="btn btn-primary" onClick={addReminder} disabled={!user || !remTitle || !remAt}>{t('phase2.myhealth.addReminder')}</button>
          </div>
          {reminders.length === 0 ? (
            <EmptyState title={t('phase2.myhealth.remindersEmpty')} />
          ) : (
            <div className="space-y-2">
              {reminders.map((r) => (
                <div key={r.id} className={`card flex justify-between gap-2 flex-wrap items-center ${r.is_done ? 'opacity-60' : ''}`}>
                  <div>
                    <span className="font-semibold text-gray-900">{r.title}</span>
                    <span className="text-sm text-gray-500">
                      {' · '}{t(`phase2.myhealth.reminderKind.${r.kind}`)}{' · '}
                      {r.remind_at ? formatDateTime(r.remind_at) : ''}{' · '}
                      {t(`phase2.myhealth.repeat.${r.repeat}`)}
                      {r.member_name ? ` · ${r.member_name}` : ''}
                    </span>
                  </div>
                  <div className="flex gap-2">
                    {!r.is_done && (
                      <button
                        className="btn btn-outline btn-sm"
                        onClick={async () => { await ecoApi.doneReminder(r.id); load() }}
                      >
                        {t('phase2.myhealth.markDone')}
                      </button>
                    )}
                    <button
                      className="btn btn-outline btn-sm"
                      onClick={async () => { await ecoApi.deleteReminder(r.id); load() }}
                    >
                      {t('common.delete')}
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </>
      )}
    </div>
  )
}
