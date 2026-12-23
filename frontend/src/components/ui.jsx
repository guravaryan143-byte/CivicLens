import { LoaderCircle, TriangleAlert, Info, X } from 'lucide-react'

const VARIANTS = {
  primary: 'bg-enamel text-on-enamel hover:brightness-110 border-transparent',
  secondary: 'bg-surface text-ink border-line hover:border-enamel hover:text-enamel',
  ghost: 'bg-transparent text-ink-soft border-transparent hover:bg-surface-2 hover:text-ink',
  danger: 'bg-danger text-white border-transparent hover:brightness-110',
}
const SIZES = { sm: 'px-3 py-1.5 text-sm', md: 'px-4 py-2.5 text-[0.95rem]', lg: 'px-6 py-3 text-base' }

export function Button({ variant = 'primary', size = 'md', loading = false, icon: Icon, className = '', children, disabled, ...rest }) {
  return (
    <button
      {...rest}
      disabled={disabled || loading}
      className={`inline-flex items-center justify-center gap-2 rounded border font-semibold transition-colors disabled:cursor-not-allowed disabled:opacity-55 ${VARIANTS[variant]} ${SIZES[size]} ${className}`}
    >
      {loading ? <LoaderCircle className="size-4 animate-spin" aria-hidden /> : Icon ? <Icon className="size-4" aria-hidden /> : null}
      {children}
    </button>
  )
}

export function Spinner({ label }) {
  return (
    <div role="status" className="flex items-center justify-center gap-2 py-10 text-ink-soft">
      <LoaderCircle className="size-5 animate-spin" aria-hidden />
      <span>{label}</span>
    </div>
  )
}

const BANNER = {
  error: 'border-danger bg-danger-soft text-ink',
  info: 'border-enamel bg-enamel-soft text-ink',
  warn: 'border-marigold bg-surface text-ink',
}
export function Banner({ tone = 'info', title, children, action, onClose }) {
  const Icon = tone === 'info' ? Info : TriangleAlert
  return (
    <div role={tone === 'error' ? 'alert' : 'status'} className={`flex gap-3 rounded border-l-4 p-3.5 text-sm ${BANNER[tone]}`}>
      <Icon className="mt-0.5 size-4 shrink-0" aria-hidden />
      <div className="min-w-0 flex-1">
        {title && <p className="font-semibold">{title}</p>}
        {children && <div className="text-ink-soft [&_strong]:text-ink">{children}</div>}
        {action && <div className="mt-2">{action}</div>}
      </div>
      {onClose && <button onClick={onClose} aria-label="Close" className="text-ink-soft hover:text-ink"><X className="size-4" /></button>}
    </div>
  )
}

export function Field({ label, hint, error, htmlFor, children, optional, optionalLabel }) {
  return (
    <div className="space-y-1.5">
      <label htmlFor={htmlFor} className="flex items-baseline justify-between text-sm font-semibold">
        <span>{label}</span>
        {optional && <span className="text-xs font-normal text-ink-soft">{optionalLabel}</span>}
      </label>
      {children}
      {hint && !error && <p className="text-xs text-ink-soft">{hint}</p>}
      {error && <p className="text-xs font-semibold text-danger" role="alert">{error}</p>}
    </div>
  )
}

export const inputCls = 'w-full rounded border border-line bg-surface px-3 py-2.5 text-[0.95rem] text-ink placeholder:text-ink-soft/70 focus:border-enamel'

export function Empty({ title, children, action }) {
  return (
    <div className="rounded border border-dashed border-line px-6 py-12 text-center">
      <p className="font-display text-lg font-semibold">{title}</p>
      {children && <p className="mx-auto mt-1 max-w-md text-sm text-ink-soft">{children}</p>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  )
}

export function ErrorState({ error, onRetry, t }) {
  return (
    <Banner tone="error" title={t('error.generic')} action={onRetry && <Button size="sm" variant="secondary" onClick={onRetry}>{t('common.retry')}</Button>}>
      {error?.message}
    </Banner>
  )
}

export function Segmented({ options, value, onChange, label }) {
  return (
    <div role="group" aria-label={label} className="inline-flex overflow-hidden rounded border border-line bg-surface">
      {options.map((o) => (
        <button
          key={o.value}
          type="button"
          aria-pressed={value === o.value}
          onClick={() => onChange(o.value)}
          className={`px-3 py-1.5 text-sm font-semibold transition-colors ${value === o.value ? 'bg-enamel text-on-enamel' : 'text-ink-soft hover:bg-surface-2'}`}
        >
          {o.label}
        </button>
      ))}
    </div>
  )
}
