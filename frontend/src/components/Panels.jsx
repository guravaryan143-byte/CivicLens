import { useState } from 'react'
import { ChevronDown, FileText, Hourglass, ShieldAlert, Sparkles } from 'lucide-react'
import { useI18n } from '../i18n/index.jsx'
import { formatDateTime, formatDuration, slaState } from '../lib/format.js'
import { CategoryLabel, ProvenanceBadge, RuleBadge, SeverityMark, StatusChip } from './Badges.jsx'
import { STATUS_FLOW } from '../lib/constants.js'

/** Reasoning is shown in the reader's language when the AI produced it, otherwise in English. */
const pick = (lang, local, en) => (lang !== 'en' && local ? local : en)

export function AssessmentPanel({ analysis, report, editableCategory }) {
  const { t, lang } = useI18n()
  if (!analysis) {
    return (
      <section aria-labelledby="ai-h" className="rounded border border-line bg-surface p-4">
        <h2 id="ai-h" className="mb-2 flex items-center gap-2 text-lg font-semibold"><Sparkles className="size-4 text-ai" aria-hidden />{t('assess.title')}</h2>
        <ProvenanceBadge provenance="none" />
        <p className="mt-2 text-sm text-ink-soft">{t('assess.none')}</p>
      </section>
    )
  }
  const demo = analysis.provenance === 'demo_seed'
  const confidence = analysis.category_confidence
  return (
    <section aria-labelledby="ai-h" className="overflow-hidden rounded border border-ai/40 bg-surface">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-ai/30 bg-ai-soft px-4 py-3">
        <h2 id="ai-h" className="flex items-center gap-2 text-lg font-semibold text-ai"><Sparkles className="size-4" aria-hidden />{t('assess.title')}</h2>
        <ProvenanceBadge provenance={analysis.provenance} model={analysis.model_name} />
      </div>
      <div className="space-y-4 p-4 text-sm">
        {analysis.provenance === 'mock_ai' && <p className="tape-label rounded px-3 py-2 font-semibold">{t('assess.mock_warning')}</p>}
        {demo && <p className="tape-label rounded px-3 py-2 font-semibold">{t('assess.demo_warning')}</p>}

        <div>
          <p className="text-xs font-bold text-ink-soft">{t('assess.category')}</p>
          <p className="mt-0.5 flex flex-wrap items-center gap-x-3 text-base font-semibold">
            <CategoryLabel category={analysis.ai_category || report?.category} />
            {confidence != null && <span className="text-sm font-normal text-ink-soft">{t('assess.confidence', { n: Math.round(confidence * 100) })}</span>}
          </p>
          {analysis.category_overridden && report && (
            <p className="mt-1 text-xs font-semibold text-danger">{t('assess.overridden', { by: t(`src.${report.category_source}`), to: t(`cat.${report.category}`) })}</p>
          )}
          <p className="mt-1 text-ink-soft"><span className="font-semibold text-ink">{t('assess.why')}</span> {pick(lang, analysis.category_reasoning_local, analysis.category_reasoning_en)}</p>
        </div>

        <div>
          <p className="text-xs font-bold text-ink-soft">{t('assess.severity')}</p>
          <p className="mt-0.5"><SeverityMark severity={analysis.ai_severity ?? report?.severity} /></p>
          {analysis.severity_overridden && report && (
            <p className="mt-1 text-xs font-semibold text-danger">{t('assess.sev_overridden', { n: report.severity })}</p>
          )}
          <p className="mt-1 text-ink-soft"><span className="font-semibold text-ink">{t('assess.why')}</span> {pick(lang, analysis.severity_reasoning_local, analysis.severity_reasoning_en)}</p>
        </div>

        {analysis.hazards?.length > 0 && (
          <div>
            <p className="text-xs font-bold text-ink-soft">{t('assess.hazards')}</p>
            <ul className="mt-1 flex flex-wrap gap-1.5">
              {analysis.hazards.map((h) => <li key={h} className="rounded-full border border-line px-2.5 py-0.5 text-xs font-semibold">{t(`hazard.${h}`)}</li>)}
            </ul>
          </div>
        )}
        {analysis.visual_description_en && (
          <div><p className="text-xs font-bold text-ink-soft">{t('assess.saw')}</p><p className="mt-0.5 text-ink-soft">{analysis.visual_description_en}</p></div>
        )}
        {analysis.note_summary_en && lang !== 'en' || analysis.detected_language && !['en', 'none'].includes(analysis.detected_language) ? (
          analysis.note_summary_en && <div><p className="text-xs font-bold text-ink-soft">{t('assess.note_en')}</p><p className="mt-0.5 text-ink-soft">{analysis.note_summary_en}</p></div>
        ) : null}
        <p className="border-t border-line pt-2 text-xs text-ink-soft">{t('assess.footer')}</p>
      </div>
    </section>
  )
}

