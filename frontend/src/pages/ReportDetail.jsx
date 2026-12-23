import { useEffect, useState } from 'react'
import { Link, useLocation, useParams } from 'react-router-dom'
import { ArrowLeft, MapPin, Users } from 'lucide-react'
import { api, fetchImageBlobUrl } from '../lib/api.js'
import { useI18n } from '../i18n/index.jsx'
import { useAuth } from '../lib/auth.jsx'
import { ReportMap } from '../components/Map.jsx'
import { AssessmentPanel, ComplaintLetter, PriorityPanel, StatusTracker, Timeline } from '../components/Panels.jsx'
import { CategoryLabel, DemoTag, Plate, PriorityTag, SeverityMark } from '../components/Badges.jsx'
import { Banner, Button, ErrorState, Spinner } from '../components/ui.jsx'
import { formatDate } from '../lib/format.js'
import OfficerActions from './officer/OfficerActions.jsx'

function Photo({ report }) {
  const { t } = useI18n()
  const [src, setSrc] = useState(null)
  useEffect(() => {
    let url
    if (!report.has_image) return undefined
    fetchImageBlobUrl(report.public_id).then((u) => { url = u; setSrc(u) }).catch(() => setSrc(null))
    return () => url && URL.revokeObjectURL(url)
  }, [report.public_id, report.has_image])
  if (src) return <img src={src} alt={t('report.photo.alt')} className="max-h-96 w-full rounded border border-line object-cover" />
  return (
    <div className="flex h-40 items-center justify-center rounded border border-dashed border-line bg-surface-2 text-center text-sm text-ink-soft">
      {report.is_demo ? t('detail.demo_noimage') : t('detail.noimage')}
    </div>
  )
}

export default function ReportDetail() {
  const { id } = useParams()
  const { t, locale } = useI18n()
  const { user, isOfficer, isCitizen } = useAuth()
  const just = useLocation().state?.just
  const [report, setReport] = useState(null)
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)
  const [actionError, setActionError] = useState(null)

  const load = () => api.report(id).then((r) => { setReport(r); setError(null) }).catch(setError)
  useEffect(() => { setReport(null); load() }, [id, user?.id]) // eslint-disable-line

  const toggleSupport = async () => {
    setBusy(true); setActionError(null)
    try { setReport(await (report.my_role === 'supporter' ? api.unsupport(id) : api.support(id))) } catch (e) { setActionError(e) } finally { setBusy(false) }
  }

  if (error) return <div className="mx-auto max-w-3xl px-4 py-12"><ErrorState error={error} t={t} onRetry={load} /><Link to="/map" className="mt-4 inline-block font-semibold text-enamel underline">{t('detail.back')}</Link></div>
  if (!report) return <Spinner label={t('common.loading')} />

  const supportable = isCitizen && (report.can_support || report.my_role === 'supporter')
  return (
    <div className="mx-auto max-w-6xl space-y-6 px-4 py-8 sm:px-6">
      <Link to={isOfficer ? '/officer' : '/map'} className="inline-flex items-center gap-1.5 text-sm font-semibold text-ink-soft hover:text-ink"><ArrowLeft className="size-4" aria-hidden />{t('detail.back')}</Link>
      {just === 'created' && <Banner tone="info" title={t('detail.just_created')}>{t('detail.just_created.body')}</Banner>}
      {just === 'supported' && <Banner tone="info" title={t('detail.just_supported')}>{t('detail.just_supported.body')}</Banner>}

      <header className="space-y-3">
        <div className="flex flex-wrap items-center gap-2"><Plate id={report.public_id} />{report.is_demo && <DemoTag />}{report.my_role === 'reporter' && <span className="rounded-full border border-line px-2 py-0.5 text-xs font-semibold">{t('detail.yours')}</span>}</div>
        <h1 className="text-3xl font-semibold sm:text-4xl"><CategoryLabel category={report.category} /></h1>
        <p className="max-w-3xl text-lg text-ink-soft">{report.summary}</p>
        <div className="flex flex-wrap items-center gap-x-5 gap-y-2 text-sm text-ink-soft">
          <SeverityMark severity={report.severity} />
          <PriorityTag level={report.priority_level} />
          <span className="inline-flex items-center gap-1.5"><Users className="size-4" aria-hidden />{t('detail.supporters', { n: report.supporters })}</span>
          <span>{t('detail.filed', { d: formatDate(report.created_at, locale) })}</span>
          {report.address_text && <span className="inline-flex items-center gap-1.5"><MapPin className="size-4" aria-hidden />{report.address_text}</span>}
          {report.department && <span>{t('detail.dept', { d: t(`dept.${report.department}`) })}</span>}
          {isOfficer && report.assigned_to && <span>{t('detail.assigned_to', { n: report.assigned_to.name })}</span>}
          {isOfficer && report.reporter_name && <span>{t('detail.reporter', { n: report.reporter_name })}</span>}
        </div>
        <StatusTracker status={report.status} />
        {supportable && (
          <div className="flex flex-wrap items-center gap-3 pt-1">
            <Button variant={report.my_role === 'supporter' ? 'secondary' : 'primary'} onClick={toggleSupport} loading={busy}>{report.my_role === 'supporter' ? t('detail.unsupport') : t('detail.support')}</Button>
            <span className="text-xs text-ink-soft">{t('detail.support.hint')}</span>
          </div>
        )}
        {actionError && <Banner tone="error">{actionError.message}</Banner>}
      </header>

      <div className="grid gap-6 lg:grid-cols-[minmax(0,1.25fr)_minmax(0,1fr)]">
        <div className="space-y-6">
          <Photo report={report} />
          {(report.note_original) && (
            <section className="rounded border border-line bg-surface p-4 text-sm">
              <h2 className="text-lg font-semibold">{t('detail.note')}</h2>
              <p className="mt-1 whitespace-pre-line text-ink-soft">{report.note_original}</p>
            </section>
          )}
          <ComplaintLetter letter={report.complaint_letter} />
          <section aria-labelledby="tl-h">
            <h2 id="tl-h" className="mb-3 text-xl font-semibold">{t('detail.timeline')}</h2>
            <Timeline events={report.timeline} />
          </section>
          <div className="h-56 overflow-hidden rounded border border-line"><ReportMap reports={[report]} selectedId={report.public_id} interactive={false} /></div>
        </div>
        <div className="space-y-6">
          <AssessmentPanel analysis={report.analysis} report={report} />
          <PriorityPanel priority={report.priority} report={report} />
          {isOfficer && <OfficerActions report={report} onUpdated={setReport} />}
        </div>
      </div>
    </div>
  )
}
