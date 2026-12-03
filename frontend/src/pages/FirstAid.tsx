// Phase 2 — First aid guides (static, offline-friendly, Urdu-first).
// Steps are plain-language general information, not medical training.
import { useLang } from '../i18n'

const GUIDES = [
  { key: 'cpr', steps: 5 },
  { key: 'bleeding', steps: 4 },
  { key: 'burns', steps: 4 },
  { key: 'choking', steps: 4 },
] as const

export default function FirstAid() {
  const { t } = useLang()
  return (
    <div>
      <h1 className="page-title mb-2">{t('phase2.firstaid.title')}</h1>
      <p className="text-sm text-gray-600 mb-3">{t('phase2.firstaid.sub')}</p>
      <p className="text-sm font-semibold text-red-800 bg-red-50 border border-red-200 rounded-lg px-3 py-2 mb-4">
        {t('phase2.firstaid.callFirst')}{' '}
        <a href="tel:1122">1122</a>
      </p>
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {GUIDES.map((g) => (
          <div key={g.key} className="card">
            <h2 className="font-semibold text-gray-900 mb-1">{t(`phase2.firstaid.${g.key}.title`)}</h2>
            <p className="text-sm text-gray-600 mb-3">{t(`phase2.firstaid.${g.key}.intro`)}</p>
            <ol className="list-decimal ps-5 space-y-1.5 text-sm text-gray-700">
              {Array.from({ length: g.steps }, (_, i) => (
                <li key={i}>{t(`phase2.firstaid.${g.key}.s${i + 1}`)}</li>
              ))}
            </ol>
          </div>
        ))}
      </div>
      <p className="text-sm text-gray-500 mt-4">{t('phase2.firstaid.disclaimer')}</p>
    </div>
  )
}
