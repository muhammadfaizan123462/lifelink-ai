import { useLang } from '../i18n'

export function BloodDisclaimer() {
  const { t } = useLang()
  return (
    <div className="alert alert-warning mb-4">
      {t('blood.disclaimer')}
    </div>
  )
}
