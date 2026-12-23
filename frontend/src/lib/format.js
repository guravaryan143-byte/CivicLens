export function formatDate(value, locale, opts = { day: 'numeric', month: 'short', year: 'numeric' }) {
  if (!value) return ''
  return new Intl.DateTimeFormat(locale, opts).format(new Date(value))
}
export function formatDateTime(value, locale) {
  return formatDate(value, locale, { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })
}
export function relativeTime(value, locale, now = Date.now()) {
  if (!value) return ''
  const diff = new Date(value).getTime() - now
  const rtf = new Intl.RelativeTimeFormat(locale, { numeric: 'auto' })
  const mins = Math.round(diff / 60000)
  if (Math.abs(mins) < 60) return rtf.format(mins, 'minute')
  const hours = Math.round(mins / 60)
  if (Math.abs(hours) < 48) return rtf.format(hours, 'hour')
  return rtf.format(Math.round(hours / 24), 'day')
}
/** Remaining / overdue hours until an SLA deadline. */
export function slaState(dueAt, status, now = Date.now()) {
  if (!dueAt) return null
  if (['resolved', 'rejected', 'duplicate'].includes(status)) return { closed: true }
  const hours = (new Date(dueAt).getTime() - now) / 3600000
  return { breached: hours < 0, hours: Math.abs(hours) }
}
export function formatDuration(hours, t) {
  if (hours < 1) return t('time.lt_hour')
  if (hours < 48) return t('time.hours', { n: Math.round(hours) })
  return t('time.days', { n: Math.round(hours / 24) })
}
export const percent = (n, max) => `${Math.round((n / max) * 100)}%`
