// First-visit-only onboarding walkthrough: 3 short steps in Urdu + English.
// Dismissal is persisted in localStorage, so it never shows again once the
// user completes or skips it. It never blocks the app.
import { useEffect, useState } from 'react'
import { useLang } from '../i18n'

const STORAGE_KEY = 'lifelink_onboarded'

const STEPS = [
  { titleKey: 'onboarding.step1.title', bodyKey: 'onboarding.step1.body' },
  { titleKey: 'onboarding.step2.title', bodyKey: 'onboarding.step2.body' },
  { titleKey: 'onboarding.step3.title', bodyKey: 'onboarding.step3.body' },
] as const

export default function Onboarding() {
  const { t } = useLang()
  const [visible, setVisible] = useState(false)
  const [step, setStep] = useState(0)

  useEffect(() => {
    try {
      if (!localStorage.getItem(STORAGE_KEY)) setVisible(true)
    } catch {
      // storage unavailable — show once per session instead of crashing
      setVisible(true)
    }
  }, [])

  const dismiss = () => {
    try {
      localStorage.setItem(STORAGE_KEY, '1')
    } catch {
      // storage unavailable — dismissal just doesn't persist
    }
    setVisible(false)
  }

  if (!visible) return null
  const last = step === STEPS.length - 1

  return (
    // Centered on every viewport (like Modal): the old `items-end` docked
    // the card to the bottom on phones, where the mobile browser's own
    // bottom toolbar / the toast stack could cover the Skip + Next buttons.
    // The card scrolls internally on short screens so the buttons are
    // always reachable.
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4" role="dialog" aria-label={t('onboarding.step1.title')}>
      <div className="absolute inset-0 bg-gray-900/40" aria-hidden="true" onClick={dismiss} />
      <div className="relative bg-white rounded-2xl shadow-xl max-w-md w-full p-6 max-h-[calc(100dvh-2rem)] overflow-y-auto">
        <div className="step-dots mb-4" role="progressbar" aria-valuenow={step + 1} aria-valuemin={1} aria-valuemax={STEPS.length} aria-label={t('onboarding.stepOf', { n: step + 1 })}>
          {STEPS.map((_, i) => (
            <span key={i} className={`step-dot ${i < step ? 'step-dot-done' : i === step ? 'step-dot-current' : ''}`} />
          ))}
        </div>
        <p className="text-xs text-gray-500">{t('onboarding.stepOf', { n: step + 1 })}</p>
        <h2 className="section-title mt-1">{t(STEPS[step].titleKey)}</h2>
        <p className="text-sm text-gray-600 mt-2 leading-relaxed">{t(STEPS[step].bodyKey)}</p>
        <div className="flex gap-2 mt-6 flex-wrap">
          {step > 0 && (
            <button type="button" className="btn btn-secondary" onClick={() => setStep((s) => s - 1)}>
              {t('onboarding.back')}
            </button>
          )}
          {last ? (
            <button type="button" className="btn btn-primary" onClick={dismiss}>
              {t('onboarding.gotIt')}
            </button>
          ) : (
            <button type="button" className="btn btn-primary" onClick={() => setStep((s) => s + 1)}>
              {t('onboarding.next')}
            </button>
          )}
          <button type="button" className="btn btn-ghost ms-auto" onClick={dismiss}>
            {t('onboarding.skip')}
          </button>
        </div>
      </div>
    </div>
  )
}
