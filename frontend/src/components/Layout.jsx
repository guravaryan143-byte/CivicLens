import { useEffect, useState } from 'react'
import { Link, NavLink, Outlet, useNavigate } from 'react-router-dom'
import { LogOut, Moon, Sun } from 'lucide-react'
import { LANGS, useI18n } from '../i18n/index.jsx'
import { useAuth } from '../lib/auth.jsx'
import { useMeta } from '../lib/meta.jsx'
import { Segmented } from './ui.jsx'

const Logo = () => (
  <svg width="26" height="26" viewBox="0 0 32 32" aria-hidden="true">
    <rect width="32" height="32" rx="3" fill="var(--enamel)" />
    <circle cx="16" cy="16" r="8" fill="none" stroke="var(--on-enamel)" strokeWidth="3" />
    <circle cx="16" cy="16" r="2.6" fill="#F2B400" />
  </svg>
)

function useTheme() {
  const [theme, setTheme] = useState(() => document.documentElement.dataset.theme || 'light')
  useEffect(() => {
    document.documentElement.dataset.theme = theme
    try { localStorage.setItem('civiclens.theme', theme) } catch { /* ignore */ }
  }, [theme])
  return [theme, () => setTheme((x) => (x === 'dark' ? 'light' : 'dark'))]
}

export default function Layout() {
  const { t, lang, setLang } = useI18n()
  const { user, signOut, isOfficer } = useAuth()
  const { meta } = useMeta()
  const navigate = useNavigate()
  const [theme, toggleTheme] = useTheme()

  const links = isOfficer
    ? [['/officer', t('nav.queue'), true], ['/officer/insights', t('nav.insights')], ['/map', t('nav.map')]]
    : [['/report', t('nav.report')], ['/map', t('nav.map')], ...(user ? [['/my', t('nav.mine')]] : [])]
  const link = ({ isActive }) =>
    `whitespace-nowrap border-b-2 px-1 py-2 text-sm font-semibold ${isActive ? 'border-enamel text-enamel' : 'border-transparent text-ink-soft hover:text-ink'}`

  return (
    <div className="flex min-h-screen flex-col">
      <a href="#main" className="sr-only focus:not-sr-only focus:fixed focus:left-3 focus:top-3 focus:z-50 focus:rounded focus:bg-enamel focus:px-3 focus:py-2 focus:text-on-enamel">{t('nav.skip')}</a>
      {meta?.ai?.mode === 'mock' && (
        <div className="tape-label px-4 py-1.5 text-center text-xs font-bold" role="status">{t('banner.mock')}</div>
      )}
      <header className="sticky top-0 z-30 border-b border-line bg-paper/95 backdrop-blur">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center gap-x-6 gap-y-1 px-4 py-2 sm:px-6">
          <Link to="/" className="flex items-center gap-2 py-1" aria-label="CivicLens">
            <Logo /><span className="font-display text-xl font-semibold tracking-tight">CivicLens</span>
          </Link>
          <nav aria-label={t('nav.main')} className="order-last -mx-1 flex w-full gap-4 overflow-x-auto px-1 sm:order-none sm:w-auto sm:flex-1">
            {links.map(([to, label, end]) => <NavLink key={to} to={to} end={end} className={link}>{label}</NavLink>)}
          </nav>
          <div className="ml-auto flex items-center gap-2 sm:ml-0">
            <Segmented label={t('nav.language')} value={lang} onChange={setLang} options={LANGS.map((l) => ({ value: l.code, label: l.short }))} />
            <button type="button" onClick={toggleTheme} className="rounded border border-line bg-surface p-2 text-ink-soft hover:text-ink" aria-label={t('nav.theme')} title={t('nav.theme')}>
              {theme === 'dark' ? <Sun className="size-4" aria-hidden /> : <Moon className="size-4" aria-hidden />}
            </button>
            {user ? (
              <div className="flex items-center gap-2">
                <span className="hidden max-w-32 truncate text-sm text-ink-soft md:inline" title={user.email}>{user.full_name}</span>
                <button type="button" onClick={() => { signOut(); navigate('/') }} className="rounded border border-line bg-surface p-2 text-ink-soft hover:text-ink" aria-label={t('nav.signout')} title={t('nav.signout')}>
                  <LogOut className="size-4" aria-hidden />
                </button>
              </div>
            ) : (
              <Link to="/login" className="rounded bg-enamel px-3 py-1.5 text-sm font-semibold text-on-enamel">{t('nav.signin')}</Link>
            )}
          </div>
        </div>
      </header>
      <main id="main" className="flex-1"><Outlet /></main>
      <footer className="border-t border-line px-4 py-6 text-center text-xs text-ink-soft sm:px-6">
        <p>{t('footer.sdg')}</p>
        <p className="mt-1">{t('footer.privacy')}</p>
      </footer>
    </div>
  )
}
