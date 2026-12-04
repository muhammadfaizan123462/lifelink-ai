import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { useAuth } from '../auth'
import { useLang } from '../i18n'
import { bloodApi, emergencyApi, formatDate, formatDateTime, healthLabApi, intelApi, organApi, BloodRequest, EmergencyContact, EmergencyProfile, Screening, OrganConsent } from '../api'
import { getA11ySettings, saveA11ySettings, FontSize } from '../a11y'
import EmptyState from '../components/EmptyState'
import { StatusBadge } from '../components/Badge'

const GROUPS = ['A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-']

// Phase 1: the user's own emergency contacts (max 3) + saved emergency
// profile (consent-gated). Contact numbers are private to the owner.
function EmergencyContactsSection() {
  const { t } = useLang()
  const [contacts, setContacts] = useState<EmergencyContact[]>([])
  const [name, setName] = useState('')
  const [phone, setPhone] = useState('')
  const [relation, setRelation] = useState('')
  const [isWhatsapp, setIsWhatsapp] = useState(true)
  const [msg, setMsg] = useState('')
  const [error, setError] = useState('')

  const load = () => emergencyApi.listContacts().then(setContacts).catch(() => {})
  useEffect(() => { load() }, [])

  const add = async () => {
    setError('')
    setMsg('')
    if (contacts.length >= 3) {
      setError(t('phase1.emergency.maxReached'))
      return
    }
    try {
      const c = await emergencyApi.addContact({ name, phone, relation: relation || undefined, is_whatsapp: isWhatsapp })
      setContacts([...contacts, c])
      setName('')
      setPhone('')
      setRelation('')
      setMsg(t('phase1.emergency.contactAdded'))
    } catch (err) {
      setError(err instanceof Error ? err.message : t('common.loadError'))
    }
  }
  const remove = async (id: number) => {
    try {
      await emergencyApi.deleteContact(id)
      setContacts(contacts.filter((c) => c.id !== id))
      setMsg(t('phase1.emergency.contactDeleted'))
    } catch (err) {
      setError(err instanceof Error ? err.message : t('common.loadError'))
    }
  }

  return (
    <div className="card mt-6">
      <h2 className="font-semibold mb-1">{t('phase1.emergency.contactsTitle')}</h2>
      <p className="text-sm text-gray-500 mb-3">{t('phase1.emergency.contactsIntro')}</p>
      {contacts.length === 0 ? (
        <p className="text-sm text-gray-500 mb-3">{t('phase1.emergency.noContacts')}</p>
      ) : (
        <ul className="space-y-2 text-sm mb-3">
          {contacts.map((c) => (
            <li key={c.id} className="flex gap-2 flex-wrap items-center justify-between">
              <span><strong>{c.name}</strong> — {c.phone}{c.relation ? ` (${c.relation})` : ''}{c.is_whatsapp ? ' · WhatsApp' : ''}</span>
              <button className="btn btn-outline btn-sm" onClick={() => remove(c.id)}>{t('phase1.emergency.delete')}</button>
            </li>
          ))}
        </ul>
      )}
      {contacts.length < 3 && (
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
          <input className="input" placeholder={t('phase1.emergency.name')} value={name} onChange={(e) => setName(e.target.value)} />
          <input className="input" placeholder={t('phase1.emergency.phone')} value={phone} onChange={(e) => setPhone(e.target.value)} />
          <input className="input" placeholder={t('phase1.emergency.relation')} value={relation} onChange={(e) => setRelation(e.target.value)} />
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" checked={isWhatsapp} onChange={(e) => setIsWhatsapp(e.target.checked)} />
            {t('phase1.emergency.whatsapp')}
          </label>
          <button className="btn btn-primary btn-sm self-start" disabled={!name.trim() || !phone.trim()} onClick={add}>{t('phase1.emergency.addContact')}</button>
        </div>
      )}
      {msg && <p className="text-sm text-green-700 mt-2">{msg}</p>}
      {error && <p className="text-sm text-red-700 mt-2">{error}</p>}
    </div>
  )
}

