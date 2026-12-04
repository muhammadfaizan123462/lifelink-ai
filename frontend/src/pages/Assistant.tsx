// Phase 3 — AI navigation assistant (rule-based, no LLM).
// Helps the user find things in LifeLink AI — doctors, hospitals, blood,
// pharmacy, first aid — in Urdu, English, Pashto or Roman Urdu. It NEVER
// diagnoses, never names a medicine or a dose, and never replaces a doctor.
// Urgent symptoms get ONLY the red-flag escalation (call 1122 / 115 now).
import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { formatDateTime, intelApi, AssistantAnswer, AssistantMessage } from '../api'
import { useAuth } from '../auth'
import { useLang } from '../i18n'

const QUICK_KEYS = ['q1', 'q2', 'q3', 'q4', 'q5', 'q6'] as const

interface Turn {
  question: string
  answer: AssistantAnswer
}

export default function Assistant() {
  const { t, lang } = useLang()
  const { user } = useAuth()
  const [turns, setTurns] = useState<Turn[]>([])
  const [history, setHistory] = useState<AssistantMessage[]>([])
  const [input, setInput] = useState('')
  const [sending, setSending] = useState(false)
  const [error, setError] = useState(false)
  const bottomRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (!user) return
    intelApi.assistantHistory().then(setHistory).catch(() => {})
  }, [user])

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [turns])

  if (!user) {
    return (
      <div className="card max-w-xl">
        <h1 className="page-title mb-2">{t('phase3.assistant.loginTitle')}</h1>
        <p className="text-sm text-gray-600 mb-4">{t('phase3.assistant.loginBody')}</p>
        <Link to="/login" className="btn btn-primary">{t('phase3.assistant.login')}</Link>
      </div>
    )
  }

  const ask = async (message: string) => {
    const q = message.trim()
    if (!q || sending) return
    setInput('')
    setSending(true)
    setError(false)
    try {
      const answer = await intelApi.askAssistant(q, lang)
      setTurns((prev) => [...prev, { question: q, answer }])
      intelApi.assistantHistory().then(setHistory).catch(() => {})
    } catch {
      setError(true)
    } finally {
      setSending(false)
    }
  }

  return (
    <div>
      <h1 className="page-title mb-2">{t('phase3.assistant.title')}</h1>
      <p className="text-sm text-gray-600 mb-4">{t('phase3.assistant.sub')}</p>

      <div className="card mb-4" aria-live="polite">
        {turns.length === 0 && (
          <p className="text-sm text-gray-500 mb-3">{t('phase3.assistant.empty')}</p>
        )}
        {turns.map((turn, i) => (
          <div key={i} className="mb-4">
            <div className="flex justify-end mb-1.5">
              <div className="bg-brand-600 text-white rounded-xl rounded-br-sm px-3 py-2 text-sm max-w-[85%]">
                {turn.question}
              </div>
            </div>
            <div
              className={`rounded-xl rounded-bl-sm px-3 py-2 text-sm max-w-[85%] ${
                turn.answer.red_flag ? 'bg-red-50 border border-red-300 text-red-900 font-semibold' : 'bg-gray-100 text-gray-800'
              }`}
            >
              {turn.answer.red_flag && (
                <p className="mb-1">
                  {t('phase3.assistant.redFlag')}{' '}
                  <a href="tel:1122" className="font-bold">1122</a>
                </p>
              )}
              <p className="whitespace-pre-line">{turn.answer.answer}</p>
              {turn.answer.links.length > 0 && (
                <div className="flex flex-wrap gap-2 mt-2">
                  {turn.answer.links.map((l) => (
                    <Link key={l.to} to={l.to} className="btn btn-secondary btn-sm">
                      {l.label}
                    </Link>
                  ))}
                </div>
              )}
            </div>
          </div>
        ))}
        {sending && <p className="text-sm text-gray-500">{t('phase3.assistant.thinking')}</p>}
        {error && <p className="text-sm text-red-700">{t('phase3.assistant.failed')}</p>}
        <div ref={bottomRef} />
      </div>

      <form
        className="flex gap-2 mb-4"
        onSubmit={(e) => {
          e.preventDefault()
          ask(input)
        }}
      >
        <label htmlFor="assistant-input" className="sr-only">
          {t('phase3.assistant.placeholder')}
        </label>
        <input
          id="assistant-input"
          className="input flex-1"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder={t('phase3.assistant.placeholder')}
          maxLength={1000}
          autoComplete="off"
        />
        <button type="submit" className="btn btn-primary" disabled={sending || !input.trim()}>
          {t('phase3.assistant.send')}
        </button>
      </form>

      <p className="text-sm text-gray-600 mb-2">{t('phase3.assistant.tryAsking')}</p>
      <div className="flex flex-wrap gap-2 mb-6">
        {QUICK_KEYS.map((k) => (
          <button key={k} type="button" className="btn btn-secondary btn-sm" onClick={() => ask(t(`phase3.assistant.${k}`))}>
            {t(`phase3.assistant.${k}`)}
          </button>
        ))}
      </div>

      {history.length > 0 && (
        <div className="card">
          <h2 className="section-title mb-3">{t('phase3.assistant.historyTitle')}</h2>
          <ul className="space-y-2">
            {history.map((m) => (
              <li key={m.id} className="text-sm border-b border-gray-100 pb-2 last:border-0">
                <div className="font-semibold text-gray-800">{m.body}</div>
                <div className="text-xs text-gray-500">{formatDateTime(m.created_at)}</div>
              </li>
            ))}
          </ul>
        </div>
      )}

      <p className="text-sm text-gray-500 mt-4">{t('phase3.assistant.disclaimer')}</p>
    </div>
  )
}
