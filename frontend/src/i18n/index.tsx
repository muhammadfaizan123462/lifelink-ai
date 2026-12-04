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
// Phase 3 — four languages: Urdu (default, RTL), English (LTR), Pashto
// (RTL) and Roman Urdu (Urdu in Latin script, LTR, for users who speak
// Urdu but do not read the Urdu script). Every domain also exports
// <domain>Ps and <domain>UrRoman. A key missing in Pashto or Roman Urdu
// falls back to Urdu, then English, then the key itself — so the app is
// fully usable in all four languages even where a translation is still
// missing. Pashto strings are agent-written and need a native-speaker
// check, like the Urdu ones.
import React, { createContext, useContext, useEffect, useMemo, useState } from 'react'
import { commonEn, commonUr, commonPs, commonUrRoman } from './common'
import { homeEn, homeUr, homePs, homeUrRoman } from './home'
import { bloodEn, bloodUr, bloodPs, bloodUrRoman } from './blood'
import { emergencyEn, emergencyUr, emergencyPs, emergencyUrRoman } from './emergency'
import { diseaseEn, diseaseUr, diseasePs, diseaseUrRoman } from './disease'
import { healthlabEn, healthlabUr, healthlabPs, healthlabUrRoman } from './healthlab'
import { organEn, organUr, organPs, organUrRoman } from './organ'
import { communityEn, communityUr, communityPs, communityUrRoman } from './community'
import { hospitalsEn, hospitalsUr, hospitalsPs, hospitalsUrRoman } from './hospitals'
import { marketplaceEn, marketplaceUr, marketplacePs, marketplaceUrRoman } from './marketplace'
import { chatEn, chatUr, chatPs, chatUrRoman } from './chat'
import { adminEn, adminUr } from './admin'
import { authEn, authUr, authPs, authUrRoman } from './auth'
import { phase1En, phase1Ur, phase1Ps, phase1UrRoman } from './phase1'
import { phase2En, phase2Ur, phase2Ps, phase2UrRoman } from './phase2'
import { phase3En, phase3Ur, phase3Ps, phase3UrRoman } from './phase3'

export type Lang = 'ur' | 'en' | 'ps' | 'ur-roman'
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
  ...phase3En,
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
  ...phase3Ur,
}
const ps: Dict = {
  ...commonPs,
  ...homePs,
  ...bloodPs,
  ...emergencyPs,
  ...diseasePs,
  ...healthlabPs,
  ...organPs,
  ...communityPs,
  ...hospitalsPs,
  ...marketplacePs,
  ...chatPs,
  ...authPs,
  ...phase1Ps,
  ...phase2Ps,
  ...phase3Ps,
}
const urRoman: Dict = {
  ...commonUrRoman,
  ...homeUrRoman,
  ...bloodUrRoman,
  ...emergencyUrRoman,
  ...diseaseUrRoman,
  ...healthlabUrRoman,
  ...organUrRoman,
  ...communityUrRoman,
  ...hospitalsUrRoman,
  ...marketplaceUrRoman,
  ...chatUrRoman,
  ...authUrRoman,
  ...phase1UrRoman,
  ...phase2UrRoman,
  ...phase3UrRoman,
}

// Fallback chain per language: Pashto and Roman Urdu fall back to Urdu
// (the language their speakers read) before English.
const dicts: Record<Lang, Dict> = { en, ur, ps, 'ur-roman': urRoman }
const FALLBACKS: Record<Lang, Lang[]> = {
  en: ['en'],
  ur: ['ur', 'en'],
  ps: ['ps', 'ur', 'en'],
  'ur-roman': ['ur-roman', 'ur', 'en'],
}
// <html lang> + dir per language. Roman Urdu is Latin script (LTR);
// Pashto is Arabic script (RTL), like Urdu.
const LANG_ATTRS: Record<Lang, { lang: string; dir: 'rtl' | 'ltr' }> = {
  ur: { lang: 'ur', dir: 'rtl' },
  en: { lang: 'en', dir: 'ltr' },
  ps: { lang: 'ps', dir: 'rtl' },
  'ur-roman': { lang: 'ur-Latn', dir: 'ltr' },
}
export const LANG_STORAGE_KEY = 'lifelink_lang'
export const ALL_LANGS: Lang[] = ['ur', 'en', 'ps', 'ur-roman']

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
      if (saved === 'en' || saved === 'ur' || saved === 'ps' || saved === 'ur-roman') return saved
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
    const attrs = LANG_ATTRS[lang]
    document.documentElement.lang = attrs.lang
    document.documentElement.dir = attrs.dir
  }, [lang])

  const t = useMemo(
    () =>
      (key: string, vars?: Record<string, string | number>): string => {
        // Walk the fallback chain (e.g. ps -> ur -> en) before giving up.
        let s: string | undefined
        for (const l of FALLBACKS[lang]) {
          s = dicts[l][key]
          if (s !== undefined) break
        }
        s = s ?? key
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
