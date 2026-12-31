import { useRef } from 'react'
import { ApiAccess, useAnalysis } from '../context/AnalysisContext.jsx'
import Sidebar from './Sidebar.jsx'
import Icon from './Icon.jsx'
import AppLink from './AppLink.jsx'
import useGsapPageEntrance from '../hooks/useGsapPageEntrance.js'

export default function AppShell({ currentPath, onNavigate, onBack, children }) {
  const { api, job } = useAnalysis()
  const pageContentRef = useRef(null)
  useGsapPageEntrance(pageContentRef, currentPath)

  return (
    <div className="app-frame min-h-screen bg-[var(--ij-ivory)] text-[var(--ij-ink)]">
      <div className="min-h-screen md:block">
        <Sidebar currentPath={currentPath} onNavigate={onNavigate} />
        <main id="main-content" className="min-w-0 md:ml-[252px]">
          <header className="app-topbar sticky top-0 z-20 flex items-center justify-between border-b border-[#dedfd6] bg-[var(--ij-ivory)]/95 px-5 py-3.5 backdrop-blur-md sm:px-8 lg:px-10">
            <div>
              <p className="text-[10px] font-bold uppercase tracking-[0.15em] text-[#526653]">InstallJail <span className="px-1.5 text-[#8e998f]">/</span> {currentPath === '/' ? 'Workspace' : currentPath.slice(1).replace('-', ' ')}</p>
              <p className="mt-1 text-sm font-semibold capitalize tracking-tight text-[#26382E]">{currentPath === '/' ? 'Secure package analysis' : currentPath === '/analyze' ? 'New analysis' : currentPath === '/findings' ? 'Detailed findings' : currentPath === '/history' ? 'Analysis history' : currentPath === '/compare' ? 'Compare analyses' : currentPath === '/report' ? 'Security report' : 'Security overview'}</p>
            </div>
            <div className="flex items-center gap-3">
              {currentPath !== '/' && <button type="button" onClick={onBack} className="inline-flex items-center gap-1.5 rounded-lg border border-[#d8ddd5] bg-[var(--ij-paper)] px-3 py-2 text-xs font-semibold text-[#46594A] hover:bg-[var(--ij-cream)]"><Icon name="back" className="h-4 w-4" /> Back</button>}
              <AppLink to="/analyze" onNavigate={onNavigate} className="primary-action hidden rounded-lg px-3.5 py-2 text-xs font-semibold sm:inline-flex">New analysis</AppLink>
              <span className="hidden rounded-md border border-[#d8ddd5] bg-[#f1eee6] px-2.5 py-1 text-[9px] font-semibold uppercase tracking-[0.14em] text-[#536653] lg:inline-flex">{job?.status || (api ? 'Connected' : 'API access required')}</span>
            </div>
          </header>
          <div ref={pageContentRef} key={currentPath} className="page-enter mx-auto w-full max-w-[1440px] px-5 py-7 sm:px-8 sm:py-9 lg:px-12">
            {currentPath !== '/' && <ApiAccess />}
            {children}
            <footer className="mt-10 flex flex-col gap-1 border-t border-[#e8e5de] py-5 text-[11px] text-[#929791] sm:flex-row sm:items-center sm:justify-between">
              <span className="font-semibold text-[#526653]">InstallJail · npm package security</span>
              <span className="text-[#626d64]">installjail.onrender.com</span>
            </footer>
          </div>
        </main>
      </div>
    </div>
  )
}
