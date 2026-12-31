import { useState } from 'react'
import PageHeading from '../components/PageHeading.jsx'
import Panel from '../components/Panel.jsx'
import { useAnalysis } from '../context/AnalysisContext.jsx'
import useReportHistory from '../hooks/useReportHistory.js'
import { summarize } from '../utils/report.js'

export default function HistoryPage({ onNavigate }) {
  const { api, pending, openJob } = useAnalysis()
  const { jobs, reports, loading, error, refresh } = useReportHistory(true)
  const [query, setQuery] = useState('')
  const [status, setStatus] = useState('')
  const byId = new Map(reports.map(report => [report.analysis_id, summarize(report)]))
  const filtered = jobs.filter(job => {
    const summary = byId.get(job.analysis_id)
    const text = [job.analysis_id, summary?.name, summary?.classification].join(' ').toLowerCase()
    return (!status || job.status === status) && text.includes(query.trim().toLowerCase())
  })

  return <>
    <PageHeading eyebrow="Server history" title="Analysis history" description="Open one of the latest 50 jobs to see its current status or report."
      action={api && <button className="primary-action rounded-md px-4 py-2 text-sm" onClick={refresh}>Refresh</button>} />
    {api && <>
      <div className="grid gap-3 rounded-md bg-[#f1eee6] p-3 sm:grid-cols-[1fr_190px]">
        <input type="search" aria-label="Search jobs" value={query} onChange={event => setQuery(event.target.value)} placeholder="Search package, risk or job ID" className="rounded-md bg-white p-3 text-sm" />
        <select value={status} onChange={event => setStatus(event.target.value)} aria-label="Job status" className="rounded-md bg-white p-3 text-sm">
          <option value="">All statuses</option>
          {['QUEUED','RUNNING','COMPLETED','PARTIAL','FAILED','CANCELLED'].map(value => <option key={value}>{value}</option>)}
        </select>
      </div>
      {error && <p role="alert">{error}</p>}
      {loading && <p role="status">Loading history...</p>}
      {!loading && !error && !filtered.length && <Panel className="mt-4">No matching jobs.</Panel>}
      {filtered.map(job => {
        const id = job.analysis_id
        const summary = byId.get(id)
        return <Panel key={id} className="history-entry mt-4 flex flex-wrap items-center justify-between gap-3 !p-4">
          <div className="min-w-0 break-all text-xs">
            <h2 className="text-sm font-bold">{summary?.name || id}</h2>
            <p className="mt-1">{new Date(job.created_at).toLocaleString()} · {job.status} · {job.progress}% {summary?.mock && '· Includes mock checks'}</p>
            {job.error && <p>{job.error}</p>}
          </div>
          <button disabled={!!pending} className="primary-action rounded-md px-4 py-2 text-xs font-bold" onClick={() => {
            openJob(id)
            onNavigate('/overview')
          }}>Open job</button>
        </Panel>
      })}
    </>}
  </>
}