function EmergencyProfileSection() {
  const { t } = useLang()
  const [profile, setProfile] = useState<EmergencyProfile | null>(null)
  const [fullName, setFullName] = useState('')
  const [bloodGroup, setBloodGroup] = useState('')
  const [allergies, setAllergies] = useState('')
  const [medications, setMedications] = useState('')
  const [preferredHospital, setPreferredHospital] = useState('')
  const [notes, setNotes] = useState('')
  const [consent, setConsent] = useState(false)
  const [msg, setMsg] = useState('')
  const [error, setError] = useState('')

  useEffect(() => {
    emergencyApi.getProfile()
      .then((p) => {
        setProfile(p)
        setFullName(p.full_name || '')
        setBloodGroup(p.blood_group || '')
        setAllergies(p.allergies || '')
        setMedications(p.medications || '')
        setPreferredHospital(p.preferred_hospital || '')
        setNotes(p.notes || '')
        setConsent(p.consent_given)
      })
      .catch(() => {})
  }, [])

  const save = async () => {
    setError('')
    setMsg('')
    if (!consent) {
      setError(t('phase1.emergency.consentRequired'))
      return
    }
    try {
      const p = await emergencyApi.saveProfile({
        full_name: fullName || undefined,
        blood_group: bloodGroup || undefined,
        allergies: allergies || undefined,
        medications: medications || undefined,
        preferred_hospital: preferredHospital || undefined,
        notes: notes || undefined,
        consent_given: true,
      })
      setProfile(p)
      setMsg(t('phase1.emergency.profileSaved'))
    } catch (err) {
      setError(err instanceof Error ? err.message : t('common.loadError'))
    }
  }

  return (
    <div className="card mt-4">
      <h2 className="font-semibold mb-1">{t('phase1.emergency.profileTitle')}</h2>
      <p className="text-sm text-gray-500 mb-3">{t('phase1.emergency.profileIntro')}</p>
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
        <input className="input" placeholder={t('phase1.emergency.fullName')} value={fullName} onChange={(e) => setFullName(e.target.value)} />
        <select className="input" value={bloodGroup} onChange={(e) => setBloodGroup(e.target.value)}>
          <option value="">{t('phase1.emergency.bloodGroup')}</option>
          {GROUPS.map((g) => <option key={g} value={g}>{g}</option>)}
        </select>
        <input className="input" placeholder={t('phase1.emergency.allergies')} value={allergies} onChange={(e) => setAllergies(e.target.value)} />
        <input className="input" placeholder={t('phase1.emergency.medications')} value={medications} onChange={(e) => setMedications(e.target.value)} />
        <input className="input" placeholder={t('phase1.emergency.preferredHospital')} value={preferredHospital} onChange={(e) => setPreferredHospital(e.target.value)} />
        <input className="input" placeholder={t('phase1.emergency.notes')} value={notes} onChange={(e) => setNotes(e.target.value)} />
      </div>
      <label className="flex items-start gap-2 text-sm mt-3">
        <input type="checkbox" checked={consent} onChange={(e) => setConsent(e.target.checked)} className="mt-1" />
        {t('phase1.emergency.consent')}
      </label>
      {profile?.consent_at && (
        <p className="text-xs text-gray-500 mt-1">{t('auth.recorded')} {formatDateTime(profile.consent_at)}</p>
      )}
      <button className="btn btn-primary btn-sm mt-3" onClick={save}>{t('phase1.emergency.saveProfile')}</button>
      {msg && <p className="text-sm text-green-700 mt-2">{msg}</p>}
      {error && <p className="text-sm text-red-700 mt-2">{error}</p>}
    </div>
  )
}

