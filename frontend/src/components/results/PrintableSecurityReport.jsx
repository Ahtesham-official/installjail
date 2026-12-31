import { useDemoReport } from '../../context/DemoReportContext.jsx'
import { createSecuritySummary } from '../../data/securitySummary.js'
import BrandMark from '../BrandMark.jsx'
import Icon from '../Icon.jsx'
import { buildRecommendations } from './RecommendationsList.jsx'

const severityOrder = ['CRITICAL', 'HIGH', 'MODERATE', 'LOW', 'UNKNOWN']
const display = (value, fallback = 'Not provided') => value === null || value === undefined || value === '' ? fallback : value

function analysisFailed(report) {
  const status = String(report?.analysis?.status || '').toLowerCase()
  const failedCheck = Object.values(report?.analysis?.checks || {}).some((check) => ['failed', 'error'].includes(String(check?.status || '').toLowerCase()))
  return ['failed', 'error'].includes(status) || failedCheck
}

function ReportSection({ title, children, className = '' }) {
  return <section className={`pdf-section ${className}`}><h2 className="pdf-section-title">{title}</h2>{children}</section>
}

function PrintableReport({ report }) {
  const summary = createSecuritySummary(report)
  const vulnerabilities = report.vulnerabilities?.vulnerabilities || []
  const scripts = report.suspicious_scripts?.findings || []
  const dependencies = report.dependencies?.all || []
  const counts = report.vulnerabilities?.counts_by_severity || {}
  const recommendations = buildRecommendations(report)
  const generatedAt = new Intl.DateTimeFormat(undefined, { dateStyle: 'long', timeStyle: 'short' }).format(new Date())
  const completeness = report.data_completeness || {}
  const missingData = completeness.missing_data || []
  const limitations = [...(report.analysis?.limitations || []), ...(report.analysis?.warnings || []), ...(report.analysis?.errors || [])]

  return (
    <article className="pdf-print-root" aria-hidden="true">
      <header className="pdf-cover-header">
        <BrandMark className="pdf-brand-logo" />
        <div className="pdf-demo-banner">DEMONSTRATION DATA · NOT A REAL SECURITY SCAN</div>
        <h1>Package Security Report</h1>
        <p className="pdf-subtitle">InstallJail security analysis summary</p>
        <div className="pdf-meta-grid">
          <div><span>Package</span><strong>{display(report.package?.name)}</strong></div>
          <div><span>Version</span><strong>{display(report.package?.version)}</strong></div>
          <div><span>Report generated</span><strong>{generatedAt}</strong></div>
          <div><span>Analysis status</span><strong>{display(report.analysis?.status, 'Unknown')}</strong></div>
        </div>
      </header>

      {report.analysis?.status === 'partial' && <aside className="pdf-alert"><strong>INCOMPLETE DEMONSTRATION ANALYSIS</strong><p>Some checks or package details are missing. Findings may be incomplete; no finding must not be interpreted as proof of safety.</p></aside>}

      <ReportSection title="Risk overview">
        <div className="pdf-risk-row"><div className="pdf-score"><strong>{display(report.risk?.score, '—')}</strong><span>out of 100</span></div><div><span className="pdf-label">Risk classification</span><strong className="pdf-risk-level">{display(report.risk?.level_label, 'Unavailable')}</strong><p className="pdf-muted">{display(report.risk?.recommendation)}</p></div></div>
      </ReportSection>

      <ReportSection title="Vulnerability summary">
        <p className="pdf-intro">{vulnerabilities.length} vulnerability finding{vulnerabilities.length === 1 ? '' : 's'} listed in this demonstration report.</p>
        <table className="pdf-table pdf-severity-table"><thead><tr><th>Severity</th><th>Count</th></tr></thead><tbody>{severityOrder.map((severity) => <tr key={severity}><td>{severity === 'UNKNOWN' ? 'Unknown severity' : severity[0] + severity.slice(1).toLowerCase()}</td><td>{counts[severity] || 0}</td></tr>)}</tbody></table>
      </ReportSection>

      <ReportSection title="Detailed vulnerability findings">
        {vulnerabilities.length ? vulnerabilities.map((finding, index) => <article className="pdf-finding-card" key={`${finding.id}-${index}`}><div className="pdf-finding-heading"><div><strong>{display(finding.summary || finding.id, 'Vulnerability finding')}</strong><span>{display(finding.id)}</span></div><b>{display(finding.severity, 'UNKNOWN')}</b></div><p>{display(finding.details, 'No description was provided.')}</p><p><strong>Affected:</strong> {(finding.affected_packages || []).map((item) => `${item.name}${item.version ? ` ${item.version}` : ''}`).join(', ') || 'Not provided'}</p><p><strong>Suggested fix:</strong> {finding.fixed_versions?.length ? `Upgrade to ${finding.fixed_versions.join(', ')}.` : 'Review the advisory and confirm a supported remediation path.'}</p></article>) : <p className="pdf-muted">No vulnerability findings are listed. This does not establish that a package is safe.</p>}
      </ReportSection>

      <ReportSection title="Suspicious scripts">
        {scripts.length ? scripts.map((finding, index) => <article className="pdf-finding-card" key={`${finding.rule_id}-${index}`}><div className="pdf-finding-heading"><div><strong>{display(finding.script)} · {display(finding.rule_name || finding.rule_id, 'Script signal')}</strong><span>{display(finding.category)}</span></div><b>{display(finding.severity, 'UNKNOWN')}</b></div><p>{display(finding.description, 'No explanation was provided.')}</p><p><strong>Recommended action:</strong> {display(finding.remediation, 'Review this script behavior and package source.')}</p></article>) : <p className="pdf-muted">No suspicious-script findings are listed. Static results do not prove safety.</p>}
      </ReportSection>

      <ReportSection title="Dependency overview">
        <p className="pdf-intro">{report.dependencies?.counts?.total ?? dependencies.length} total dependencies · {report.dependencies?.counts?.direct ?? 0} direct · {report.dependencies?.counts?.transitive ?? 0} transitive · {(report.dependencies?.unresolved || []).length} unresolved.</p>
        {dependencies.length ? <table className="pdf-table"><thead><tr><th>Dependency</th><th>Version</th><th>Type</th><th>Finding status</th></tr></thead><tbody>{dependencies.map((dependency, index) => { const affected = vulnerabilities.some((finding) => (finding.affected_packages || []).some((item) => item.name === dependency.name)); return <tr key={`${dependency.name}-${index}`}><td>{dependency.name}{dependency.dev ? ' (dev)' : ''}</td><td>{dependency.resolved_version || 'Unresolved'}</td><td>{dependency.dependency_kind || 'Unknown'}</td><td>{!dependency.resolved_version ? 'Needs version review' : affected ? 'Finding linked' : 'No finding linked in sample'}</td></tr> })}</tbody></table> : <p className="pdf-muted">No dependencies are listed in this report.</p>}
        <p className="pdf-muted pdf-footnote">A dependency without a listed finding is not marked safe.</p>
      </ReportSection>

      <ReportSection title="Prioritized security recommendations">
        {recommendations.length ? <ol className="pdf-recommendations">{recommendations.map((item, index) => <li key={`${item.title}-${index}`}><span>{index + 1}</span><div><strong>{item.title}</strong><em>{item.severity}</em><p>{item.detail}</p></div></li>)}</ol> : <p className="pdf-muted">No finding-specific recommendations are listed. Continue normal package verification.</p>}
      </ReportSection>

      <ReportSection title="Smart security summary">
        <div className="pdf-summary-block"><strong>Technical summary</strong><p>{summary.technical}</p></div>
        <div className="pdf-summary-block"><strong>Simple summary</strong><p>{summary.simple}</p></div>
      </ReportSection>

      <ReportSection title="Analysis completeness and limitations">
        <table className="pdf-table"><thead><tr><th>Check</th><th>Status</th></tr></thead><tbody>{[['Manifest', completeness.manifest], ['Lockfile', completeness.lockfile], ['Dependency versions', completeness.dependencies_resolved], ['Vulnerability scan', completeness.vulnerability_scan], ['Script analysis', completeness.script_analysis], ['Risk score', completeness.score_available]].map(([label, available]) => <tr key={label}><td>{label}</td><td>{available === true ? 'Available' : available === false ? 'Incomplete' : 'Not reported'}</td></tr>)}</tbody></table>
        <p className="pdf-intro">Data confidence: {display(completeness.confidence, 'Not reported')}</p>
        {missingData.length > 0 && <><h3 className="pdf-subheading">Missing or incomplete data</h3><ul className="pdf-list">{missingData.map((item, index) => <li key={`${item}-${index}`}>{item}</li>)}</ul></>}
        {limitations.length > 0 && <><h3 className="pdf-subheading">Limitations and messages</h3><ul className="pdf-list">{limitations.map((item, index) => <li key={`${item}-${index}`}>{item}</li>)}</ul></>}
        <p className="pdf-disclaimer">This document contains demonstration data generated for the InstallJail frontend preview. It is not a scan of the named package and must not be used as a real security assessment.</p>
      </ReportSection>
    </article>
  )
}

