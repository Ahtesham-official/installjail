import ReportState from '../components/results/ReportState.jsx'
import AppLink from '../components/AppLink.jsx'
import SeverityDistribution from '../components/results/SeverityDistribution.jsx'
import PrintableSecurityReport from '../components/results/PrintableSecurityReport.jsx'
import Icon from '../components/Icon.jsx'
import PageHeading from '../components/PageHeading.jsx'
import Panel from '../components/Panel.jsx'

function RiskScore({ score, level, label }) {
  if (score === null) return <div className="text-[#F8F6F1]"><p className="text-xs">Static risk score</p><p className="text-xl font-bold">Unavailable</p></div>
  const radius = 48
  const circumference = 2 * Math.PI * radius
  const progress = Math.max(0, Math.min(100, Number(score) || 0))
  const tone = level === 'critical' ? '#E8B5A6' : level === 'high' ? '#EBC6A8' : level === 'moderate' || level === 'medium' ? '#D9CDE8' : '#B9CCB1'
  return (
    <div className="flex items-center gap-5 sm:gap-7">
      <div className="relative h-[126px] w-[126px] shrink-0 sm:h-[142px] sm:w-[142px]">
        <svg viewBox="0 0 112 112" className="h-full w-full -rotate-90" role="img" aria-label={`Static risk score ${progress} out of 100`}>
          <circle cx="56" cy="56" r={radius} fill="none" stroke="#536957" strokeWidth="8" />
          <circle data-gsap-risk-ring cx="56" cy="56" r={radius} fill="none" stroke={tone} strokeWidth="8" strokeLinecap="round" strokeDasharray={`${(progress / 100) * circumference} ${circumference}`} />
        </svg>
        <div className="absolute inset-0 flex flex-col items-center justify-center"><span className="text-[38px] font-semibold leading-none tabular-nums tracking-tight text-[#F8F6F1]">{progress}</span><span className="mt-1 text-[9px] font-bold uppercase tracking-[0.17em] text-[#C2CDC1]">of 100</span></div>
      </div>
      <div><p className="text-[9px] font-bold uppercase tracking-[0.18em] text-[#C2CDC1]">Static risk classification</p><p className="mt-2 text-[27px] font-semibold leading-tight tracking-tight text-[#F8F6F1]">{label}</p></div>
    </div>
  )
}

function Stat({ label, value, detail, tone = 'text-[#343A38]', inverse = false }) {
  const valueTone = tone === 'text-[#343A38]' && inverse ? 'text-[#F8F6F1]' : tone
  return <div className="metric-card rounded-md border border-[#e6e5dd] bg-[#f8f7f2] p-3"><p className="metric-label text-[9px] font-bold uppercase tracking-[0.12em] text-[#68746a]">{label}</p><p className={`metric-value mt-1 text-[22px] font-semibold leading-none tabular-nums ${valueTone}`}>{value}</p>{detail && <p className="metric-detail mt-1.5 text-[9px] leading-4 text-[#68746a]">{detail}</p>}</div>
}

function StaticChecks({ risk }) {
  const checks = risk.evidence?.analysis?.checks
  if (risk.integration_mode !== 'real' || !checks) return null
  const scan = checks.vulnerability_scan
  return <Panel className="mt-4">
    <h2 className="font-bold">Analysis completeness</h2>
    <dl className="mt-3 grid gap-3 sm:grid-cols-3">
      {[['Manifest', checks.manifest], ['Install scripts', checks.scripts], ['Vulnerability scan', scan]].map(([label, check]) =>
        <div className="rounded-md bg-[#f8f7f2] p-3 text-xs" key={label}>
          <dt>{label}</dt>
          <dd className="mt-1 font-bold">{check?.status || 'Unavailable'}</dd>
        </div>)}
    </dl>
    {Number.isFinite(scan?.dependencies_checked) && <p className="mt-3 text-xs">
      Dependencies checked {scan.dependencies_checked}
      {scan.status === 'ok' && Number.isFinite(scan.vulnerability_count) && <> ? Vulnerabilities reported {scan.vulnerability_count}</>}
    </p>}
  </Panel>
}

export default function OverviewPage({ onNavigate }) {
  return <>
    <PageHeading eyebrow="Analysis results" title="Security overview" description="Risk, findings and coverage for the selected job." action={<PrintableSecurityReport />} />
    <ReportState>{(report, summary) => <>
      <div className="grid gap-4 xl:grid-cols-[minmax(0,1.08fr)_minmax(0,0.92fr)]">
        <Panel data-gsap-reveal className="risk-summary-panel !p-5 sm:!p-7">
          <div className="flex flex-wrap items-center justify-between gap-5">
            <RiskScore score={summary.score} level={summary.classification?.toLowerCase()} label={summary.classification || 'Unclassified'} />
            <div className="analysis-status-panel rounded-md bg-white/5 p-3 text-sm font-bold text-[#F8F6F1]">{report.analysis_status}</div>
          </div>
          <div className="mt-6 grid grid-cols-3 gap-2 border-t border-white/15 pt-4">
            <Stat inverse label="Findings" value={summary.findings.length} />
            <Stat inverse label="Critical" value={summary.counts.CRITICAL || 0} tone="text-[#F0C5B8]" />
            <Stat inverse label="High" value={summary.counts.HIGH || 0} tone="text-[#F1D0B4]" />
          </div>
        </Panel>
        <Panel data-gsap-reveal>
          <p className="text-[9px] font-bold uppercase tracking-[0.17em] text-[#71866D]">Severity profile</p>
          <SeverityDistribution counts={summary.counts} />
        </Panel>
      </div>
      <div className="mt-4 grid gap-4 lg:grid-cols-2">
        <Panel>
          <h2 className="font-bold">Package information</h2>
          <p className="mt-3 break-all text-xs leading-5">{summary.name} ? {report.package_metadata.package_type}</p>
          <p className="mt-2 break-all text-xs">SHA-256 {report.sha256}</p>
          <p className="mt-2 text-xs">Analysis duration {report.analysis_duration} s</p>
        </Panel>
        <Panel>
          <h2 className="font-bold">Recommended next steps</h2>
          {summary.recommendations.map((text, i) => <p key={i} className="mt-3 text-xs leading-5">{text}</p>)}
          {!summary.recommendations.length && <p className="mt-3 text-xs">No recommendations returned.</p>}
        </Panel>
      </div>
      <StaticChecks risk={summary.risk} />
      <div className="mt-5 flex flex-wrap justify-between gap-3">
        <AppLink to="/history" onNavigate={onNavigate} className="p-3 text-xs font-bold underline">View history</AppLink>
        <AppLink to="/findings" onNavigate={onNavigate} className="primary-action inline-flex h-11 items-center gap-2 rounded-md px-4 text-xs font-bold">View detailed findings <Icon name="arrow" className="h-4 w-4" /></AppLink>
      </div>
    </>}</ReportState>
  </>
}
