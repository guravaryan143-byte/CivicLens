import { lazy, Suspense } from 'react'
import { Link, Route, Routes } from 'react-router-dom'
import Layout from './components/Layout.jsx'
import { RequireRole } from './lib/auth.jsx'
import { useI18n } from './i18n/index.jsx'
import Home from './pages/Home.jsx'
import { Login, Register } from './pages/Auth.jsx'
import ReportPage from './pages/Report.jsx'
import MapPage from './pages/MapPage.jsx'
import ReportDetail from './pages/ReportDetail.jsx'
import MyReports from './pages/MyReports.jsx'
import { Spinner } from './components/ui.jsx'

// Officer pages (and the charting library) are only downloaded by officers.
const Queue = lazy(() => import('./pages/officer/Queue.jsx'))
const Insights = lazy(() => import('./pages/officer/Insights.jsx'))

function NotFound() {
  const { t } = useI18n()
  return (
    <div className="mx-auto max-w-xl px-4 py-24 text-center">
      <p className="plate">404</p>
      <h1 className="mt-4 text-3xl font-semibold">{t('notfound.title')}</h1>
      <p className="mt-2 text-ink-soft">{t('notfound.body')}</p>
      <Link to="/" className="mt-6 inline-block font-semibold text-enamel underline">{t('notfound.home')}</Link>
    </div>
  )
}

function Lazy({ children }) {
  const { t } = useI18n()
  return <Suspense fallback={<Spinner label={t('common.loading')} />}>{children}</Suspense>
}

export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<Home />} />
        <Route path="login" element={<Login />} />
        <Route path="register" element={<Register />} />
        <Route path="map" element={<MapPage />} />
        <Route path="reports/:id" element={<ReportDetail />} />
        <Route path="report" element={<RequireRole role="citizen"><ReportPage /></RequireRole>} />
        <Route path="my" element={<RequireRole role="citizen"><MyReports /></RequireRole>} />
        <Route path="officer" element={<RequireRole role="officer"><Lazy><Queue /></Lazy></RequireRole>} />
        <Route path="officer/insights" element={<RequireRole role="officer"><Lazy><Insights /></Lazy></RequireRole>} />
        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  )
}