export default function PrintableSecurityReport() {
  const { report, isLoadingPreview, isEmptyPreview, isFailedPreview } = useDemoReport()
  const canPrint = Boolean(report) && !analysisFailed(report)
  const disabled = !canPrint || isLoadingPreview || isEmptyPreview || isFailedPreview

  function printReport() {
    if (!canPrint || disabled) return
    const originalTitle = document.title
    document.title = `${report.package?.name || 'InstallJail'}-security-report`
    window.print()
    document.title = originalTitle
  }

  const helpText = isLoadingPreview ? 'A report is not ready yet.' : isFailedPreview || (report && analysisFailed(report)) ? 'A failed analysis cannot be exported as a security report.' : isEmptyPreview || !report ? 'Select a demonstration report to enable PDF output.' : report.analysis?.status === 'partial' ? 'Incomplete demonstration data will be clearly marked in the report.' : 'Opens the browser print dialog. Choose Save as PDF.'

  return <><button type="button" disabled={disabled} onClick={printReport} title={helpText} className="inline-flex h-10 items-center justify-center gap-2 rounded-lg border border-[#dce3d7] bg-[#E9EDE5] px-3.5 text-xs font-semibold text-[#52614f] transition hover:bg-[#e1e8dc] disabled:cursor-not-allowed disabled:opacity-50 sm:px-4"><Icon name="file" className="h-4 w-4" /><span>{report?.analysis?.status === 'partial' ? 'Download PDF · incomplete' : 'Download PDF Report'}</span></button>{canPrint && <PrintableReport report={report} />}</>
}
