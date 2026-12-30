import { useMemo, useState } from 'react'
import AppLink from '../components/AppLink.jsx'
import Icon from '../components/Icon.jsx'
import PageHeading from '../components/PageHeading.jsx'
import Panel from '../components/Panel.jsx'
import { useDemoReport } from '../context/DemoReportContext.jsx'

function formatDate(value) {
  if (!value) return null
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? null : new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short' }).format(date)
}

export default function HistoryPage({ onNavigate }) {
  const { historyEntries, removeHistoryEntry, setSelectedId } = useDemoReport()
  const [query, setQuery] = useState('')
  const [riskFilter, setRiskFilter] = useState('all')
  const filtered = useMemo(() => historyEntries.filter((entry) => {
    const report = entry.report
    const searchText = `${report.package?.name || ''} ${report.package?.version || ''} ${report.risk?.level_label || ''}`.toLowerCase()
    return searchText.includes(query.trim().toLowerCase()) && (riskFilter === 'all' || report.risk?.level === riskFilter)
  }), [historyEntries, query, riskFilter])

  function openReport(entry) {
    setSelectedId(entry.id)
    onNavigate('/overview')
  }

  function confirmRemove(entry) {
    const name = entry.report.package?.name || 'this entry'
    if (window.confirm(`Remove the locally saved prototype entry for ${name}?`)) removeHistoryEntry(entry.id)
  }

  return <>
    <PageHeading eyebrow="Browser-local prototype" title="Analysis history" description="Review report snapshots you explicitly saved in this browser." />
    <div className="flex items-start gap-3 rounded-lg border border-[#dfe6da] bg-[#f6f8f3] p-3.5 text-xs leading-5 text-[#5d7058]" role="note"><Icon name="alert" className="mt-0.5 h-4 w-4 shrink-0" /><p>History is stored locally in this browser only. It is not synced across devices or users. Built-in demonstration reports are not added automatically; saved entries below are user-created prototype snapshots based on demonstration data, not real completed scans.</p></div>

    <div className="mt-5 grid gap-3 rounded-md border border-[#e1e3da] bg-[#f1eee6] p-3 sm:grid-cols-[minmax(0,1fr)_190px]">
      <label className="sr-only" htmlFor="history-search">Search saved history</label>
      <input id="history-search" type="search" value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search package, version or risk" className="h-10 rounded-lg border border-[#e4e2dc] bg-white px-3 text-sm text-[#343A38] outline-none placeholder:text-[#a2a6a1] focus:border-[#aab6a4] focus:ring-2 focus:ring-[#E9EDE5]" />
      <label className="sr-only" htmlFor="history-risk-filter">Filter history by risk classification</label>
      <select id="history-risk-filter" value={riskFilter} onChange={(event) => setRiskFilter(event.target.value)} className="h-10 rounded-lg border border-[#e4e2dc] bg-white px-3 text-xs text-[#59615b] outline-none focus:border-[#aab6a4] focus:ring-2 focus:ring-[#E9EDE5]"><option value="all">All classifications</option><option value="critical">Critical</option><option value="high">High</option><option value="moderate">Moderate</option><option value="medium">Medium</option><option value="low">Low</option></select>
    </div>

    {historyEntries.length === 0 ? <Panel className="mt-4 text-center"><span className="mx-auto grid h-10 w-10 place-items-center rounded-full bg-[#EAE5F0] text-[#655873]"><Icon name="clock" className="h-5 w-5" /></span><h2 className="mt-3 text-sm font-semibold text-[#343A38]">No locally saved reports yet</h2><p className="mx-auto mt-1.5 max-w-lg text-sm leading-6 text-[#747b76]">Choose a built-in demonstration report on the Overview page and explicitly save a prototype snapshot to see it here. No real package analysis is currently available.</p><AppLink to="/overview" onNavigate={onNavigate} className="mt-4 inline-flex h-10 items-center justify-center rounded-lg bg-[#E9EDE5] px-4 text-sm font-semibold text-[#52614f] ring-1 ring-inset ring-[#dce3d7]">Open Overview</AppLink></Panel> : filtered.length === 0 ? <Panel className="mt-4 text-center"><p className="text-sm font-medium text-[#59615b]">No saved entries match those filters.</p><button type="button" onClick={() => { setQuery(''); setRiskFilter('all') }} className="mt-3 text-xs font-semibold text-[#65765f] underline underline-offset-2">Clear filters</button></Panel> : <div className="mt-4 space-y-3">{filtered.map((entry) => {
      const report = entry.report
      const scanDate = formatDate(report.generated_at)
      const savedDate = formatDate(entry.savedAt)
      return <Panel key={entry.id} className="history-entry !p-4 sm:!p-5"><div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between"><div className="min-w-0"><div className="flex flex-wrap items-center gap-2"><h2 className="break-all text-sm font-bold text-[#26382E]">{report.package?.name || 'Unknown package'}</h2><span className="rounded-sm border border-[#d7caa7] bg-[#f7f3e8] px-2 py-1 text-[9px] font-bold uppercase tracking-wider text-[#695d3f]">Saved demo prototype</span></div><p className="mt-1 text-[11px] text-[#626d64]">Version {report.package?.version || 'not provided'} · {scanDate ? `Analysis date ${scanDate}` : `Saved locally ${savedDate || 'date unavailable'} · no scan date supplied`}</p></div><div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:min-w-[390px]"><div><p className="text-[9px] font-bold uppercase tracking-wider text-[#71866D]">Risk score</p><p className="mt-1 text-lg font-bold tabular-nums text-[#26382E]">{Number.isFinite(Number(report.risk?.score)) ? `${report.risk.score}/100` : 'Unavailable'}</p></div><div><p className="text-[9px] font-bold uppercase tracking-wider text-[#71866D]">Classification</p><p className="mt-1 text-sm font-bold text-[#354B3D]">{report.risk?.level_label || 'Unavailable'}</p></div><div><p className="text-[9px] font-bold uppercase tracking-wider text-[#71866D]">Analysis state</p><p className="mt-1 text-sm font-semibold capitalize text-[#52614f]">{report.analysis?.status || 'unknown'}</p></div></div><div className="flex shrink-0 gap-2"><button type="button" onClick={() => openReport(entry)} className="primary-action inline-flex h-9 items-center gap-2 rounded-md px-3 text-xs font-bold"><Icon name="arrow" className="h-3.5 w-3.5" /> Open report</button><button type="button" onClick={() => confirmRemove(entry)} aria-label={`Remove saved entry for ${report.package?.name || 'package'}`} className="inline-flex h-9 items-center gap-2 rounded-md border border-[#dfd4cf] bg-white px-3 text-xs font-semibold text-[#805e53] hover:bg-[#fbf7f4]">Remove</button></div></div></Panel>
    })}</div>}
  </>
}