// Phase 3: accessibility settings — text size + low-bandwidth mode.
// Stored on this device only (localStorage), applied app-wide immediately.
function AccessibilitySection() {
  const { t } = useLang()
  const [settings, setSettings] = useState(getA11ySettings())
  const [saved, setSaved] = useState(false)

  const update = (next: { fontSize?: FontSize; lowBandwidth?: boolean }) => {
    const merged = { ...settings, ...next }
    setSettings(merged)
    saveA11ySettings(merged)
    setSaved(true)
    setTimeout(() => setSaved(false), 3000)
  }

  return (
    <div className="card mt-4">
      <h2 className="font-semibold mb-1">{t('phase3.a11y.title')}</h2>
      <p className="text-sm text-gray-500 mb-3">{t('phase3.a11y.sub')}</p>
      <fieldset className="mb-3">
        <legend className="text-sm font-medium text-gray-700 mb-1">{t('phase3.a11y.fontSize')}</legend>
        <div className="flex gap-2 flex-wrap" role="radiogroup" aria-label={t('phase3.a11y.fontSize')}>
          {(['normal', 'large', 'xlarge'] as const).map((size) => (
            <button
              key={size}
              type="button"
              className={`btn btn-sm ${settings.fontSize === size ? 'btn-primary' : 'btn-secondary'}`}
              onClick={() => update({ fontSize: size })}
              aria-pressed={settings.fontSize === size}
            >
              {t(`phase3.a11y.${size === 'normal' ? 'fontNormal' : size === 'large' ? 'fontLarge' : 'fontXLarge'}`)}
            </button>
          ))}
        </div>
      </fieldset>
      <label className="flex items-start gap-2 text-sm">
        <input
          type="checkbox"
          checked={settings.lowBandwidth}
          onChange={(e) => update({ lowBandwidth: e.target.checked })}
          className="mt-1"
        />
        <span>
          <span className="font-medium">{t('phase3.a11y.lowBandwidth')}</span>
          <span className="block text-gray-500">{t('phase3.a11y.lowBandwidthDesc')}</span>
        </span>
      </label>
      {saved && <p className="text-sm text-green-700 mt-2">{t('phase3.a11y.saved')}</p>}
    </div>
  )
}

// Phase 3: the user's own donation count + thank-you badges. Badges are
// thank-you markers, never targets — the note says so, and the 90-day
// safe gap is repeated here.
function DonorBadgesSection() {
  const { t } = useLang()
  const [badges, setBadges] = useState<{ donation_count: number; badges: string[]; eligible: boolean; available_from?: string | null } | null>(null)

  useEffect(() => {
    intelApi.myBadges().then(setBadges).catch(() => setBadges(null))
  }, [])

  if (!badges) return null
  return (
    <div className="card mt-4">
      <h2 className="font-semibold mb-1">{t('phase3.badges.title')}</h2>
      {badges.donation_count === 0 ? (
        <p className="text-sm text-gray-500">{t('phase3.badges.none')}</p>
      ) : (
        <>
          <p className="text-sm text-gray-700 mb-2">{t('phase3.badges.count', { count: badges.donation_count })}</p>
          <div className="flex flex-wrap gap-2 mb-2">
            {badges.badges.map((b) => (
              <span key={b} className="inline-flex items-center text-xs font-bold px-2 py-0.5 rounded-full bg-green-50 text-green-800 border border-green-200">
                {t(`phase3.badges.${b}`)}
              </span>
            ))}
          </div>
          <p className="text-sm text-gray-600">
            {badges.eligible
              ? t('phase3.badges.eligible')
              : badges.available_from
                ? t('phase3.badges.waiting', { date: formatDate(badges.available_from) })
                : ''}
          </p>
        </>
      )}
      <p className="text-xs text-gray-500 mt-2">{t('phase3.badges.note')}</p>
    </div>
  )
}

