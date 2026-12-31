import AppLink from '../components/AppLink.jsx'
import DemoReportSelector from '../components/results/DemoReportSelector.jsx'
import { EmptyReportState, IncompleteReportNotice, LoadingReportState, SampleDataNote } from '../components/results/ReportState.jsx'
import SeverityDistribution from '../components/results/SeverityDistribution.jsx'
import SmartSecuritySummary from '../components/results/SmartSecuritySummary.jsx'
import PrintableSecurityReport from '../components/results/PrintableSecurityReport.jsx'
import Icon from '../components/Icon.jsx'
import PageHeading from '../components/PageHeading.jsx'
import Panel from '../components/Panel.jsx'
import { useState } from 'react'
import { useDemoReport } from '../context/DemoReportContext.jsx'

function RiskScore({ score, level, label }) {
  const radius = 48
  const circumference = 2 * Math.PI * radius
  const progress = Math.max(0, Math.min(100, Number(score) || 0))
  const tone = level === 'critical' ? '#E8B5A6' : level === 'high' ? '#EBC6A8' : level === 'moderate' || level === 'medium' ? '#D9CDE8' : '#B9CCB1'
  return (
    <div className="flex items-center gap-5 sm:gap-7">
      <div className="relative h-[126px] w-[126px] shrink-0 sm:h-[142px] sm:w-[142px]">
        <svg viewBox="0 0 112 112" className="h-full w-full -rotate-90" role="img" aria-label={`Demonstration risk score ${progress} out of 100`}>
          <circle cx="56" cy="56" r={radius} fill="none" stroke="#536957" strokeWidth="8" />
          <circle data-gsap-risk-ring cx="56" cy="56" r={radius} fill="none" stroke={tone} strokeWidth="8" strokeLinecap="round" strokeDasharray={`${(progress / 100) * circumference} ${circumference}`} />
        </svg>
        <div className="absolute inset-0 flex flex-col items-center justify-center"><span data-gsap-counter className="text-[38px] font-semibold leading-none tabular-nums tracking-tight text-[#F8F6F1]">{progress}</span><span className="mt-1 text-[9px] font-bold uppercase tracking-[0.17em] text-[#C2CDC1]">of 100</span></div>
      </div>
      <div><p className="text-[9px] font-bold uppercase tracking-[0.18em] text-[#C2CDC1]">Overall risk classification</p><p className="mt-2 text-[27px] font-semibold leading-tight tracking-tight text-[#F8F6F1]">{label}</p><p className="mt-2 text-[11px] text-[#C2CDC1]">{level === 'medium' ? 'Moderate' : label} · selected sample</p></div>
    </div>
  )
}

function Stat({ label, value, detail, tone = 'text-[#343A38]', inverse = false }) {
  const valueTone = tone === 'text-[#343A38]' && inverse ? 'text-[#F8F6F1]' : tone
  return <div className="metric-card rounded-md border border-[#e6e5dd] bg-[#f8f7f2] p-3"><p className="metric-label text-[9px] font-bold uppercase tracking-[0.12em] text-[#68746a]">{label}</p><p data-gsap-counter className={`metric-value mt-1 text-[22px] font-semibold leading-none tabular-nums ${valueTone}`}>{value}</p>{detail && <p className="metric-detail mt-1.5 text-[9px] leading-4 text-[#68746a]">{detail}</p>}</div>
}