export function PriorityPanel({ priority, report }) {
  const { t, locale } = useI18n()
  const sla = report && slaState(report.sla_due_at, report.status)
  return (
    <section aria-labelledby="pr-h" className="overflow-hidden rounded border border-rule/40 bg-surface">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-rule/30 bg-rule-soft px-4 py-3">
        <h2 id="pr-h" className="text-lg font-semibold text-rule">{t('priority.title')}</h2>
        <RuleBadge />
      </div>
      <div className="space-y-3 p-4 text-sm">
        <p className="flex items-baseline gap-2">
          <span className="font-display text-3xl font-semibold">{Math.round(priority.score)}</span><span className="text-ink-soft">/ 100</span>
          <span className="ml-1 rounded border border-rule px-2 py-0.5 text-xs font-bold text-rule">{t(`level.${priority.level}`)}</span>
        </p>
        <ul className="space-y-2.5">
          {priority.components.map((c) => (
            <li key={c.key}>
              <div className="flex justify-between gap-2"><span className="font-semibold">{t(`priority.${c.key}`)}</span><span>{c.points} / {c.max}</span></div>
              <div className="mt-1 h-2 overflow-hidden rounded-full bg-surface-2" role="img" aria-label={`${c.points} / ${c.max}`}>
                <div className="h-full rounded-full bg-rule" style={{ width: `${(c.points / c.max) * 100}%` }} />
              </div>
              <p className="mt-0.5 text-xs text-ink-soft">{c.key === 'location' && c.detail.startsWith('near ') ? t('priority.near', { place: t(`tag.${c.detail.slice(5).replace(' ', '_')}`) }) : c.key === 'location' ? t('priority.no_location') : c.key === 'severity' ? t('priority.sev_detail', { n: report?.severity ?? '' }) : c.key === 'community' ? t('priority.community_detail', { n: report ? report.supporters - 1 : 0 }) : t('priority.age_detail', { n: c.detail.match(/[\d.]+/)?.[0] })}</p>
            </li>
          ))}
        </ul>
        {priority.notes.length > 0 && (
          <ul className="space-y-1 rounded bg-surface-2 p-2.5 text-xs">
            {priority.notes.map((n) => (
              <li key={n} className="flex gap-1.5"><ShieldAlert className="mt-0.5 size-3.5 shrink-0 text-rule" aria-hidden />{n.startsWith('Safety floor') ? t('priority.floor', { n: report?.severity ?? 5 }) : t('priority.override_note', { level: t(`level.${priority.override}`) })}</li>
            ))}
          </ul>
        )}
        {sla && !sla.closed && (
          <p className={`flex items-center gap-1.5 text-xs font-semibold ${sla.breached ? 'text-danger' : 'text-ink-soft'}`}>
            <Hourglass className="size-3.5" aria-hidden />
            {sla.breached ? t('sla.overdue', { d: formatDuration(sla.hours, t) }) : t('sla.due', { d: formatDuration(sla.hours, t) })}
            <span className="font-normal text-ink-soft">· {formatDateTime(report.sla_due_at, locale)}</span>
          </p>
        )}
        <p className="border-t border-line pt-2 text-xs text-ink-soft">{t('priority.footer')}</p>
      </div>
    </section>
  )
}

