import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useAuth } from '../auth'
import { useLang } from '../i18n'

const ROLES = ['donor', 'patient', 'hospital_staff', 'organization'] as const
const ROLE_KEYS: Record<string, string> = {
  donor: 'auth.roleDonor',
  patient: 'auth.rolePatient',
  hospital_staff: 'auth.roleHospitalStaff',
  organization: 'auth.roleOrganization',
}

export default function Register() {
  const { register } = useAuth()
  const { t } = useLang()
  const navigate = useNavigate()
  const [form, setForm] = useState({ name: '', email: '', password: '', role: 'donor', city: 'Peshawar', phone: '' })
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const set = (k: string, v: string) => setForm((f) => ({ ...f, [k]: v }))

  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    setBusy(true)
    try {
      await register(form)
      navigate('/')
    } catch (err) {
      setError(err instanceof Error ? err.message : t('auth.registrationFailed'))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="max-w-md mx-auto">
      <h1 className="page-title mb-4">{t('auth.createAccount')}</h1>
      <form onSubmit={submit} className="card flex flex-col gap-3">
        {error && <div className="alert alert-error">{error}</div>}
        <div>
          <label className="label">{t('auth.fullName')}</label>
          <input className="input" required value={form.name} onChange={(e) => set('name', e.target.value)} />
        </div>
        <div>
          <label className="label">{t('auth.email')}</label>
          <input className="input" type="email" required value={form.email} onChange={(e) => set('email', e.target.value)} />
        </div>
        <div>
          <label className="label">{t('auth.password')}</label>
          <input className="input" type="password" required minLength={8} value={form.password} onChange={(e) => set('password', e.target.value)} />
        </div>
        <div>
          <label className="label">{t('auth.roleLabel')}</label>
          <select className="input" value={form.role} onChange={(e) => set('role', e.target.value)}>
            {ROLES.map((r) => (
              <option key={r} value={r}>{t(ROLE_KEYS[r])}</option>
            ))}
          </select>
        </div>
        <div>
          <label className="label">{t('auth.city')}</label>
          <input className="input" value={form.city} onChange={(e) => set('city', e.target.value)} />
        </div>
        <div>
          <label className="label">{t('auth.phoneOptional')}</label>
          <input className="input" value={form.phone} onChange={(e) => set('phone', e.target.value)} />
        </div>
        <button className="btn btn-primary" disabled={busy}>{busy ? t('auth.creating') : t('auth.register')}</button>
        <p className="text-sm text-gray-500">
          {t('auth.alreadyHaveAccount')} <Link to="/login">{t('auth.login')}</Link>
        </p>
      </form>
    </div>
  )
}
