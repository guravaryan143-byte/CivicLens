import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import en from './en.js'
import hi from './hi.js'
import mr from './mr.js'

export const LANGS = [
  { code: 'en', label: 'English', short: 'EN', locale: 'en-IN' },
  { code: 'hi', label: 'हिन्दी', short: 'हिं', locale: 'hi-IN' },
  { code: 'mr', label: 'मराठी', short: 'मरा', locale: 'mr-IN' },
]
const DICTS = { en, hi, mr }
const Ctx = createContext(null)
export const useI18n = () => useContext(Ctx)

export function translate(lang, key, vars) {
  const raw = DICTS[lang]?.[key] ?? en[key] ?? key
  return vars ? raw.replace(/\{(\w+)\}/g, (_, k) => (vars[k] ?? `{${k}}`)) : raw
}

export function I18nProvider({ children }) {
  const [lang, setLangState] = useState(() => {
    try {
      const saved = localStorage.getItem('civiclens.lang')
      if (saved && DICTS[saved]) return saved
    } catch { /* ignore */ }
    const nav = (navigator.language || 'en').slice(0, 2)
    return DICTS[nav] ? nav : 'en'
  })
  const setLang = useCallback((code) => {
    if (!DICTS[code]) return
    setLangState(code)
    try { localStorage.setItem('civiclens.lang', code) } catch { /* ignore */ }
  }, [])
  useEffect(() => { document.documentElement.lang = lang }, [lang])
  const value = useMemo(() => ({
    lang, setLang,
    locale: LANGS.find((l) => l.code === lang).locale,
    t: (key, vars) => translate(lang, key, vars),
  }), [lang, setLang])
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>
}
