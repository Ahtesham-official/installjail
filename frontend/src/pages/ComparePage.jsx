import { useState } from 'react'
import PageHeading from '../components/PageHeading.jsx'
import Panel from '../components/Panel.jsx'
import SeverityDistribution from '../components/results/SeverityDistribution.jsx'
import useReportHistory from '../hooks/useReportHistory.js'
import { summarize } from '../utils/report.js'

function Comparison({ report }) {
  const summary = summarize(report)
  return <Panel className="space-y-4 text-sm">
    <h2 className="break-all font-bold">{summary.name}</h2>
    <p>{report.analysis_status} · {report.overall_assessment}</p>
    <p>Static score {summary.score ?? 'unavailable'} {summary.classification}</p>
    <p>Risk engine {summary.risk.integration_mode} · Sandbox {summary.sandbox.integration_mode}</p>
    {summary.mock && <p className="font-bold text-[#85483D]">Mock checks excluded</p>}
    <SeverityDistribution counts={summary.counts} />
    {report.warnings.map((text, i) => <p key={i} className="text-xs">{text}</p>)}
    {summary.recommendations.map((text, i) => <p key={i} className="text-xs font-semibold">{text}</p>)}
  </Panel>
}

export default function ComparePage() {
  const { api, reports, error, loading, refresh } = useReportHistory()
  const [ids, setIds] = useState(['', ''])
  const selected = ids.map(id => reports.find(item => item.report_id === id))
  return <>
    <PageHeading eyebrow="Side-by-side report review" title="Compare analyses" description="Choose two recent backend reports. Check coverage before comparing scores."
      action={api && <button className="primary-action rounded-md px-4 py-2 text-sm" onClick={refresh}>Refresh</button>} />
    {error && <p role="alert">{error}</p>}
    {loading && <p role="status">Loading reports...</p>}
    {api && !loading && !error && (reports.length < 2 ? <Panel>Two reports are required for comparison.</Panel> : <>
      <Panel className="compare-select-panel grid gap-4 md:grid-cols-2">
        {['Report A','Report B'].map((label, index) => <label className="min-w-0 text-xs font-bold" key={label}>{label}
          <select className="mt-2 block w-full rounded-md border border-[#d6dbd2] p-3" value={ids[index]}
            onChange={event => setIds(ids.map((value, i) => index === i ? event.target.value : value))}>
            <option value="">Choose report</option>
            {reports.map(item => <option key={item.report_id} disabled={ids[1-index] === item.report_id} value={item.report_id}>
              {item.package_metadata.original_filename} · {new Date(item.created_at).toLocaleString()}
            </option>)}
          </select>
        </label>)}
      </Panel>
      {selected.every(Boolean) && <div className="mt-4 grid gap-4 md:grid-cols-2">
        {selected.map(item => <Comparison key={item.report_id} report={item} />)}
      </div>}
    </>)}
  </>
}