export function StatusTracker({ status }) {
  const { t } = useI18n()
  const off = ['rejected', 'duplicate'].includes(status)
  const idx = STATUS_FLOW.indexOf(status)
  if (off) return <div className="flex items-center gap-2"><StatusChip status={status} /><span className="text-sm text-ink-soft">{t(`status.${status}.hint`)}</span></div>
  return (
    <ol className="grid grid-cols-5 gap-1" aria-label={t('detail.progress')}>
      {STATUS_FLOW.map((s, i) => {
        const done = i <= idx
        return (
          <li key={s} aria-current={i === idx ? 'step' : undefined} className="min-w-0">
            <div className={`h-1.5 rounded-full ${done ? (s === 'resolved' ? 'bg-ok' : 'bg-enamel') : 'bg-line'}`} />
            <p className={`mt-1.5 truncate text-[0.7rem] leading-tight sm:text-xs ${i === idx ? 'font-bold text-ink' : 'text-ink-soft'}`}>{t(`status.${s}`)}</p>
          </li>
        )
      })}
    </ol>
  )
}

export function Timeline({ events }) {
  const { t, locale } = useI18n()
  if (!events?.length) return null
  const line = (e) => {
    switch (e.type) {
      case 'created': return t('ev.created')
      case 'status_changed': return t('ev.status', { to: t(`status.${e.to_value}`) })
      case 'assigned': return e.to_value ? t('ev.assigned', { to: e.to_value }) : t('ev.unassigned')
      case 'category_changed': return t('ev.category', { to: t(`cat.${e.to_value}`) })
      case 'severity_changed': return t('ev.severity', { to: e.to_value })
      case 'priority_override': return e.to_value ? t('ev.override', { to: t(`level.${e.to_value}`) }) : t('ev.override_cleared')
      case 'supporter_added': return t('ev.supporter_added')
      case 'supporter_removed': return t('ev.supporter_removed')
      case 'merged_duplicate': return t('ev.merged', { to: e.to_value })
      case 'duplicate_merged_in': return t('ev.merged_in', { from: e.from_value })
      default: return t('ev.note')
    }
  }
  return (
    <ol className="space-y-4 border-l-2 border-line pl-4">
      {[...events].reverse().map((e) => (
        <li key={e.id} className="relative">
          <span className="absolute -left-[1.45rem] top-1.5 size-2.5 rounded-full border-2 border-paper bg-enamel" aria-hidden />
          <p className="text-sm font-semibold">{line(e)}{e.visibility === 'internal' && <span className="ml-2 rounded bg-surface-2 px-1.5 py-0.5 text-[0.7rem] font-bold text-ink-soft">{t('ev.internal')}</span>}</p>
          {e.note && <p className="mt-0.5 text-sm text-ink-soft">{e.note}</p>}
          <p className="mt-0.5 text-xs text-ink-soft">{formatDateTime(e.created_at, locale)}{e.actor_name ? ` · ${e.actor_name}` : e.actor_role === 'officer' ? ` · ${t('ev.officer')}` : ''}</p>
        </li>
      ))}
    </ol>
  )
}

export function ComplaintLetter({ letter }) {
  const { t } = useI18n()
  const [open, setOpen] = useState(false)
  if (!letter) return null
  return (
    <section className="rounded border border-line bg-surface">
      <button type="button" onClick={() => setOpen(!open)} aria-expanded={open} className="flex w-full items-center justify-between gap-2 px-4 py-3 text-left font-semibold">
        <span className="flex items-center gap-2"><FileText className="size-4 text-ink-soft" aria-hidden />{t('letter.title')}</span>
        <ChevronDown className={`size-4 transition-transform ${open ? 'rotate-180' : ''}`} aria-hidden />
      </button>
      {open && (
        <div className="space-y-2 border-t border-line px-4 py-3 text-sm">
          <p className="font-semibold">{letter.subject}</p>
          <p className="whitespace-pre-line text-ink-soft">{letter.body}</p>
          <p className="text-xs text-ink-soft">{t('letter.footer')}</p>
        </div>
      )}
    </section>
  )
}
