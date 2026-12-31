import { createPortal } from 'react-dom'
import { useAnalysis } from '../../context/AnalysisContext.jsx'
import { findingTitle, summarize } from '../../utils/report.js'
import BrandMark from '../BrandMark.jsx'
import Icon from '../Icon.jsx'

export default function PrintableSecurityReport() {
  const { job } = useAnalysis()
  const report = job?.report
  if (!report) return null
  const { name, score, classification, mock, risk, sandbox, findings, recommendations } = summarize(report)
  return <>
    <button type="button" onClick={() => window.print()} className="inline-flex h-10 items-center gap-2 rounded-lg border border-[#dce3d7] bg-[#E9EDE5] px-4 text-sm font-semibold text-[#52614f]">
      <Icon name="file" className="h-4 w-4" /> Print / Save PDF
    </button>
    {createPortal(<article className="pdf-print-root" aria-hidden="true">
      <BrandMark className="pdf-brand-logo" />
      <h1>Package Security Report</h1>
      <p className="break-all">{name} · {new Date(report.created_at).toLocaleString()}</p>
      <p>{report.analysis_status} · {report.overall_assessment}</p>
      <p>Risk engine {risk.integration_mode} ({risk.status}) · Sandbox {sandbox.integration_mode} ({sandbox.status})</p>
      {mock && <p className="pdf-alert">Mock checks did not run. Their scores and findings are excluded.</p>}
      <p className="pdf-risk-row">Static score {score ?? 'unavailable'} {classification}</p>
      <p className="break-all">SHA-256 {report.sha256}</p>
      <p>Job {report.analysis_id}</p>
      <h2 className="pdf-section-title">Warnings and limitations</h2>
      <p>{job.error}</p>
      {report.warnings.map((text, i) => <p key={i}>{text}</p>)}
      <h2 className="pdf-section-title">Findings</h2>
      {findings.map((item, i) => <div className="pdf-finding-card" key={i}>
        <strong>{findingTitle(item)} · {String(item.severity || 'unknown')}</strong>
        <pre className="whitespace-pre-wrap break-all">{JSON.stringify(item, null, 2)}</pre>
      </div>)}
      {!findings.length && <p>No findings reported. This does not establish safety.</p>}
      <h2 className="pdf-section-title">Recommendations</h2>
      {recommendations.map((text, i) => <p key={i}>{text}</p>)}
    </article>, document.body)}
  </>
}
