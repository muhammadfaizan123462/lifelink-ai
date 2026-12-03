// LifeLink AI — translation system.
// One dictionary per domain (src/i18n/<domain>.ts), each exporting <domain>En
// and <domain>Ur. Keys are namespaced, e.g. "nav.home", "home.hero.title".
// The provider defaults to Urdu (Urdu-first), persists the choice in
// localStorage, and sets <html lang> + dir so the whole public UI flips to RTL.
// Admin pages stay English-first (they do not use t()).
// API-provided content (hospital names, post bodies, screener questions,
// disease feature labels, organ info text) is data, not UI chrome, and stays
// in the language the API returns it. All Urdu strings are agent-written and
// still need a native-speaker check.
import React, { createContext, useContext, useEffect, useMemo, useState } from 'react'
import { commonEn, commonUr } from './common'
import { homeEn, homeUr } from './home'
import { bloodEn, bloodUr } from './blood'
import { emergencyEn, emergencyUr } from './emergency'
import { diseaseEn, diseaseUr } from './disease'
import { healthlabEn, healthlabUr } from './healthlab'
import { organEn, organUr } from './organ'
import { communityEn, communityUr } from './community'
import { hospitalsEn, hospitalsUr } from './hospitals'
import { marketplaceEn, marketplaceUr } from './marketplace'
import { chatEn, chatUr } from './chat'
import { adminEn, adminUr } from './admin'
import { authEn, authUr } from './auth'
import { phase1En, phase1Ur } from './phase1'
import { phase2En, phase2Ur } from './phase2'

export type Lang = 'ur' | 'en'
export type Dict = Record<string, string>

const en: Dict = {
  ...commonEn,
  ...homeEn,
  ...bloodEn,
  ...emergencyEn,
  ...diseaseEn,
  ...healthlabEn,
  ...organEn,
  ...communityEn,
  ...hospitalsEn,
  ...marketplaceEn,
  ...chatEn,
  ...adminEn,
  ...authEn,
  ...phase1En,
  ...phase2En,
}
const ur: Dict = {
  ...commonUr,
  ...homeUr,
  ...bloodUr,
  ...emergencyUr,
  ...diseaseUr,
  ...healthlabUr,
  ...organUr,
  ...communityUr,
  ...hospitalsUr,
  ...marketplaceUr,
  ...chatUr,
  ...adminUr,
  ...authUr,
  ...phase1Ur,
  ...phase2Ur,
}

const dicts: Record<Lang, Dict> = { en, ur }
export const LANG_STORAGE_KEY = 'lifelink_lang'

interface LangCtx {
  lang: Lang
  setLang: (l: Lang) => void
  /** Translate a namespaced key, e.g. t('nav.home'). {name} placeholders are
   * replaced from vars. Falls back to English, then to the key itself. */
  t: (key: string, vars?: Record<string, string | number>) => string
}

const LangContext = createContext<LangCtx>({
  lang: 'ur',
  setLang: () => {},
  t: (k) => k,
})

export function useLang(): LangCtx {
  return useContext(LangContext)
}

export function LanguageProvider({ children }: { children: React.ReactNode }) {
  const [lang, setLangState] = useState<Lang>(() => {
    try {
      const saved = localStorage.getItem(LANG_STORAGE_KEY)
      if (saved === 'en' || saved === 'ur') return saved
    } catch {
      // storage unavailable — fall through to the default
    }
    return 'ur'
  })

  const setLang = (l: Lang) => {
    setLangState(l)
    try {
      localStorage.setItem(LANG_STORAGE_KEY, l)
    } catch {
      // storage unavailable — the choice just doesn't persist
    }
  }

  useEffect(() => {
    document.documentElement.lang = lang === 'ur' ? 'ur' : 'en'
    document.documentElement.dir = lang === 'ur' ? 'rtl' : 'ltr'
  }, [lang])

  const t = useMemo(
    () =>
      (key: string, vars?: Record<string, string | number>): string => {
        let s = dicts[lang][key] ?? dicts.en[key] ?? key
        if (vars) {
          for (const [k, v] of Object.entries(vars)) s = s.split(`{${k}}`).join(String(v))
        }
        return s
      },
    [lang],
  )

  const value = useMemo(() => ({ lang, setLang, t }), [lang, t])
  return <LangContext.Provider value={value}>{children}</LangContext.Provider>
}