export default function Profile() {
  const { user, loading: authLoading } = useAuth()
  const { t } = useLang()
  const [requests, setRequests] = useState<BloodRequest[]>([])
  const [screenings, setScreenings] = useState<Screening[]>([])
  const [consent, setConsent] = useState<OrganConsent | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    if (!user) return
    setLoading(true)
    Promise.allSettled([
      bloodApi.listRequests({}).then((r) => setRequests(r.filter((x) => x.id))),
      healthLabApi.myScreenings().then(setScreenings),
      organApi.myConsent().then(setConsent),
    ]).catch(() => {}).finally(() => setLoading(false))
  }, [user])

  if (authLoading) {
    return <div className="space-y-2" role="status" aria-label="Loading"><div className="skeleton h-16" /><div className="skeleton h-16" /><div className="skeleton h-16" /></div>
  }
  if (!user) {
    return <EmptyState title={t('auth.loginTitle')} body={t('auth.profileLoginBody')} action={<Link to="/login" className="btn btn-primary">{t('auth.login')}</Link>} />
  }

  const unitsLabel = (count: number) => t(count === 1 ? 'auth.unit' : 'auth.units', { count })

  return (
    <div>
      <h1 className="page-title mb-4">{t('auth.profileTitle')}</h1>
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div className="card">
          <h2 className="font-semibold mb-2">{t('auth.account')}</h2>
          <dl className="text-sm space-y-1">
            <div><span className="text-gray-500">{t('auth.name')}: </span>{user.name}</div>
            <div><span className="text-gray-500">{t('auth.role')}: </span>{user.role}</div>
            <div><span className="text-gray-500">{t('auth.city')}: </span>{user.city || '—'}</div>
            <div><span className="text-gray-500">{t('auth.verified')}: </span>{user.is_verified ? t('common.yes') : t('common.no')}</div>
          </dl>
          <div className="mt-3 flex gap-2 flex-wrap">
            <Link to="/blood/register" className="btn btn-outline">{t('auth.myDonorProfile')}</Link>
            <Link to="/organ" className="btn btn-outline">{t('auth.organConsent')}</Link>
          </div>
        </div>
        <div className="card">
          <h2 className="font-semibold mb-2">{t('auth.organConsentTitle')}</h2>
          {loading ? (
            // Skeleton matches the loaded consent line (one text row), so
            // the card doesn't shrink when the record arrives.
            <div className="space-y-2" role="status" aria-label="Loading"><div className="skeleton h-5 w-3/4" /></div>
          ) : consent ? (
            <p className="text-sm">{t('auth.status')}: <StatusBadge status={consent.consent_status} />{consent.referred_institution ? ` — ${consent.referred_institution}` : ''}{consent.consent_recorded_at ? ` · ${t('auth.recorded')} ${formatDate(consent.consent_recorded_at)}` : ''}</p>
          ) : (
            <p className="text-sm text-gray-500">{t('auth.noOrganConsent')}</p>
          )}
        </div>
      </div>

      <EmergencyContactsSection />
      <EmergencyProfileSection />
      <AccessibilitySection />
      <DonorBadgesSection />

      <h2 className="section-title mt-6 mb-3">{t('auth.myBloodRequests')}</h2>
      {loading ? (
        <div className="space-y-2" role="status" aria-label="Loading"><div className="skeleton h-16" /><div className="skeleton h-16" /><div className="skeleton h-16" /></div>
      ) : requests.length === 0 ? (
        <EmptyState title={t('auth.noBloodRequestsTitle')} body={t('auth.noBloodRequestsBody')} action={<Link to="/blood/request" className="btn btn-primary">{t('auth.requestBlood')}</Link>} />
      ) : (
        <div className="space-y-2">
          {requests.map((r) => (
            <Link key={r.id} to={`/blood/requests/${r.id}`} className="card card-link block no-underline">
              <span className="font-bold text-red-700">{r.blood_group}</span> — <span className="font-semibold text-gray-900">{unitsLabel(r.units)}</span>{' '}
              <StatusBadge status={r.status} />
              <span className="text-sm text-gray-500"> · {r.city} · {r.hospital_name || ''}</span>
            </Link>
          ))}
        </div>
      )}

      <h2 className="section-title mt-6 mb-3">{t('auth.myScreenings')}</h2>
      {loading ? (
        <div className="space-y-2" role="status" aria-label="Loading"><div className="skeleton h-16" /><div className="skeleton h-16" /><div className="skeleton h-16" /></div>
      ) : screenings.length === 0 ? (
        <EmptyState title={t('auth.noScreeningsTitle')} action={<Link to="/health-lab" className="btn btn-primary">{t('auth.openHealthLab')}</Link>} />
      ) : (
        <div className="space-y-2">
          {screenings.map((s) => (
            <div key={s.id} className="card text-sm">
              <span className="font-semibold">{s.screener_id}</span> — <StatusBadge status={s.result_band || '—'} />
              <span className="text-gray-500">{s.created_at ? ` · ${formatDateTime(s.created_at)}` : ''}</span>
              {s.doctor_review_requested && <span className="text-brand-600"> · {t('auth.doctorReviewRequested')} ({s.doctor_review_status || t('auth.pending')})</span>}
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
