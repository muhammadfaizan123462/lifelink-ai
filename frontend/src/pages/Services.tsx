// Phase 2 — Services hub: one page linking to every ecosystem directory.
import { Link } from 'react-router-dom'
import { useLang } from '../i18n'

const CARDS: { to: string; titleKey: string; descKey: string }[] = [
  { to: '/doctors', titleKey: 'phase2.services.doctors', descKey: 'phase2.services.doctorsDesc' },
  { to: '/appointments', titleKey: 'phase2.services.appointments', descKey: 'phase2.services.appointmentsDesc' },
  { to: '/pharmacy', titleKey: 'phase2.services.pharmacy', descKey: 'phase2.services.pharmacyDesc' },
  { to: '/labs', titleKey: 'phase2.services.labs', descKey: 'phase2.services.labsDesc' },
  { to: '/ambulance', titleKey: 'phase2.services.ambulance', descKey: 'phase2.services.ambulanceDesc' },
  { to: '/first-aid', titleKey: 'phase2.services.firstAid', descKey: 'phase2.services.firstAidDesc' },
  { to: '/my-health', titleKey: 'phase2.services.myHealth', descKey: 'phase2.services.myHealthDesc' },
  { to: '/family', titleKey: 'phase2.services.family', descKey: 'phase2.services.familyDesc' },
  { to: '/learn', titleKey: 'phase2.services.learn', descKey: 'phase2.services.learnDesc' },
  { to: '/help', titleKey: 'phase2.services.help', descKey: 'phase2.services.helpDesc' },
  { to: '/drives', titleKey: 'phase2.services.drives', descKey: 'phase2.services.drivesDesc' },
  { to: '/maternal', titleKey: 'phase2.services.maternal', descKey: 'phase2.services.maternalDesc' },
  { to: '/elderly', titleKey: 'phase2.services.elderly', descKey: 'phase2.services.elderlyDesc' },
  // Phase 3 — intelligence
  { to: '/assistant', titleKey: 'phase3.services.assistant', descKey: 'phase3.services.assistantDesc' },
  { to: '/timeline', titleKey: 'phase3.services.timeline', descKey: 'phase3.services.timelineDesc' },
  { to: '/mental-health', titleKey: 'phase3.services.mentalHealth', descKey: 'phase3.services.mentalHealthDesc' },
  { to: '/privacy', titleKey: 'phase3.services.privacy', descKey: 'phase3.services.privacyDesc' },
]

export default function Services() {
  const { t } = useLang()
  return (
    <div>
      <h1 className="page-title mb-2">{t('phase2.services.title')}</h1>
      <p className="text-sm text-gray-600 mb-4">{t('phase2.services.sub')}</p>
      <p className="text-xs text-gray-500 mb-4">{t('phase2.common.demoNote')}</p>
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
        {CARDS.map((c) => (
          <Link key={c.to} to={c.to} className="card no-underline hover:shadow-md">
            <h2 className="font-semibold text-gray-900">{t(c.titleKey)}</h2>
            <p className="text-sm text-gray-600 mt-1">{t(c.descKey)}</p>
          </Link>
        ))}
      </div>
    </div>
  )
}
