// Phase 2 — Family health profiles (consent-gated member CRUD).
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { ecoApi, FamilyMember } from '../api'
import { useAuth } from '../auth'
import EmptyState from '../components/EmptyState'
import LoadError from '../components/LoadError'
import { useLang } from '../i18n'

const RELATIONS = ['mother', 'father', 'spouse', 'child', 'sibling', 'other']
const BLOOD_GROUPS = ['A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-']

export default function Family() {
  const { t } = useLang()
  const { user } = useAuth()
  const [members, setMembers] = useState<FamilyMember[]>([])
  const [name, setName] = useState('')
  const [relation, setRelation] = useState('')
  const [birthYear, setBirthYear] = useState('')
  const [bloodGroup, setBloodGroup] = useState('')
  const [notes, setNotes] = useState('')
  const [consent, setConsent] = useState(false)
  const [editing, setEditing] = useState<FamilyMember | null>(null)
  const [msg, setMsg] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)

  const load = () => {
    setLoading(true)
    setError('')
    ecoApi.family()
      .then(setMembers)
      .catch((e) => setError(e instanceof Error ? e.message : t('phase2.common.loadFailed')))
      .finally(() => setLoading(false))
  }
  useEffect(() => { load() }, [])

  const resetForm = () => {
    setName('')
    setRelation('')
    setBirthYear('')
    setBloodGroup('')
    setNotes('')
    setConsent(false)
    setEditing(null)
  }

  const submit = async () => {
    setMsg('')
    setError('')
    try {
      const data: Record<string, unknown> = {
        name,
        relation: relation || undefined,
        birth_year: birthYear ? Number(birthYear) : undefined,
        blood_group: bloodGroup || undefined,
        notes: notes || undefined,
        consent_given: consent,
      }
      if (editing) {
        await ecoApi.updateFamilyMember(editing.id, data)
        setMsg(t('phase2.family.updated'))
      } else {
        await ecoApi.addFamilyMember(data)
        setMsg(t('phase2.family.added'))
      }
      resetForm()
      load()
    } catch (err) {
      setError(err instanceof Error ? err.message : t('phase2.common.loadFailed'))
    }
  }

  const startEdit = (m: FamilyMember) => {
    setEditing(m)
    setName(m.name)
    setRelation(m.relation || '')
    setBirthYear(m.birth_year ? String(m.birth_year) : '')
    setBloodGroup(m.blood_group || '')
    setNotes(m.notes || '')
    setConsent(true)
    setMsg('')
  }

  const relationLabel = (r?: string | null) => {
    if (!r) return ''
    const key = `phase2.family.relation.${r}`
    const v = t(key)
    return v === key ? r : v
  }

  return (
    <div>
      <h1 className="page-title mb-2">{t('phase2.family.title')}</h1>
      <p className="text-sm text-gray-600 mb-4">{t('phase2.family.sub')}</p>
      {msg && <div className="alert alert-success mb-3">{msg}</div>}
      {error && <div className="mb-3"><LoadError message={error} onRetry={load} /></div>}

      <div className="card mb-4">
        <h2 className="font-semibold mb-3">{editing ? t('phase2.family.edit') : t('phase2.family.add')}</h2>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 mb-3">
          <div>
            <label className="label">{t('phase2.family.name')}</label>
            <input className="input" value={name} onChange={(e) => setName(e.target.value)} />
          </div>
          <div>
            <label className="label">{t('phase2.family.relation')}</label>
            <select className="input" value={relation} onChange={(e) => setRelation(e.target.value)}>
              <option value="">{t('common.select')}</option>
              {RELATIONS.map((r) => <option key={r} value={r}>{relationLabel(r)}</option>)}
            </select>
          </div>
          <div>
            <label className="label">{t('phase2.family.birthYear')}</label>
            <input type="number" className="input" value={birthYear} onChange={(e) => setBirthYear(e.target.value)} placeholder="1990" />
          </div>
          <div>
            <label className="label">{t('phase2.family.bloodGroup')}</label>
            <select className="input" value={bloodGroup} onChange={(e) => setBloodGroup(e.target.value)}>
              <option value="">{t('common.select')}</option>
              {BLOOD_GROUPS.map((g) => <option key={g} value={g}>{g}</option>)}
            </select>
          </div>
        </div>
        <div className="mb-3">
          <label className="label">{t('phase2.family.notes')}</label>
          <input className="input" value={notes} onChange={(e) => setNotes(e.target.value)} />
        </div>
        <label className="flex items-start gap-2 text-sm mb-3">
          <input type="checkbox" className="mt-1" checked={consent} onChange={(e) => setConsent(e.target.checked)} />
          {t('phase2.family.consent')}
        </label>
        <div className="flex gap-2">
          <button className="btn btn-primary" onClick={submit} disabled={!user || !name || !consent}>
            {editing ? t('common.save') : t('phase2.family.add')}
          </button>
          {editing && <button className="btn btn-outline" onClick={resetForm}>{t('common.cancel')}</button>}
        </div>
        {!consent && <p className="text-sm text-gray-500 mt-2">{t('phase2.family.consentRequired')}</p>}
      </div>

      {loading ? (
        <div className="space-y-2" role="status" aria-label={t('common.loading')}><div className="skeleton h-16" /><div className="skeleton h-16" /></div>
      ) : members.length === 0 ? (
        <EmptyState title={t('phase2.family.empty')} />
      ) : (
        <div className="space-y-2">
          {members.map((m) => (
            <div key={m.id} className="card">
              <div className="flex justify-between gap-2 flex-wrap items-start">
                <div>
                  <span className="font-semibold text-gray-900">{m.name}</span>
                  <p className="text-sm text-gray-600 mt-1">
                    {[relationLabel(m.relation), m.birth_year, m.blood_group].filter(Boolean).join(' · ')}
                  </p>
                  {m.notes && <p className="text-sm text-gray-600">{m.notes}</p>}
                </div>
                <div className="flex gap-2 flex-wrap">
                  <Link className="btn btn-outline btn-sm" to={`/my-health?member=${m.id}`}>
                    {t('phase2.family.viewHealth')}
                  </Link>
                  <button className="btn btn-outline btn-sm" onClick={() => startEdit(m)}>{t('phase2.family.edit')}</button>
                  <button
                    className="btn btn-outline btn-sm"
                    onClick={async () => {
                      try {
                        await ecoApi.deleteFamilyMember(m.id)
                        setMsg(t('phase2.family.deleted'))
                        load()
                      } catch (err) {
                        setError(err instanceof Error ? err.message : t('phase2.common.loadFailed'))
                      }
                    }}
                  >
                    {t('phase2.family.delete')}
                  </button>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
