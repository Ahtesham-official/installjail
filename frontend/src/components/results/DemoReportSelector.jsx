import { DEMO_REPORTS } from '../../data/demoReports.js'
import { useDemoReport } from '../../context/DemoReportContext.jsx'

export default function DemoReportSelector() {
  const { selectedId, setSelectedId, historyEntries = [] } = useDemoReport()

  return (
    <label className="block min-w-0 text-[10px] font-bold uppercase tracking-[0.1em] text-[#526653]">
      Available report
      <select value={selectedId} onChange={(event) => setSelectedId(event.target.value)} className="mt-1.5 h-10 w-full min-w-0 rounded-md border border-[#d6dbd2] bg-[#fffdf9] px-3 text-xs font-semibold normal-case tracking-normal text-[#354B3D] outline-none focus:border-[#71866D] focus:ring-2 focus:ring-[#dce6d7] sm:min-w-56">
        <optgroup label="Built-in demonstration data">{DEMO_REPORTS.map((report) => <option key={report.id} value={report.id}>{report.demo_label}</option>)}</optgroup>
        {historyEntries.length > 0 && <optgroup label="Saved local prototype entries">{historyEntries.map((entry) => <option key={entry.id} value={entry.id}>{entry.report.package.name} · {entry.report.package.version} · saved demo</option>)}</optgroup>}
        <option value="loading-preview">Loading state · UI preview</option>
        <option value="empty-preview">No report · empty state</option>
        <option value="failed-preview">Failed state · UI preview</option>
      </select>
    </label>
  )
}
