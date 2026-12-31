import { useState } from 'react'
import PageHeading from '../components/PageHeading.jsx'
import Panel from '../components/Panel.jsx'
import ReportState from '../components/results/ReportState.jsx'
import { findingTitle } from '../utils/report.js'

function Evidence({ label, data }) {
  return <details className="mt-3 rounded-md border border-[#e5e4dc] bg-[#fffdf9] p-3 text-xs">
    <summary className="cursor-pointer break-words font-bold text-[#354B3D]">{label}</summary>
    <pre className="mt-3 max-h-96 overflow-auto whitespace-pre-wrap break-all">{JSON.stringify(data, null, 2)}</pre>
  </details>
}

export default function FindingsPage() {
  const [query, setQuery] = useState('')
  return <>
    <PageHeading eyebrow="Analysis results" title="Detailed findings" description="Inspect static and runtime evidence from the selected job." />
    <ReportState>{(_, { findings, risk, sandbox, runtime, recommendations }) => {
      const matches = findings.filter(item => JSON.stringify(item).toLowerCase().includes(query.toLowerCase()))
      return <div className="space-y-4">
        <Panel>
          <h2 className="font-bold">Findings ({findings.length})</h2>
          <input type="search" aria-label="Search findings" placeholder="Filter by severity, script or event" value={query} onChange={event => setQuery(event.target.value)} className="mt-3 w-full rounded-md border border-[#d6dbd2] p-3 text-sm" />
          {matches.map((item, i) => <Evidence key={i} label={String(item.severity || 'unknown') + ' · ' + findingTitle(item)} data={item} />)}
          {!matches.length && <p className="mt-3 text-xs">{findings.length ? 'No matches.' : 'No findings reported. This does not establish package safety.'}</p>}
        </Panel>
        <Panel>
          <h2 className="font-bold">Analysis evidence</h2>
          {risk.integration_mode === 'real' && <Evidence label="Risk engine evidence" data={risk.evidence} />}
          {runtime && ['file_activity', 'process_activity', 'network_activity'].map(key =>
            <Evidence key={key} label={key.replace('_', ' ') + ' (' + sandbox[key].length + ')'} data={sandbox[key]} />)}
          {!runtime && <p className="mt-3 text-xs">No runtime evidence available.</p>}
        </Panel>
        <Panel><h2 className="font-bold">Security recommendations</h2>
          {recommendations.map((item, i) => <p className="mt-3 text-sm" key={i}>{item}</p>)}
          {!recommendations.length && <p className="mt-3 text-xs">No recommendations returned.</p>}
        </Panel>
      </div>
    }}</ReportState>
  </>
}