export default function OverviewPage({ onNavigate }) {
  const { report, isLoadingPreview, isEmptyPreview, isFailedPreview, saveCurrentReport, currentReportIsSaved, selectedId } = useDemoReport()
  const [savedSelectionId, setSavedSelectionId] = useState('')
  const savedForSelection = savedSelectionId === selectedId

  function saveToHistory() {
    const entry = saveCurrentReport()
    if (entry) setSavedSelectionId(selectedId)
  }

  return (
    <>
      <PageHeading eyebrow="Analysis results" title="Security overview" description="A concise view of risk, findings and analysis completeness from the selected demonstration report." action={<div className="flex flex-col gap-2 sm:flex-row sm:items-end"><DemoReportSelector /><PrintableSecurityReport /></div>} />
      <SmartSecuritySummary />
      {report && <div className="mt-3 flex flex-col gap-2 rounded-md border border-[#dfe2d8] bg-[#f1eee6] p-3 sm:flex-row sm:items-center sm:justify-between"><p className="text-[11px] leading-5 text-[#56645A]">Save an explicit browser-local prototype snapshot of this selected demonstration report. It will be labeled as sample data in History.</p><div className="flex shrink-0 gap-2"><button type="button" disabled={currentReportIsSaved || savedForSelection} onClick={saveToHistory} className="primary-action inline-flex h-9 items-center justify-center rounded-md px-3 text-[11px] font-bold disabled:cursor-default disabled:opacity-70">{currentReportIsSaved || savedForSelection ? 'Saved locally' : 'Save to local history'}</button><AppLink to="/history" onNavigate={onNavigate} className="inline-flex h-9 items-center justify-center rounded-md border border-[#d6dbd2] bg-[#fffdf9] px-3 text-[11px] font-bold text-[#354B3D] hover:bg-white">View history</AppLink></div></div>}
      {!report && isFailedPreview && <p className="mt-3 rounded-lg border border-[#eadbd3] bg-[#F2E5DF]/60 px-3 py-2.5 text-xs text-[#765344]" role="status">Failed-state preview: no report can be saved.</p>}
      {!report && (isLoadingPreview ? <LoadingReportState /> : isEmptyPreview ? <EmptyReportState title="No report selected">Choose a sample report above to preview the overview. No real analysis has been run.</EmptyReportState> : null)}
      {report && <>
        <div className="flex flex-wrap items-center justify-between gap-3"><SampleDataNote /><span className="break-all text-[11px] font-semibold text-[#46594A]">{report.package.name} · v{report.package.version}</span></div>
        <IncompleteReportNotice report={report} />

        <div className="mt-5 grid gap-4 xl:grid-cols-[minmax(0,1.08fr)_minmax(0,0.92fr)]">
          <Panel data-gsap-reveal className="risk-summary-panel !p-5 sm:!p-7">
            <div className="flex flex-col justify-between gap-5 sm:flex-row sm:items-center"><RiskScore score={report.risk.score} level={report.risk.level} label={report.risk.level_label} /><div className="analysis-status-panel min-w-[145px] rounded-r-md border-y border-r border-white/10 bg-white/5 px-3.5 py-3"><p className="text-[9px] font-bold uppercase tracking-[0.14em] text-[#C2CDC1]">Analysis status</p><p className="mt-1.5 text-sm font-bold capitalize text-[#F8F6F1]">{report.analysis.status}</p><p className="mt-1 text-[10px] text-[#C2CDC1]">Result: {report.analysis.result_kind}</p></div></div>
            <div className="mt-6 grid grid-cols-2 gap-2 border-t border-white/15 pt-4 sm:grid-cols-4">
              <Stat inverse label="Vulnerabilities" value={report.vulnerabilities.count} detail="All severities" />
              <Stat inverse label="Critical" value={report.vulnerabilities.counts_by_severity.CRITICAL || 0} tone="text-[#F0C5B8]" />
              <Stat inverse label="High" value={report.vulnerabilities.counts_by_severity.HIGH || 0} tone="text-[#F1D0B4]" />
              <Stat inverse label="Suspicious scripts" value={report.suspicious_scripts.count} detail="Script findings" />
            </div>
          </Panel>

          <Panel data-gsap-reveal className="!p-5 sm:!p-7">
            <div className="mb-4"><p className="text-[9px] font-bold uppercase tracking-[0.17em] text-[#71866D]">Severity profile</p><h2 className="mt-1 text-base font-bold tracking-tight text-[#26382E]">Findings by severity</h2></div>
            <SeverityDistribution counts={report.vulnerabilities.counts_by_severity} />
          </Panel>
        </div>

        <div className="mt-4 grid gap-4 lg:grid-cols-2">
          <Panel data-gsap-reveal className="!p-5 sm:!p-6">
            <div className="flex items-end justify-between gap-3"><div><p className="text-[9px] font-bold uppercase tracking-[0.17em] text-[#71866D]">Package composition</p><h2 className="mt-1 text-base font-bold text-[#26382E]">Dependency security</h2></div><span className="rounded-md bg-[#E4EBF1] px-2 py-1 text-[10px] font-bold text-[#465b68]">{report.dependencies.counts.total || 0} total</span></div>
            <div className="mt-4 grid grid-cols-3 gap-2"><Stat label="Direct" value={report.dependencies.counts.direct || 0} /><Stat label="Transitive" value={report.dependencies.counts.transitive || 0} /><Stat label="Unresolved" value={report.dependencies.unresolved.length} tone={report.dependencies.unresolved.length ? 'text-[#8a7350]' : 'text-[#53664f]'} /></div>
            <p className="mt-3 text-xs leading-5 text-[#747b76]">{report.demo_affected_dependencies.length} dependency name(s) link to a listed vulnerability in this sample. Dependencies without a linked finding are not marked safe.</p>
          </Panel>
          <Panel data-gsap-reveal className="!p-5 sm:!p-6">
            <div className="flex items-end justify-between gap-3"><div><p className="text-[9px] font-bold uppercase tracking-[0.17em] text-[#71866D]">Data quality</p><h2 className="mt-1 text-base font-bold text-[#26382E]">Analysis completeness</h2></div><span className="rounded-md bg-[#EAE5F0] px-2 py-1 text-[9px] font-bold uppercase tracking-wide text-[#5d536e]">{report.data_completeness.confidence} confidence</span></div>
            <div className="mt-4 space-y-2.5 text-xs">
              {[['Manifest', report.data_completeness.manifest], ['Lockfile', report.data_completeness.lockfile], ['Versions resolved', report.data_completeness.dependencies_resolved], ['Vulnerability scan', report.data_completeness.vulnerability_scan], ['Script analysis', report.data_completeness.script_analysis]].map(([label, ready]) => <div key={label} className="flex items-center justify-between border-b border-[#f0eee8] pb-2 last:border-0"><span className="text-[#747b76]">{label}</span><span className={`font-medium ${ready ? 'text-[#60745b]' : 'text-[#8a7350]'}`}>{ready ? 'Available' : 'Incomplete'}</span></div>)}
            </div>
          </Panel>
        </div>

        <div className="mt-5 flex flex-col gap-3 border-t border-[#e3e2d9] pt-4 sm:flex-row sm:items-center sm:justify-between"><p className="max-w-2xl text-[11px] leading-5 text-[#626d64]">All displayed values belong to the selected fictional demonstration report. The frontend is not connected to the MVP server or sandbox.</p><AppLink to="/findings" onNavigate={onNavigate} className="primary-action inline-flex h-11 items-center justify-center gap-2 rounded-md px-4 text-xs font-bold">View detailed findings <Icon name="arrow" className="h-4 w-4" /></AppLink></div>
      </>}
    </>
  )
}
