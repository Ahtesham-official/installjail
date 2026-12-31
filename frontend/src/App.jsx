import { useEffect, useState } from 'react'
import AppShell from './components/AppShell.jsx'
import AppLink from './components/AppLink.jsx'
import WelcomePage from './pages/WelcomePage.jsx'
import NewAnalysisPage from './pages/NewAnalysisPage.jsx'
import OverviewPage from './pages/OverviewPage.jsx'
import FindingsPage from './pages/FindingsPage.jsx'
import ReportPage from './pages/ReportPage.jsx'
import HistoryPage from './pages/HistoryPage.jsx'
import ComparePage from './pages/ComparePage.jsx'
import { DemoReportProvider } from './context/DemoReportContext.jsx'

function normalizePath(pathname) {
  if (!pathname || pathname === '/') return '/'
  return pathname.replace(/\/+$/, '') || '/'
}

function NotFoundPage({ onNavigate }) {
  return (
    <div className="rounded-xl border border-[#e8e5de] bg-white p-6 sm:p-8">
      <p className="text-xs font-semibold uppercase tracking-[0.16em] text-[#929791]">Page not found</p>
      <h1 className="mt-2 text-2xl font-semibold text-[#343A38]">This page is not part of the workspace.</h1>
      <AppLink to="/" onNavigate={onNavigate} className="mt-5 inline-flex rounded-lg bg-[#E9EDE5] px-4 py-2.5 text-sm font-semibold text-[#52614f]">Return home</AppLink>
    </div>
  )
}

function App() {
  const [path, setPath] = useState(() => normalizePath(window.location.pathname))

  useEffect(() => {
    function handlePopState() {
      setPath(normalizePath(window.location.pathname))
    }
    window.addEventListener('popstate', handlePopState)
    return () => window.removeEventListener('popstate', handlePopState)
  }, [])

  useEffect(() => {
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }, [path])

  function navigate(to) {
    const nextPath = normalizePath(to)
    if (nextPath === path) return
    window.history.pushState({ installJailNavigation: true }, '', nextPath)
    setPath(nextPath)
  }

  function goBack() {
    if (window.history.state?.installJailNavigation) {
      window.history.back()
    } else {
      navigate('/')
    }
  }

  let page
  switch (path) {
    case '/':
      page = <WelcomePage onNavigate={navigate} />
      break
    case '/analyze':
      page = <NewAnalysisPage onNavigate={navigate} />
      break
    case '/overview':
      page = <OverviewPage onNavigate={navigate} />
      break
    case '/findings':
      page = <FindingsPage />
      break
    case '/report':
      page = <ReportPage onNavigate={navigate} />
      break
    case '/history':
      page = <HistoryPage onNavigate={navigate} />
      break
    case '/compare':
      page = <ComparePage />
      break
    default:
      page = <NotFoundPage onNavigate={navigate} />
  }

  return (
    <DemoReportProvider>
      <AppShell currentPath={path} onNavigate={navigate} onBack={goBack}>{page}</AppShell>
    </DemoReportProvider>
  )
}

export default App
