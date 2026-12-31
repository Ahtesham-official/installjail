import { createSecuritySummary } from '../../data/securitySummary.js'
import { useDemoReport } from '../../context/DemoReportContext.jsx'
import Panel from '../Panel.jsx'

function PreviewState({ title, children }) {
  return (
    <Panel data-gsap-reveal className="smart-summary-panel mt-5 !p-4 sm:!p-6" aria-live="polite">
      <div className="flex items-center justify-between gap-3">
        <div><p className="text-[10px] font-semibold uppercase tracking-[0.16em] text-[#929791]">Smart security summary</p><h2 className="mt-1 text-sm font-semibold text-[#343A38]">{title}</h2></div>
        <span className="rounded-full border border-[#e5dfcf] bg-[#f7f4eb] px-2.5 py-1 text-[10px] font-semibold uppercase tracking-wide text-[#77705e]">UI preview</span>
      </div>
      <p className="mt-3 text-sm leading-6 text-[#747b76]">{children}</p>
    </Panel>
  )
}

export default function SmartSecuritySummary() {
  const { report, isLoadingPreview, isEmptyPreview, isFailedPreview } = useDemoReport()
  if (isLoadingPreview) return <PreviewState title="Summary loading">The report summary will appear when report data is available. This is a static preview; no request is running.</PreviewState>
  if (isFailedPreview) return <PreviewState title="Analysis failed">The report could not be produced in this failed-state preview. No score or findings are available, and this state says nothing about package safety.</PreviewState>
  if (isEmptyPreview || !report) return <PreviewState title="No report selected">Select a demonstration report to see its technical and beginner-friendly summaries. No real package has been analyzed.</PreviewState>

  const summary = createSecuritySummary(report)
  const toneClasses = summary.tone === 'caution'
    ? 'border-[#e8dfc9] bg-[#fbf8f0] text-[#766b50]'
    : summary.tone === 'findings'
      ? 'border-[#eadfd9] bg-[#fbf7f4] text-[#7c6155]'
      : 'border-[#dfe6da] bg-[#f6f8f3] text-[#5d7058]'

  return (
    <Panel data-gsap-reveal className="mt-5" aria-live="polite">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div><p className="text-[9px] font-bold uppercase tracking-[0.17em] text-[#71866D]">Smart security summary · demonstration data</p><h2 className="mt-1 text-lg font-bold tracking-tight text-[#26382E]">What this report says</h2></div>
        <span className={`rounded-full border px-2.5 py-1 text-[10px] font-semibold uppercase tracking-wide ${toneClasses}`}>{summary.statusLabel}</span>
      </div>
      <div className="mt-4 grid gap-3 lg:grid-cols-2">
        <section className="rounded-md border border-[#e5e4dc] bg-[#f8f7f2] p-4">
          <h3 className="text-[11px] font-bold uppercase tracking-[0.1em] text-[#354B3D]">Technical summary</h3>
          <p className="mt-2 text-[13px] leading-6 text-[#56645A]">{summary.technical}</p>
        </section>
        <section className="rounded-md border border-[#e5e4dc] bg-[#f8f7f2] p-4">
          <h3 className="text-[11px] font-bold uppercase tracking-[0.1em] text-[#354B3D]">Simple summary</h3>
          <p className="mt-2 text-[13px] leading-6 text-[#56645A]">{summary.simple}</p>
        </section>
      </div>
    </Panel>
  )
}
