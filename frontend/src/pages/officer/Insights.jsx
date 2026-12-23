import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Sparkles } from 'lucide-react'
import { Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { api } from '../../lib/api.js'
import { LANGS, useI18n } from '../../i18n/index.jsx'
import { HotspotMap } from '../../components/Map.jsx'
import { CategoryLabel, ProvenanceBadge } from '../../components/Badges.jsx'
import { Banner, Button, Empty, ErrorState, Segmented, Spinner, inputCls } from '../../components/ui.jsx'
import { SEVERITY_HEX } from '../../lib/constants.js'
import { formatDateTime } from '../../lib/format.js'

const axis = { tick: { fill: 'var(--ink-soft)', fontSize: 12 }, stroke: 'var(--line)' }
const tip = { contentStyle: { background: 'var(--surface)', border: '1px solid var(--line)', borderRadius: 4, color: 'var(--ink)' } }

function Figure({ label, value, tone }) {
  return (
    <div className="min-w-[8rem] border-l-2 pl-3" style={{ borderColor: tone || 'var(--line)' }}>
      <dt className="text-xs font-semibold text-ink-soft">{label}</dt>
      <dd className="font-display text-3xl font-semibold leading-tight">{value ?? '—'}</dd>
    </div>
  )
}

/** Minimal, safe Markdown: **bold**, "- " bullets, paragraphs. No HTML is ever injected. */
function BriefText({ content }) {
  const inline = (s) => s.split(/(\*\*[^*]+\*\*)/g).map((p, i) => (p.startsWith('**') && p.endsWith('**') ? <strong key={i}>{p.slice(2, -2)}</strong> : p))
  const blocks = []
  let list = []
  const flush = () => { if (list.length) { blocks.push(<ul key={`u${blocks.length}`} className="list-disc space-y-1 pl-5">{list.map((l, i) => <li key={i}>{inline(l)}</li>)}</ul>); list = [] } }
  content.split('\n').forEach((raw) => {
    const line = raw.trim()
    if (/^[-*]\s+/.test(line)) list.push(line.replace(/^[-*]\s+/, ''))
    else { flush(); if (line) blocks.push(<p key={`p${blocks.length}`}>{inline(line.replace(/^#+\s*/, ''))}</p>) }
  })
  flush()
  return <div className="space-y-2 text-sm">{blocks}</div>
}

export default function Insights() {
  const { t, lang, locale } = useI18n()
  const [days, setDays] = useState(30)
  const [state, setState] = useState({ data: null, error: null })
  const [spot, setSpot] = useState(null)
  const [brief, setBrief] = useState(null)
  const [briefLang, setBriefLang] = useState(lang)
  const [briefBusy, setBriefBusy] = useState(false)
  const [briefError, setBriefError] = useState(null)

  const load = () => { setState((s) => ({ ...s, error: null })); api.officer.analytics(days).then((data) => setState({ data, error: null })).catch((error) => setState({ data: null, error })) }
  useEffect(load, [days]) // eslint-disable-line
  useEffect(() => { api.officer.latestBrief().then((r) => setBrief(r.brief)).catch(() => {}) }, [])

  const makeBrief = async () => {
    setBriefBusy(true); setBriefError(null)
    try { setBrief(await api.officer.brief({ days, language: briefLang })) } catch (e) { setBriefError(e) } finally { setBriefBusy(false) }
  }

  if (state.error) return <div className="mx-auto max-w-3xl px-4 py-12"><ErrorState error={state.error} t={t} onRetry={load} /></div>
  if (!state.data) return <Spinner label={t('common.loading')} />
  const a = state.data
  const trend = a.trend.map((d) => ({ ...d, label: d.date.slice(5) }))
  const cats = a.by_category.map((c) => ({ ...c, name: t(`cat.${c.category}`) }))
  const sev = a.by_severity_open.map((s) => ({ ...s, name: String(s.severity) }))

  return (
    <div className="mx-auto max-w-7xl space-y-10 px-4 py-8 sm:px-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-3xl font-semibold">{t('insights.title')}</h1>
          <p className="mt-1 text-sm text-ink-soft">{t('insights.lead')}</p>
        </div>
        <Segmented label={t('insights.period')} value={days} onChange={setDays} options={[7, 30, 90].map((d) => ({ value: d, label: t('insights.days', { n: d }) }))} />
      </div>
      {a.demo_records > 0 && <Banner tone="warn">{t('insights.demo', { n: a.demo_records })}</Banner>}

      <dl className="flex flex-wrap gap-x-8 gap-y-4">
        <Figure label={t('insights.open')} value={a.totals.open} tone="var(--enamel)" />
        <Figure label={t('insights.critical')} value={a.critical_open} tone="var(--danger)" />
        <Figure label={t('insights.unassigned')} value={a.totals.unassigned_open} />
        <Figure label={t('insights.overdue')} value={a.sla.breached_open} tone="var(--sev-3)" />
        <Figure label={t('insights.resolved_period')} value={a.totals.resolved_in_period} tone="var(--ok)" />
        <Figure label={t('insights.avg_res')} value={a.sla.avg_resolution_hours != null ? t('time.hours', { n: Math.round(a.sla.avg_resolution_hours) }) : null} />
        <Figure label={t('insights.sla_met')} value={a.sla.met_pct != null ? `${a.sla.met_pct}%` : null} />
      </dl>

      <section aria-labelledby="trend-h">
        <h2 id="trend-h" className="mb-3 text-xl font-semibold">{t('insights.trend')}</h2>
        <div className="h-64 rounded border border-line bg-surface p-3" role="img" aria-label={t('insights.trend')}>
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={trend} margin={{ top: 8, right: 8, left: -18, bottom: 0 }}>
              <CartesianGrid stroke="var(--line)" strokeDasharray="3 3" vertical={false} />
              <XAxis dataKey="label" {...axis} interval={Math.ceil(trend.length / 8)} />
              <YAxis allowDecimals={false} {...axis} />
              <Tooltip {...tip} />
              <Legend wrapperStyle={{ fontSize: 12 }} />
              <Area type="monotone" dataKey="created" name={t('insights.created')} stroke="var(--enamel)" fill="var(--enamel)" fillOpacity={0.18} strokeWidth={2} />
              <Area type="monotone" dataKey="resolved" name={t('insights.resolved')} stroke="var(--ok)" fill="var(--ok)" fillOpacity={0.18} strokeWidth={2} />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      </section>

      <div className="grid gap-6 lg:grid-cols-[3fr_2fr]">
        <section aria-labelledby="cat-h">
          <h2 id="cat-h" className="mb-3 text-xl font-semibold">{t('insights.by_category')}</h2>
          <div className="rounded border border-line bg-surface p-3" style={{ height: Math.max(180, cats.length * 38 + 40) }}>
            {cats.length === 0 ? <p className="p-4 text-sm text-ink-soft">{t('insights.none')}</p> : (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={cats} layout="vertical" margin={{ top: 0, right: 16, left: 0, bottom: 0 }}>
                  <CartesianGrid stroke="var(--line)" strokeDasharray="3 3" horizontal={false} />
                  <XAxis type="number" allowDecimals={false} {...axis} />
                  <YAxis type="category" dataKey="name" width={150} {...axis} />
                  <Tooltip {...tip} cursor={{ fill: 'var(--surface-2)' }} />
                  <Bar dataKey="count" name={t('insights.reports')} fill="var(--enamel)" radius={[0, 3, 3, 0]} />
                </BarChart>
              </ResponsiveContainer>
            )}
          </div>
        </section>
        <section aria-labelledby="sev-h">
          <h2 id="sev-h" className="mb-3 text-xl font-semibold">{t('insights.by_severity')}</h2>
          <div className="h-60 rounded border border-line bg-surface p-3">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={sev} margin={{ top: 8, right: 8, left: -18, bottom: 0 }}>
                <CartesianGrid stroke="var(--line)" strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="name" {...axis} /><YAxis allowDecimals={false} {...axis} />
                <Tooltip {...tip} cursor={{ fill: 'var(--surface-2)' }} />
                <Bar dataKey="count" name={t('insights.open')} radius={[3, 3, 0, 0]}>{sev.map((s) => <Cell key={s.severity} fill={SEVERITY_HEX[s.severity]} />)}</Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </section>
      </div>

      <section aria-labelledby="hot-h">
        <h2 id="hot-h" className="text-xl font-semibold">{t('insights.hotspots')}</h2>
        <p className="mb-3 mt-1 text-sm text-ink-soft">{t('insights.hotspots.lead')}</p>
        {a.hotspots.length === 0 ? <Empty title={t('insights.hotspots.none')} /> : (
          <div className="grid gap-4 lg:grid-cols-[3fr_2fr]">
            <div className="overflow-hidden rounded border border-line"><HotspotMap hotspots={a.hotspots} selectedId={spot} onSelect={setSpot} /></div>
            <ol className="space-y-2">
              {a.hotspots.map((h, i) => (
                <li key={h.id}>
                  <button type="button" onClick={() => setSpot(h.id)} className={`w-full rounded border p-3 text-left ${spot === h.id ? 'border-enamel bg-enamel-soft' : 'border-line bg-surface'}`}>
                    <span className="flex items-baseline justify-between gap-2"><span className="font-semibold">{i + 1}. {h.label}</span><span className="text-sm text-ink-soft">{t('insights.hotspot.count', { n: h.count })}</span></span>
                    <span className="mt-1 flex flex-wrap items-center gap-x-3 text-xs text-ink-soft"><CategoryLabel category={h.dominant_category} /><span>{t('insights.hotspot.avg', { n: h.avg_priority })}</span><span>{t('insights.hotspot.max', { n: h.max_severity })}</span></span>
                  </button>
                  {spot === h.id && <p className="mt-1 text-xs"><Link className="font-semibold text-enamel underline" to={`/officer?q=${encodeURIComponent(h.label)}`}>{t('insights.hotspot.queue')}</Link></p>}
                </li>
              ))}
            </ol>
          </div>
        )}
      </section>

      <section aria-labelledby="brief-h" className="overflow-hidden rounded border border-ai/40 bg-surface">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-ai/30 bg-ai-soft px-4 py-3">
          <h2 id="brief-h" className="flex items-center gap-2 text-xl font-semibold text-ai"><Sparkles className="size-5" aria-hidden />{t('brief.title')}</h2>
          {brief && <ProvenanceBadge provenance={brief.provenance} model={brief.model_name} />}
        </div>
        <div className="grid gap-6 p-4 lg:grid-cols-[3fr_2fr]">
          <div className="space-y-4">
            <p className="text-sm text-ink-soft">{t('brief.lead')}</p>
            <div className="flex flex-wrap items-end gap-3">
              <label className="text-sm font-semibold">{t('brief.language')}
                <select className={`${inputCls} mt-1 w-auto`} value={briefLang} onChange={(e) => setBriefLang(e.target.value)}>{LANGS.map((l) => <option key={l.code} value={l.code}>{l.label}</option>)}</select>
              </label>
              <Button onClick={makeBrief} loading={briefBusy} icon={Sparkles}>{brief ? t('brief.regenerate') : t('brief.generate')}</Button>
            </div>
            {briefError && <Banner tone="error">{briefError.message}</Banner>}
            {brief && (
              <article className="rounded border border-line bg-paper p-4">
                <BriefText content={brief.content} />
                <p className="mt-3 border-t border-line pt-2 text-xs text-ink-soft">{t('brief.generated', { d: formatDateTime(brief.created_at, locale), n: brief.period_days })}</p>
              </article>
            )}
          </div>
          {brief && (
            <aside aria-label={t('brief.source')}>
              <h3 className="text-sm font-bold">{t('brief.source')}</h3>
              <p className="mb-2 text-xs text-ink-soft">{t('brief.source.hint')}</p>
              <dl className="space-y-1 rounded bg-surface-2 p-3 text-xs">
                {[['insights.open', brief.stats.totals.open], ['insights.resolved_total', brief.stats.totals.resolved], ['insights.critical', brief.stats.critical_open], ['insights.overdue', brief.stats.sla.breached_open]].map(([k, v]) => (
                  <div key={k} className="flex justify-between"><dt>{t(k)}</dt><dd className="font-semibold">{v}</dd></div>
                ))}
                {brief.stats.hotspots.map((h) => <div key={h.label} className="flex justify-between gap-3"><dt className="truncate">{h.label}</dt><dd className="font-semibold">{h.count}</dd></div>)}
              </dl>
            </aside>
          )}
        </div>
      </section>
    </div>
  )
}
