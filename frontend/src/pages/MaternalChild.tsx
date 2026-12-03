// Phase 2 — Mother & child health: vaccination schedule, paediatrician
// and maternity links, reminder shortcut.
import { Link } from 'react-router-dom'
import { useLang } from '../i18n'

const SCHEDULE: { ageKey: string; listKey: string }[] = [
  { ageKey: 'phase2.maternal.vaccine.birth', listKey: 'phase2.maternal.vaccine.birthList' },
  { ageKey: 'phase2.maternal.vaccine.6w', listKey: 'phase2.maternal.vaccine.6wList' },
  { ageKey: 'phase2.maternal.vaccine.10w', listKey: 'phase2.maternal.vaccine.10wList' },
  { ageKey: 'phase2.maternal.vaccine.14w', listKey: 'phase2.maternal.vaccine.14wList' },
  { ageKey: 'phase2.maternal.vaccine.9m', listKey: 'phase2.maternal.vaccine.9mList' },
  { ageKey: 'phase2.maternal.vaccine.15m', listKey: 'phase2.maternal.vaccine.15mList' },
]

export default function MaternalChild() {
  const { t } = useLang()
  return (
    <div>
      <h1 className="page-title mb-2">{t('phase2.maternal.title')}</h1>
      <p className="text-sm text-gray-600 mb-4">{t('phase2.maternal.sub')}</p>

      <h2 className="section-title mb-2">{t('phase2.maternal.vaccineTitle')}</h2>
      <p className="text-sm text-gray-600 mb-3">{t('phase2.maternal.vaccineSub')}</p>
      <div className="card mb-4 overflow-x-auto">
        <table className="w-full text-sm">
          <thead>
            <tr className="text-start text-gray-500">
              <th className="text-start py-1 pe-3">{t('phase2.maternal.vaccine.age')}</th>
              <th className="text-start py-1">{t('phase2.maternal.vaccine.vaccines')}</th>
            </tr>
          </thead>
          <tbody>
            {SCHEDULE.map((row) => (
              <tr key={row.ageKey} className="border-t">
                <td className="py-2 pe-3 font-semibold text-gray-900 whitespace-nowrap">{t(row.ageKey)}</td>
                <td className="py-2 text-gray-700">{t(row.listKey)}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <p className="text-sm text-gray-500 mt-2">{t('phase2.maternal.vaccineNote')}</p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-4">
        <div className="card">
          <h2 className="font-semibold text-gray-900 mb-1">{t('phase2.maternal.paedsTitle')}</h2>
          <p className="text-sm text-gray-600 mb-3">{t('phase2.maternal.paedsSub')}</p>
          <Link className="btn btn-outline btn-sm" to="/doctors?specialty=Paediatrics">{t('phase2.maternal.paedsLink')}</Link>
        </div>
        <div className="card">
          <h2 className="font-semibold text-gray-900 mb-1">{t('phase2.maternal.maternityTitle')}</h2>
          <p className="text-sm text-gray-600 mb-3">{t('phase2.maternal.maternitySub')}</p>
          <Link className="btn btn-outline btn-sm" to="/hospitals?service=Maternity">{t('phase2.maternal.maternityLink')}</Link>
        </div>
      </div>

      <div className="card mb-4">
        <h2 className="font-semibold text-gray-900 mb-1">{t('phase2.maternal.reminderTitle')}</h2>
        <p className="text-sm text-gray-600 mb-3">{t('phase2.maternal.reminderSub')}</p>
        <Link className="btn btn-primary btn-sm" to="/my-health">{t('phase2.maternal.reminderLink')}</Link>
      </div>

      <p className="text-sm text-gray-500">{t('phase2.maternal.disclaimer')}</p>
    </div>
  )
}
