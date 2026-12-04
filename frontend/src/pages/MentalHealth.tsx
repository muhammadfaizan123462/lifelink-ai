// Phase 3 — mental health support (public page, no sign-in needed).
// LifeLink AI does NOT offer counselling. This page lists free, confidential
// helplines in Pakistan that do. Numbers were verified against the
// organisations' own pages and independent listings in December 2026
// (see the note on the page); numbers change, so users should try the
// next one if one does not answer.
//   Umang Pakistan: 0311-7786264 (24/7, free) — one older listing shows
//   0317-4288665; do NOT use it.
//   Rozan: 0304-111-1741 (Mon–Fri 9–5) + toll-free 0800-22444.
//   Taskeen: 0316-8275336 (Mon–Sat 11–23) — one source lists
//   0311-783-3000; do NOT use it.
//   Punjab Safe City: dial 15, then press 7 (psychologist).
import { useLang } from '../i18n'

const HELPLINES = [
  { key: 'umang', number: '0311-7786264', tel: 'tel:03117786264', tollFree: null },
  { key: 'rozan', number: '0304-111-1741', tel: 'tel:03041111741', tollFree: '0800-22444' },
  { key: 'taskeen', number: '0316-8275336', tel: 'tel:03168275336', tollFree: null },
  { key: 'punjab', number: '15', tel: 'tel:15', tollFree: null },
] as const

const WHAT_HELPS = ['whatHelps1', 'whatHelps2', 'whatHelps3'] as const

export default function MentalHealth() {
  const { t } = useLang()
  return (
    <div>
      <h1 className="page-title mb-2">{t('phase3.mental.title')}</h1>
      <p className="text-sm text-gray-600 mb-4">{t('phase3.mental.sub')}</p>

      <p className="text-sm font-semibold text-red-800 bg-red-50 border border-red-200 rounded-lg px-3 py-2 mb-4">
        {t('phase3.mental.crisis')}{' '}
        <a href="tel:1122">1122</a>
        {' · '}
        <a href="tel:15">15</a>
      </p>

      <h2 className="section-title mb-3">{t('phase3.mental.helplinesTitle')}</h2>
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-6">
        {HELPLINES.map((h) => (
          <div key={h.key} className="card">
            <h3 className="font-semibold text-gray-900 mb-1">{t(`phase3.mental.${h.key}`)}</h3>
            <p className="text-sm text-gray-600 mb-3">{t(`phase3.mental.${h.key}Desc`)}</p>
            <a href={h.tel} className="text-lg font-bold font-latin" aria-label={`${t(`phase3.mental.${h.key}`)}: ${h.number}`}>
              {h.number}
            </a>
            {h.tollFree && (
              <p className="text-sm text-gray-600 mt-1">
                {t('phase3.mental.rozanTollFree')}{' '}
                <a href={`tel:${h.tollFree}`} className="font-latin">{h.tollFree}</a>
              </p>
            )}
          </div>
        ))}
      </div>
      <p className="text-sm text-gray-500 mb-6">{t('phase3.mental.checkedNote')}</p>

      <h2 className="section-title mb-3">{t('phase3.mental.whatHelpsTitle')}</h2>
      <ul className="list-disc ps-5 space-y-1.5 text-sm text-gray-700 mb-4">
        {WHAT_HELPS.map((k) => (
          <li key={k}>{t(`phase3.mental.${k}`)}</li>
        ))}
      </ul>
      <p className="text-sm text-gray-500">{t('phase3.mental.noAdvice')}</p>
    </div>
  )
}
