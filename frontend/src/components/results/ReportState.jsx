import { useAnalysis } from '../../context/AnalysisContext.jsx'
import { summarize } from '../../utils/report.js'
import AnalysisProgress from '../analysis/AnalysisProgress.jsx'
import Panel from '../Panel.jsx'

export default function ReportState({ children }) {
  const { job, pending, error } = useAnalysis()
  if (!job?.report) {
    if (job || pending || error) return <AnalysisProgress />
    return <Panel className="text-sm">Submit a package in New analysis or open a job from Analysis history.</Panel>
  }
  const report = job.report
  const summary = summarize(report)
  return <>
    <section className="mb-4 rounded-lg border border-[#dfe2d8] bg-[#f1eee6] p-4 text-xs leading-5 text-[#354B3D]">
      <h2 className="break-all text-lg font-bold">{summary.name}</h2>
      <p className="mt-2 font-semibold">{job.status} · Overall assessment {report.overall_assessment} · {new Date(report.created_at).toLocaleString()}</p>
      <p>Risk engine {summary.risk.integration_mode} ({summary.risk.status}) · Sandbox {summary.sandbox.integration_mode} ({summary.sandbox.status})</p>
      {summary.mock && <p className="mt-2 font-bold text-[#85483D]">Mock checks did not run. Their scores and findings are excluded.</p>}
      {job.error && <p className="font-bold text-[#85483D]">{job.error}</p>}
      {report.warnings.map((text, i) => <p className="mt-1 break-words" key={i}>{text}</p>)}
    </section>
    {children(report, summary)}
  </>
}
