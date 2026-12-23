import { useEffect, useMemo, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { api } from '../lib/api.js'
import { useI18n } from '../i18n/index.jsx'
import { CATEGORIES } from '../lib/constants.js'
import { ReportMap, SeverityLegend } from '../components/Map.jsx'
import { CategoryLabel, DemoTag, Plate, SeverityMark, StatusChip } from '../components/Badges.jsx'
import { Empty, ErrorState, Spinner, inputCls } from '../components/ui.jsx'
import { relativeTime } from '../lib/format.js'

export default function MapPage() {
  const { t, locale } = useI18n()
  const [params, setParams] = useSearchParams()
  const category = params.get('category') || ''
  const scope = params.get('scope') || 'open'
  const minSeverity = params.get('min') || ''
  const [data, setData] = useState({ items: [], loading: true, error: null })
  const [selected, setSelected] = useState(null)
  const [reloadKey, setReloadKey] = useState(0)

  useEffect(() => {
    const ctrl = new AbortController()
    const status = scope === 'open' ? 'submitted,acknowledged,assigned,in_progress' : scope === 'resolved' ? 'resolved' : undefined
    setData((d) => ({ ...d, loading: true, error: null }))
    api.publicReports({ category, status, min_severity: minSeverity, limit: 500 }, ctrl.signal)
      .then((r) => setData({ items: r.items, loading: false, error: null }))
      .catch((error) => { if (error.name !== 'AbortError') setData({ items: [], loading: false, error }) })
    return () => ctrl.abort()
  }, [category, scope, minSeverity, reloadKey])

  const set = (k) => (e) => { const next = new URLSearchParams(params); e.target.value ? next.set(k, e.target.value) : next.delete(k); setParams(next, { replace: true }) }
  const list = useMemo(() => data.items, [data.items])

  return (
    <div className="mx-auto flex max-w-7xl flex-col px-4 py-6 sm:px-6">
      <div className="mb-4 flex flex-wrap items-end justify-between gap-3">
        <h1 className="text-3xl font-semibold">{t('map.title')}</h1>
        <div className="flex flex-wrap gap-2">
          <select aria-label={t('map.filter.scope')} className={`${inputCls} w-auto`} value={scope} onChange={set('scope')}>
            <option value="open">{t('map.scope.open')}</option><option value="resolved">{t('map.scope.resolved')}</option><option value="all">{t('map.scope.all')}</option>
          </select>
          <select aria-label={t('map.filter.category')} className={`${inputCls} w-auto`} value={category} onChange={set('category')}>
            <option value="">{t('common.all_categories')}</option>
            {CATEGORIES.map((c) => <option key={c} value={c}>{t(`cat.${c}`)}</option>)}
          </select>
          <select aria-label={t('map.filter.severity')} className={`${inputCls} w-auto`} value={minSeverity} onChange={set('min')}>
            <option value="">{t('map.severity.any')}</option>
            {[2, 3, 4, 5].map((s) => <option key={s} value={s}>{t('map.severity.min', { n: s })}</option>)}
          </select>
        </div>
      </div>
      <SeverityLegend className="mb-3" />
      {data.error ? <ErrorState error={data.error} t={t} onRetry={() => setReloadKey((k) => k + 1)} /> : (
        <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_22rem]">
          <div className="h-[60vh] min-h-[22rem] overflow-hidden rounded border border-line lg:h-[calc(100vh-14rem)]" role="region" aria-label={t('map.title')}>
            <ReportMap reports={list} selectedId={selected} onSelect={setSelected} />
          </div>
          <div className="lg:max-h-[calc(100vh-14rem)] lg:overflow-y-auto">
            <p className="mb-2 text-sm text-ink-soft" role="status">{data.loading ? t('common.loading') : t('map.count', { n: list.length })}</p>
            {data.loading && !list.length ? <Spinner label={t('common.loading')} /> : !list.length ? <Empty title={t('map.empty')} /> : (
              <ul className="divide-y divide-line rounded border border-line bg-surface">
                {list.map((r) => (
                  <li key={r.public_id} className={selected === r.public_id ? 'bg-enamel-soft' : ''}>
                    <Link to={`/reports/${r.public_id}`} onMouseEnter={() => setSelected(r.public_id)} onFocus={() => setSelected(r.public_id)} className="block space-y-1 px-3 py-2.5 hover:bg-surface-2">
                      <span className="flex flex-wrap items-center gap-2"><Plate id={r.public_id} /><StatusChip status={r.status} />{r.is_demo && <DemoTag />}</span>
                      <span className="block text-sm font-semibold"><CategoryLabel category={r.category} /></span>
                      <span className="block truncate text-sm text-ink-soft">{r.summary}</span>
                      <span className="flex items-center justify-between text-xs text-ink-soft"><SeverityMark severity={r.severity} withLabel={false} /><span>{relativeTime(r.created_at, locale)} · {t('detail.supporters', { n: r.supporters })}</span></span>
                    </Link>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
      )}
    </div>
  )
}
