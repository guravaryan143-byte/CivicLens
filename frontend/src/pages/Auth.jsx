import { useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { useI18n, LANGS } from '../i18n/index.jsx'
import { useAuth } from '../lib/auth.jsx'
import { useMeta } from '../lib/meta.jsx'
import { Banner, Button, Field, inputCls } from '../components/ui.jsx'

function Shell({ title, children, footer }) {
  return (
    <div className="mx-auto grid max-w-5xl gap-10 px-4 py-12 sm:px-6 md:grid-cols-[1fr_minmax(0,24rem)]">
      <div className="hidden md:block">
        <h1 className="text-4xl font-semibold">{title}</h1>
      </div>
      <div>
        <h1 className="mb-5 text-3xl font-semibold md:hidden">{title}</h1>
        {children}
        <div className="mt-5 text-sm text-ink-soft">{footer}</div>
      </div>
    </div>
  )
}

const fieldError = (err, name) => err?.details?.find?.((d) => d.field === name)?.message

export function Login() {
  const { t } = useI18n()
  const { signIn } = useAuth()
  const { meta } = useMeta()
  const nav = useNavigate()
  const from = useLocation().state?.from
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)

  const submit = async (e) => {
    e.preventDefault()
    if (busy) return
    setBusy(true); setError(null)
    try {
      const user = await signIn(email, password)
      nav(from || (user.role === 'officer' ? '/officer' : '/report'), { replace: true })
    } catch (err) { setError(err) } finally { setBusy(false) }
  }
  return (
    <Shell title={t('auth.login.title')} footer={<>{t('auth.no_account')} <Link className="font-semibold text-enamel underline" to="/register">{t('nav.signup')}</Link></>}>
      <form onSubmit={submit} className="space-y-4" noValidate aria-busy={busy}>
        {error && <Banner tone="error">{error.message}</Banner>}
        <Field label={t('auth.email')} htmlFor="email"><input id="email" type="email" autoComplete="username" required className={inputCls} value={email} onChange={(e) => setEmail(e.target.value)} /></Field>
        <Field label={t('auth.password')} htmlFor="password"><input id="password" type="password" autoComplete="current-password" required className={inputCls} value={password} onChange={(e) => setPassword(e.target.value)} /></Field>
        <Button type="submit" loading={busy} className="w-full">{t('nav.signin')}</Button>
      </form>
      {meta?.demo_data_present && (
        <div className="mt-6 rounded border border-line bg-surface p-3 text-sm">
          <p className="font-semibold">{t('auth.demo.title')}</p>
          <p className="mt-1 text-xs text-ink-soft">{t('auth.demo.hint')}</p>
          <div className="mt-2 flex flex-wrap gap-2">
            <Button size="sm" variant="secondary" type="button" onClick={() => setEmail('citizen@civiclens.demo')}>{t('auth.demo.citizen')}</Button>
            <Button size="sm" variant="secondary" type="button" onClick={() => setEmail('officer.roads@civiclens.demo')}>{t('auth.demo.officer')}</Button>
          </div>
        </div>
      )}
    </Shell>
  )
}

export function Register() {
  const { t, lang } = useI18n()
  const { signUp } = useAuth()
  const nav = useNavigate()
  const [form, setForm] = useState({ full_name: '', email: '', password: '', preferred_language: lang })
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value })
  const submit = async (e) => {
    e.preventDefault()
    setBusy(true); setError(null)
    try { await signUp(form); nav('/report', { replace: true }) } catch (err) { setError(err) } finally { setBusy(false) }
  }
  return (
    <Shell title={t('auth.register.title')} footer={<>{t('auth.have_account')} <Link className="font-semibold text-enamel underline" to="/login">{t('nav.signin')}</Link></>}>
      <form onSubmit={submit} className="space-y-4" noValidate>
        {error && !error.details && <Banner tone="error">{error.message}</Banner>}
        <Field label={t('auth.name')} htmlFor="name" error={fieldError(error, 'full_name')}><input id="name" autoComplete="name" required minLength={2} className={inputCls} value={form.full_name} onChange={set('full_name')} /></Field>
        <Field label={t('auth.email')} htmlFor="reg-email" error={fieldError(error, 'email')}><input id="reg-email" type="email" autoComplete="email" required className={inputCls} value={form.email} onChange={set('email')} /></Field>
        <Field label={t('auth.password')} htmlFor="reg-pass" hint={t('auth.password.hint')} error={error?.code === 'weak_password' ? error.message : fieldError(error, 'password')}>
          <input id="reg-pass" type="password" autoComplete="new-password" required minLength={8} className={inputCls} value={form.password} onChange={set('password')} />
        </Field>
        <Field label={t('auth.language')} htmlFor="reg-lang">
          <select id="reg-lang" className={inputCls} value={form.preferred_language} onChange={set('preferred_language')}>
            {LANGS.map((l) => <option key={l.code} value={l.code}>{l.label}</option>)}
          </select>
        </Field>
        <Button type="submit" loading={busy} className="w-full">{t('nav.signup')}</Button>
      </form>
    </Shell>
  )
}
