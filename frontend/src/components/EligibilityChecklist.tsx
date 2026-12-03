// Donor eligibility checklist — a guide only, never medical clearance.
// Shown on Become a Donor and Find Donors, in Urdu + English.
import { useLang } from '../i18n'

const ITEMS = [
  'blood.eligibility.age',
  'blood.eligibility.weight',
  'blood.eligibility.gap',
  'blood.eligibility.well',
  'blood.eligibility.conditions',
  'blood.eligibility.medicines',
  'blood.eligibility.recent',
  'blood.eligibility.pregnancy',
] as const

export default function EligibilityChecklist() {
  const { t } = useLang()
  return (
    <div className="card">
      <h2 className="font-semibold text-gray-900">{t('blood.eligibility.title')}</h2>
      <p className="text-sm text-gray-500 mt-1 leading-relaxed">{t('blood.eligibility.intro')}</p>
      <ul className="mt-3 space-y-2 text-sm text-gray-700">
        {ITEMS.map((key) => (
          <li key={key} className="flex gap-2 items-start">
            <span className="text-green-700 font-bold shrink-0" aria-hidden="true">✓</span>
            <span>{t(key)}</span>
          </li>
        ))}
      </ul>
      <p className="text-sm text-gray-700 mt-3 font-medium">{t('blood.eligibility.notSure')}</p>
      <p className="text-xs text-gray-500 mt-1">{t('blood.eligibility.notClearance')}</p>
    </div>
  )
}
