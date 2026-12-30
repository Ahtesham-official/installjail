import DemoReportSelector from '../components/results/DemoReportSelector.jsx'
import DependencyTable from '../components/results/DependencyTable.jsx'
import RecommendationsList from '../components/results/RecommendationsList.jsx'
import { EmptyReportState, IncompleteReportNotice, LoadingReportState, SampleDataNote } from '../components/results/ReportState.jsx'
import ScriptFindings from '../components/results/ScriptFindings.jsx'
import VulnerabilityFindings from '../components/results/VulnerabilityFindings.jsx'
import PageHeading from '../components/PageHeading.jsx'
import { useDemoReport } from '../context/DemoReportContext.jsx'

export default function FindingsPage() {
  const { report, isLoadingPreview, isEmptyPreview } = useDemoReport()

  return (
    <>
      <PageHeading eyebrow="Analysis results" title="Detailed findings" description="Explore vulnerabilities, script signals, dependencies and recommendations from the selected fictional report." action={<DemoReportSelector />} />
      {!report && (isLoadingPreview ? <LoadingReportState /> : isEmptyPreview ? <EmptyReportState title="No demonstration report selected">Choose a report above to preview detailed findings. No real analysis has been run.</EmptyReportState> : null)}
      {report && <>
        <div className="flex flex-wrap items-center justify-between gap-3"><SampleDataNote /><span className="text-[11px] font-semibold text-[#46594A]">{report.package.name} · v{report.package.version} · {report.analysis.status} sample</span></div>
        <IncompleteReportNotice report={report} />
        <section data-gsap-reveal className="result-masthead mt-4 grid gap-4 rounded-md px-4 py-4 sm:grid-cols-[minmax(0,1fr)_repeat(3,minmax(90px,auto))] sm:items-center sm:px-5">
          <div><p className="text-[9px] font-bold uppercase tracking-[0.17em] text-[#71866D]">Selected report · demonstration data</p><h2 className="mt-1 break-all text-lg font-bold tracking-tight text-[#26382E]">{report.package.name}</h2><p className="mt-1 text-[11px] capitalize text-[#626d64]">{report.analysis.status} analysis · {report.risk.level_label} classification</p></div>
          <div><p className="text-[9px] font-bold uppercase tracking-wider text-[#68746a]">Vulnerabilities</p><p className="mt-1 text-xl font-semibold tabular-nums text-[#26382E]">{report.vulnerabilities.count}</p></div>
          <div><p className="text-[9px] font-bold uppercase tracking-wider text-[#68746a]">Script signals</p><p className="mt-1 text-xl font-semibold tabular-nums text-[#26382E]">{report.suspicious_scripts.count}</p></div>
          <div><p className="text-[9px] font-bold uppercase tracking-wider text-[#68746a]">Dependencies</p><p className="mt-1 text-xl font-semibold tabular-nums text-[#26382E]">{report.dependencies.counts.total}</p></div>
        </section>
        <div className="mt-5 space-y-4">
          <VulnerabilityFindings vulnerabilities={report.vulnerabilities.vulnerabilities} />
          <ScriptFindings findings={report.suspicious_scripts.findings} />
          <DependencyTable report={report} />
          <RecommendationsList report={report} />
        </div>
        <p className="mt-4 text-[11px] leading-5 text-[#929791]">Every item on this page is demonstration data, not a scan result for a real npm package.</p>
      </>}
    </>
  )
}
