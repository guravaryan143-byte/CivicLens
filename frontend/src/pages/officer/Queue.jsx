import { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { ChevronLeft, ChevronRight, Hourglass, Search, Users } from 'lucide-react'
import { api } from '../../lib/api.js'
import { useI18n } from '../../i18n/index.jsx'
import { CATEGORIES, DEPARTMENTS } from '../../lib/constants.js'
import { CategoryLabel, DemoTag, Plate, PriorityTag, SeverityMark, StatusChip } from '../../components/Badges.jsx'
import { Button, Empty, ErrorState, Spinner, inputCls } from '../../components/ui.jsx'
import { formatDuration, relativeTime, slaState } from '../../lib/format.js'

const PAGE_SIZE = 15

export default function Queue() {
  const { t, locale } = useI18n()
  const [params, setParams] = useSearchParams()
  const get = (k, d = '') => params.get(k) ?? d
  const [search, setSearch] = useState(get('q'))
  const [state, setState] = useState({ data: null, error: null, loading: true })
  const page = Number(get('page', 1))

  const setParam = (k, v) => {
    const next = new URLSearchParams(params)
    v ? next.set(k, v) : next.delete(k)
    if (k !== 'page') next.delete('page')
    setParams(next, { replace: true })
  }
  useEffect(() => { const h = setTimeout(() => { if (search !== get('q')) setParam('q', search) }, 350); return () => clearTimeout(h) }, [search]) // eslint-disable-line

  const query = { status: get('status', 'open'), category: get('category'), department: get('department'), assignee: get('assignee'), min_severity: get('min'), q: get('q'), sla: get('sla'), sort: get('sort', 'priority'), page, page_size: PAGE_SIZE }
  const key = JSON.stringify(query)
  const load = () => {
    setState((s) => ({ ...s, loading: true, error: null }))
    api.officer.queue(query).then((data) => setState({ data, error: null, loading: false })).catch((error) => setState({ data: null, error, loading: false }))
  }
  useEffect(load, [key]) // eslint-disable-line

  const total = state.data?.total ?? 0
  const pages = Math.max(1, Math.ceil(total / PAGE_SIZE))
  const sel = (k, def = '') => ({ value: get(k, def), onChange: (e) => setParam(k, e.target.value === def ? '' : e.target.value) })

  return (
    <div className="mx-auto max-w-7xl space-y-5 px-4 py-8 sm:px-6">
      <div>
        <h1 className="text-3xl font-semibold">{t('queue.title')}</h1>
        <p className="mt-1 text-sm text-ink-soft">{t('queue.lead')}</p>
      </div>

      <form role="search" onSubmit={(e) => e.preventDefault()} className="grid gap-3 rounded border border-line bg-surface p-3 sm:grid-cols-2 lg:grid-cols-4">
        <label className="relative sm:col-span-2">
          <span className="sr-only">{t('common.search')}</span>
          <Search className="pointer-events-none absolute left-3 top-3 size-4 text-ink-soft" aria-hidden />
          <input className={`${inputCls} pl-9`} placeholder={t('queue.search')} value={search} onChange={(e) => setSearch(e.target.value)} maxLength={80} />
        </label>
        <select aria-label={t('queue.f.status')} className={inputCls} {...sel('status', 'open')}>
          <option value="open">{t('queue.status.open')}</option><option value="all">{t('queue.status.all')}</option>
          {['submitted', 'acknowledged', 'assigned', 'in_progress', 'resolved', 'rejected', 'duplicate'].map((s) => <option key={s} value={s}>{t(`status.${s}`)}</option>)}
        </select>
        <select aria-label={t('queue.f.sort')} className={inputCls} {...sel('sort', 'priority')}>
          <option value="priority">{t('queue.sort.priority')}</option><option value="sla">{t('queue.sort.sla')}</option><option value="newest">{t('queue.sort.newest')}</option>
        </select>
        <select aria-label={t('queue.f.category')} className={inputCls} {...sel('category')}>
          <option value="">{t('common.all_categories')}</option>{CATEGORIES.map((c) => <option key={c} value={c}>{t(`cat.${c}`)}</option>)}
        </select>
        <select aria-label={t('queue.f.department')} className={inputCls} {...sel('department')}>
          <option value="">{t('queue.all_departments')}</option>{DEPARTMENTS.map((d) => <option key={d} value={d}>{t(`dept.${d}`)}</option>)}
        </select>
        <select aria-label={t('queue.f.assignee')} className={inputCls} {...sel('assignee')}>
          <option value="">{t('queue.assignee.any')}</option><option value="me">{t('queue.assignee.me')}</option><option value="unassigned">{t('common.unassigned')}</option>
        </select>
        <div className="flex items-center gap-4">
          <select aria-label={t('map.filter.severity')} className={inputCls} {...sel('min')}>
            <option value="">{t('map.severity.any')}</option>{[2, 3, 4, 5].map((s) => <option key={s} value={s}>{t('map.severity.min', { n: s })}</option>)}
          </select>
          <label className="flex items-center gap-2 whitespace-nowrap text-sm font-semibold"><input type="checkbox" checked={get('sla') === 'breached'} onChange={(e) => setParam('sla', e.target.checked ? 'breached' : '')} />{t('queue.sla_breached')}</label>
        </div>
      </form>

      {state.error ? <ErrorState error={state.error} t={t} onRetry={load} /> : !state.data ? <Spinner label={t('common.loading')} /> : state.data.items.length === 0 ? <Empty title={t('queue.empty')} /> : (
        <>
          <p className="text-sm text-ink-soft" role="status">{state.loading ? t('common.loading') : t('queue.count', { n: total })}</p>
          <div className="overflow-x-auto rounded border border-line bg-surface">
            <table className="w-full min-w-[56rem] text-left text-sm">
              <caption className="sr-only">{t('queue.title')}</caption>
              <thead className="bg-surface-2 text-xs text-ink-soft">
                <tr>{['id', 'issue', 'severity', 'priority', 'status', 'assignee', 'sla'].map((h) => <th key={h} scope="col" className="px-3 py-2 font-bold">{t(`queue.col.${h}`)}</th>)}</tr>
              </thead>
              <tbody className="divide-y divide-line">
                {state.data.items.map((r) => {
                  const sla = slaState(r.sla_due_at, r.status)
                  return (
                    <tr key={r.public_id} className="hover:bg-surface-2/60">
                      <td className="px-3 py-2.5 align-top"><Link to={`/reports/${r.public_id}`} className="inline-block"><Plate id={r.public_id} /></Link>{r.is_demo && <div className="mt-1"><DemoTag /></div>}</td>
                      <td className="max-w-xs px-3 py-2.5 align-top">
                        <Link to={`/reports/${r.public_id}`} className="font-semibold hover:text-enamel"><CategoryLabel category={r.category} /></Link>
                        <p className="mt-0.5 line-clamp-2 text-ink-soft">{r.summary}</p>
                        <p className="mt-0.5 flex items-center gap-3 text-xs text-ink-soft"><span>{r.address_text || '—'}</span><span className="inline-flex items-center gap-1"><Users className="size-3" aria-hidden />{r.supporters}</span><span>{relativeTime(r.created_at, locale)}</span></p>
                      </td>
                      <td className="px-3 py-2.5 align-top"><SeverityMark severity={r.severity} withLabel={false} />{r.severity_source === 'officer' && <p className="text-xs text-ink-soft">{t('src.officer')}</p>}</td>
                      <td className="px-3 py-2.5 align-top"><PriorityTag level={r.priority_level} score={r.priority_score} />{r.priority_override && <p className="mt-0.5 text-xs text-ink-soft">{t('queue.overridden')}</p>}</td>
                      <td className="px-3 py-2.5 align-top"><StatusChip status={r.status} /></td>
                      <td className="px-3 py-2.5 align-top">{r.assigned_to?.name || <span className="text-ink-soft">{t('common.unassigned')}</span>}</td>
                      <td className="px-3 py-2.5 align-top">
                        {sla?.closed ? <span className="text-ink-soft">—</span> : sla && (
                          <span className={`inline-flex items-center gap-1 whitespace-nowrap text-xs font-semibold ${sla.breached ? 'text-danger' : 'text-ink-soft'}`}><Hourglass className="size-3.5" aria-hidden />{sla.breached ? t('sla.overdue', { d: formatDuration(sla.hours, t) }) : t('sla.due', { d: formatDuration(sla.hours, t) })}</span>
                        )}
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
          <nav className="flex items-center justify-between" aria-label={t('queue.pagination')}>
            <Button variant="secondary" size="sm" icon={ChevronLeft} disabled={page <= 1} onClick={() => setParam('page', String(page - 1))}>{t('common.prev')}</Button>
            <span className="text-sm text-ink-soft">{t('queue.page', { p: page, n: pages })}</span>
            <Button variant="secondary" size="sm" disabled={page >= pages} onClick={() => setParam('page', String(page + 1))}>{t('common.next')}<ChevronRight className="size-4" aria-hidden /></Button>
          </nav>
        </>
      )}
    </div>
  )
}
