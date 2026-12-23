import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../lib/api.js'
import { useI18n } from '../i18n/index.jsx'
import { CategoryLabel, Plate, SeverityMark, StatusChip } from '../components/Badges.jsx'
import { Empty, ErrorState, Spinner } from '../components/ui.jsx'
import { formatDate } from '../lib/format.js'
import { StatusTracker } from '../components/Panels.jsx'

export default function MyReports() {
  const { t, locale } = useI18n()
  const [state, setState] = useState({ items: null, error: null })
  const load = () => api.mine().then((r) => setState({ items: r.items, error: null })).catch((error) => setState({ items: null, error }))
  useEffect(() => { load() }, [])

  return (
    <div className="mx-auto max-w-4xl space-y-5 px-4 py-8 sm:px-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <h1 className="text-3xl font-semibold">{t('mine.title')}</h1>
        <Link to="/report" className="rounded bg-enamel px-4 py-2 text-sm font-semibold text-on-enamel">{t('home.cta.report')}</Link>
      </div>
      {state.error ? <ErrorState error={state.error} t={t} onRetry={load} /> : state.items === null ? <Spinner label={t('common.loading')} /> : state.items.length === 0 ? (
        <Empty title={t('mine.empty.title')} action={<Link className="font-semibold text-enamel underline" to="/report">{t('home.cta.report')}</Link>}>{t('mine.empty.body')}</Empty>
      ) : (
        <ul className="space-y-3">
          {state.items.map((r) => (
            <li key={r.public_id}>
              <Link to={`/reports/${r.public_id}`} className="block space-y-3 rounded border border-line bg-surface p-4 hover:border-enamel">
                <span className="flex flex-wrap items-center gap-2">
                  <Plate id={r.public_id} /><StatusChip status={r.status} />
                  {r.my_role === 'supporter' && <span className="rounded-full border border-line px-2 py-0.5 text-xs font-semibold">{t('mine.supporting')}</span>}
                  <span className="ml-auto text-xs text-ink-soft">{formatDate(r.created_at, locale)}</span>
                </span>
                <span className="block font-semibold"><CategoryLabel category={r.category} /></span>
                <span className="block text-sm text-ink-soft">{r.summary}</span>
                <StatusTracker status={r.status} />
                <span className="block text-xs text-ink-soft"><SeverityMark severity={r.severity} withLabel={false} /></span>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
