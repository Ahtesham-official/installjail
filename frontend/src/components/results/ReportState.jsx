import Icon from '../Icon.jsx'
import Panel from '../Panel.jsx'

export function SampleDataNote() {
  return <div className="inline-flex items-center gap-2 rounded-sm border border-[#d7caa7] bg-[#f7f3e8] px-2.5 py-1.5 text-[9px] font-bold uppercase tracking-[0.12em] text-[#695d3f]"><span className="h-1.5 w-1.5 rounded-full bg-[#9c8654]" /> Demonstration data · not a real scan</div>
}

export function EmptyReportState({ title = 'No report selected', children = 'Choose a demonstration report to preview the results interface.' }) {
  return (
    <Panel className="mt-5 text-center">
      <span className="mx-auto grid h-10 w-10 place-items-center rounded-full bg-[#EAE5F0] text-[#655873]"><Icon name="file" className="h-5 w-5" /></span>
      <h2 className="mt-3 text-sm font-semibold text-[#343A38]">{title}</h2>
      <p className="mx-auto mt-1.5 max-w-lg text-sm leading-6 text-[#747b76]">{children}</p>
    </Panel>
  )
}

export function LoadingReportState() {
  return (
    <Panel className="mt-5" role="status" aria-live="polite">
      <div className="flex items-center gap-3"><span className="h-5 w-5 animate-spin rounded-full border-2 border-[#dce3d7] border-t-[#74866e]" /><div><h2 className="text-sm font-semibold text-[#343A38]">Loading-state preview</h2><p className="mt-1 text-xs text-[#747b76]">This is a static UI preview; no report request is running.</p></div></div>
      <div className="mt-5 space-y-3"><div className="h-4 w-2/3 animate-pulse rounded bg-[#f0eee8]" /><div className="h-20 animate-pulse rounded-lg bg-[#f7f6f2]" /><div className="h-12 animate-pulse rounded-lg bg-[#f7f6f2]" /></div>
    </Panel>
  )
}

export function IncompleteReportNotice({ report }) {
  if (report.analysis.status !== 'partial' && report.analysis.result_kind !== 'incomplete') return null
  const missing = report.data_completeness.missing_data || []
  return (
    <div className="mt-4 flex items-start gap-3 rounded-lg border border-[#e8dfc9] bg-[#f7f4eb] p-3.5 text-xs leading-5 text-[#71694f]" role="status">
      <Icon name="alert" className="mt-0.5 h-4 w-4 shrink-0" />
      <div><p className="font-semibold">Incomplete demonstration analysis</p><p className="mt-0.5">Some checks in this sample are incomplete. A missing finding must not be read as proof of safety.</p>
        {missing.length > 0 && <ul className="mt-2 list-inside list-disc">{missing.map((item) => <li key={item}>{item}</li>)}</ul>}
      </div>
    </div>
  )
}
