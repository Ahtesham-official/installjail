import { useMemo, useState } from 'react'
import PageHeading from '../components/PageHeading.jsx'
import Panel from '../components/Panel.jsx'
import { buildRecommendations } from '../components/results/RecommendationsList.jsx'
import { DEMO_REPORTS } from '../data/demoReports.js'
import { useDemoReport } from '../context/DemoReportContext.jsx'

const severityOrder = ['CRITICAL', 'HIGH', 'MODERATE', 'LOW', 'UNKNOWN']

function reportOptions(historyEntries) {
  return [
    ...DEMO_REPORTS.map((report) => ({ id: report.id, report, label: `${report.package.name} · ${report.demo_label}`, source: 'Built-in demonstration data' })),
    ...historyEntries.map((entry) => ({ id: entry.id, report: entry.report, label: `${entry.report.package?.name || 'Unknown package'} · saved local prototype`, source: 'User-saved demonstration snapshot' })),
  ]
}

function severityCounts(report) {
  if (report.vulnerabilities?.counts_by_severity) return report.vulnerabilities.counts_by_severity
  const counts = Object.fromEntries(severityOrder.map((level) => [level, 0]))
  for (const finding of report.vulnerabilities?.vulnerabilities || []) {
    const level = String(finding.severity || 'UNKNOWN').toUpperCase()
    counts[level] = (counts[level] || 0) + 1
  }
  return counts
}

function checkComplete(report, key) {
  const checkStatus = String(report.analysis?.checks?.[key]?.status || '').toLowerCase()
  const analysisStatus = String(report.analysis?.status || '').toLowerCase()
  const resultStatus = key === 'vulnerability_scan'
    ? String(report.vulnerabilities?.scan_status || report.vulnerabilities?.status || '').toLowerCase()
    : String(report.suspicious_scripts?.status || '').toLowerCase()
  return report.data_completeness?.[key] === true && !['partial', 'failed', 'error'].includes(checkStatus) && !['failed', 'error'].includes(analysisStatus) && !['partial', 'failed', 'error'].includes(resultStatus)
}

function scriptKey(finding) {
  return `${finding.rule_id || finding.rule_name || ''}|${finding.script || ''}|${finding.category || ''}`
}

function riskLevel(report) {
  return report.risk?.level_label || report.risk?.level || 'Unavailable'
}

function SummaryMetric({ label, value, detail }) {
  return <div className="rounded-lg border border-[#eeece6] bg-[#fcfbf9] p-3"><p className="text-[10px] uppercase tracking-wider text-[#929791]">{label}</p><p className="mt-1 text-base font-semibold tabular-nums text-[#343A38]">{value}</p>{detail && <p className="mt-1 text-[10px] leading-4 text-[#858a85]">{detail}</p>}</div>
}

function SelectReport({ id, value, onChange, options, title }) {
  return <label className="block text-xs font-medium text-[#59615b]">{title}<select value={value} onChange={(event) => onChange(event.target.value)} className="mt-1.5 h-11 w-full rounded-lg border border-[#e4e2dc] bg-white px-3 text-sm text-[#343A38] outline-none focus:border-[#aab6a4] focus:ring-2 focus:ring-[#E9EDE5]"><option value="">Choose a report</option>{options.map((option) => <option key={`${id}-${option.id}`} value={option.id}>{option.label}</option>)}</select></label>
}

export default function ComparePage() {
  const { historyEntries } = useDemoReport()
  const options = useMemo(() => reportOptions(historyEntries), [historyEntries])
  const [leftId, setLeftId] = useState('')
  const [rightId, setRightId] = useState('')
  const left = options.find((option) => option.id === leftId)
  const right = options.find((option) => option.id === rightId)
  const same = Boolean(leftId && rightId && leftId === rightId)
  const canCompare = Boolean(left && right && !same)
  const leftScore = left && left.report.risk?.available !== false && Number.isFinite(Number(left.report.risk?.score)) ? Number(left.report.risk.score) : null
  const rightScore = right && right.report.risk?.available !== false && Number.isFinite(Number(right.report.risk?.score)) ? Number(right.report.risk.score) : null
  const scoreDelta = leftScore !== null && rightScore !== null ? rightScore - leftScore : null
  const samePackage = Boolean(left && right && left.report.package?.name && left.report.package.name === right.report.package?.name)
  const leftVulnerabilitiesComplete = left && checkComplete(left.report, 'vulnerability_scan')
  const rightVulnerabilitiesComplete = right && checkComplete(right.report, 'vulnerability_scan')
  const leftScriptsComplete = left && checkComplete(left.report, 'script_analysis')
  const rightScriptsComplete = right && checkComplete(right.report, 'script_analysis')
  const leftTimestamp = left ? Date.parse(left.report.generated_at || '') : NaN
  const rightTimestamp = right ? Date.parse(right.report.generated_at || '') : NaN
  const hasChronology = Boolean(samePackage && Number.isFinite(leftTimestamp) && Number.isFinite(rightTimestamp) && leftTimestamp !== rightTimestamp)
  const earlier = hasChronology && leftTimestamp < rightTimestamp ? left : right
  const later = hasChronology && leftTimestamp < rightTimestamp ? right : left
  const earlierScore = hasChronology ? Number(earlier.report.risk?.score) : NaN
  const laterScore = hasChronology ? Number(later.report.risk?.score) : NaN
  const chronologicalFindingsComplete = Boolean(hasChronology && checkComplete(earlier.report, 'vulnerability_scan') && checkComplete(later.report, 'vulnerability_scan') && checkComplete(earlier.report, 'script_analysis') && checkComplete(later.report, 'script_analysis'))

  function findingChanges(beforeItems, afterItems, keyFn) {
    const beforeKeys = new Set(beforeItems.map(keyFn))
    const afterKeys = new Set(afterItems.map(keyFn))
    return {
      newlyListed: afterItems.filter((item) => !beforeKeys.has(keyFn(item))),
      noLongerListed: beforeItems.filter((item) => !afterKeys.has(keyFn(item))),
    }
  }

  let scriptComparison = null
  if (canCompare && leftScriptsComplete && rightScriptsComplete) {
    const leftFindings = left.report.suspicious_scripts?.findings || []
    const rightFindings = right.report.suspicious_scripts?.findings || []
    const leftSet = new Set(leftFindings.map(scriptKey))
    const rightSet = new Set(rightFindings.map(scriptKey))
    scriptComparison = {
      leftOnly: leftFindings.filter((finding) => !rightSet.has(scriptKey(finding))),
      rightOnly: rightFindings.filter((finding) => !leftSet.has(scriptKey(finding))),
      common: leftFindings.filter((finding) => rightSet.has(scriptKey(finding))),
    }
  }

  return <>
    <PageHeading eyebrow="Side-by-side report review" title="Compare analyses" description="Compare available demonstration reports and browser-local prototype snapshots. Every option is labeled by its source." />
    <Panel className="compare-select-panel !p-4 sm:!p-6">
      <div className="grid gap-4 md:grid-cols-2"><SelectReport id="left" title="Report A" value={leftId} onChange={setLeftId} options={options} /><SelectReport id="right" title="Report B" value={rightId} onChange={setRightId} options={options} /></div>
      {same && <p className="mt-3 rounded-lg border border-[#eadbd3] bg-[#F2E5DF]/60 px-3 py-2.5 text-xs text-[#765344]" role="alert">Choose two different report entries. The same report cannot be compared with itself.</p>}
      {!same && (!left || !right) && <p className="mt-3 text-xs leading-5 text-[#858a85]">Choose two different reports to see their scores, findings, dependency data and recommendations. Built-in reports are demonstrations; saved entries are local prototype snapshots.</p>}
      {options.length === 0 && <p className="mt-3 text-xs text-[#858a85]">No reports are available for comparison yet.</p>}
    </Panel>

    {canCompare && <div className="comparison-results mt-4 space-y-4">
      <div className={`break-words rounded-lg border p-3.5 text-sm leading-5 ${scoreDelta === null ? 'border-[#e8dfc9] bg-[#fbf8f0] text-[#766b50]' : scoreDelta > 0 ? 'border-[#eadfd9] bg-[#fbf7f4] text-[#7c6155]' : scoreDelta < 0 ? 'border-[#dfe6da] bg-[#f6f8f3] text-[#5d7058]' : 'border-[#e8e5de] bg-white text-[#69716b]'}`} role="status">{scoreDelta === null ? 'Risk score comparison is unavailable because one or both reports do not provide a usable score.' : scoreDelta > 0 ? `${left.report.package.name} has the higher risk score (${leftScore} vs ${rightScore}). Report B is ${scoreDelta} points higher.` : scoreDelta < 0 ? `${right.report.package.name} has the higher risk score (${rightScore} vs ${leftScore}). Report B is ${Math.abs(scoreDelta)} points lower.` : 'Both reports have the same risk score.'}{samePackage && scoreDelta !== null && scoreDelta !== 0 && <span className="block mt-1 text-xs">These are report values, not proof of a temporal security improvement or regression.</span>}</div>

      <Panel><h2 className="text-sm font-semibold text-[#343A38]">Improvements and newly listed risks</h2>{chronologicalFindingsComplete ? <><p className="mt-2 text-xs leading-5 text-[#747b76]">These reports are for the same package and include distinct analysis dates. Changes below are based on the later report’s completed vulnerability and script checks.</p>{Number.isFinite(earlierScore) && Number.isFinite(laterScore) && <p className={`mt-3 rounded-md px-3 py-2 text-xs font-medium ${laterScore < earlierScore ? 'bg-[#f6f8f3] text-[#5d7058]' : laterScore > earlierScore ? 'bg-[#fbf7f4] text-[#7c6155]' : 'bg-[#fcfbf9] text-[#69716b]'}`}>{laterScore < earlierScore ? `Potential improvement: the later report score is ${earlierScore - laterScore} points lower.` : laterScore > earlierScore ? `Higher later score: the later report score is ${laterScore - earlierScore} points higher.` : 'The risk score is unchanged between the dated reports.'}</p>}{(() => { const vulnerabilityChanges = findingChanges(earlier.report.vulnerabilities?.vulnerabilities || [], later.report.vulnerabilities?.vulnerabilities || [], (item) => item.id || `${item.summary}|${(item.affected_packages || []).map((pkg) => pkg.name).join(',')}`); const scriptChanges = findingChanges(earlier.report.suspicious_scripts?.findings || [], later.report.suspicious_scripts?.findings || [], scriptKey); const rows = [['Vulnerabilities newly listed in later report', vulnerabilityChanges.newlyListed.map((item) => item.id || item.summary)], ['Vulnerabilities no longer listed', vulnerabilityChanges.noLongerListed.map((item) => item.id || item.summary)], ['Script findings newly listed in later report', scriptChanges.newlyListed.map((item) => `${item.script || 'Script'} · ${item.rule_name || item.rule_id}`)], ['Script findings no longer listed', scriptChanges.noLongerListed.map((item) => `${item.script || 'Script'} · ${item.rule_name || item.rule_id}`)]]; return <div className="mt-3 grid gap-2 sm:grid-cols-2">{rows.map(([title, items]) => <div key={title} className="rounded-lg border border-[#eeece6] bg-[#fcfbf9] p-3"><h3 className="text-[11px] font-semibold text-[#59615b]">{title}</h3><p className="mt-1 text-xs leading-5 text-[#747b76]">{items.length ? items.join('; ') : 'None listed'}</p></div>)}</div> })()}<p className="mt-2 text-[10px] leading-4 text-[#929791]">“No longer listed” does not by itself prove remediation. Confirm package versions and advisory status separately.</p></> : <p className="mt-2 text-xs leading-5 text-[#858a85]">A timeline cannot be established here. Both reports must be for the same package, have distinct analysis timestamps, and contain complete vulnerability and script checks before the UI labels a difference as a potential improvement or newly listed risk. Current sample reports do not include analysis timestamps.</p>}</Panel>

      <Panel><h2 className="text-sm font-semibold text-[#343A38]">Risk overview</h2><div className="mt-3 grid gap-3 md:grid-cols-2"><div className="rounded-lg border border-[#eeece6] bg-[#fcfbf9] p-4"><p className="text-[10px] font-semibold uppercase tracking-wider text-[#929791]">Report A · {left.source}</p><h3 className="mt-1 break-all text-sm font-semibold text-[#343A38]">{left.report.package.name}</h3><div className="mt-3 grid grid-cols-2 gap-2"><SummaryMetric label="Score" value={leftScore === null ? 'Unavailable' : `${leftScore}/100`} /><SummaryMetric label="Classification" value={riskLevel(left.report)} /><SummaryMetric label="Vulnerabilities" value={left.report.vulnerabilities?.count ?? left.report.vulnerabilities?.vulnerabilities?.length ?? 'Unavailable'} /><SummaryMetric label="Suspicious scripts" value={left.report.suspicious_scripts?.count ?? left.report.suspicious_scripts?.findings?.length ?? 'Unavailable'} /></div></div><div className="rounded-lg border border-[#eeece6] bg-[#fcfbf9] p-4"><p className="text-[10px] font-semibold uppercase tracking-wider text-[#929791]">Report B · {right.source}</p><h3 className="mt-1 break-all text-sm font-semibold text-[#343A38]">{right.report.package.name}</h3><div className="mt-3 grid grid-cols-2 gap-2"><SummaryMetric label="Score" value={rightScore === null ? 'Unavailable' : `${rightScore}/100`} /><SummaryMetric label="Classification" value={riskLevel(right.report)} /><SummaryMetric label="Vulnerabilities" value={right.report.vulnerabilities?.count ?? right.report.vulnerabilities?.vulnerabilities?.length ?? 'Unavailable'} /><SummaryMetric label="Suspicious scripts" value={right.report.suspicious_scripts?.count ?? right.report.suspicious_scripts?.findings?.length ?? 'Unavailable'} /></div></div></div></Panel>

      <Panel><h2 className="text-sm font-semibold text-[#343A38]">Vulnerability counts by severity</h2>{leftVulnerabilitiesComplete && rightVulnerabilitiesComplete ? <div className="mt-3 overflow-x-auto"><table className="w-full min-w-[520px] text-left text-xs"><thead><tr className="border-b border-[#e8e5de] text-[10px] uppercase tracking-wider text-[#929791]"><th className="pb-2">Severity</th><th className="pb-2">Report A</th><th className="pb-2">Report B</th><th className="pb-2">Difference (B − A)</th></tr></thead><tbody>{severityOrder.map((severity) => { const a = Number(severityCounts(left.report)[severity] || 0); const b = Number(severityCounts(right.report)[severity] || 0); const delta = b - a; return <tr key={severity} className="border-b border-[#f0eee8] last:border-0"><td className="py-2.5 font-medium text-[#59615b]">{severity}</td><td className="py-2.5 tabular-nums">{a}</td><td className="py-2.5 tabular-nums">{b}</td><td className={`py-2.5 font-semibold tabular-nums ${delta > 0 ? 'text-[#895b50]' : delta < 0 ? 'text-[#60745b]' : 'text-[#858a85]'}`}>{delta > 0 ? '+' : ''}{delta}</td></tr> })}</tbody></table></div> : <p className="mt-3 text-xs leading-5 text-[#766b50]">At least one vulnerability scan is incomplete or unavailable. Known counts are shown above, but severity differences and risk changes cannot be concluded reliably.</p>}</Panel>

      <Panel><h2 className="text-sm font-semibold text-[#343A38]">Suspicious script findings</h2>{scriptComparison ? <><div className="mt-3 grid gap-3 md:grid-cols-3">{[['Only in Report A', scriptComparison.leftOnly], ['Only in Report B', scriptComparison.rightOnly], ['In both reports', scriptComparison.common]].map(([title, findings]) => <div key={title} className="rounded-lg border border-[#eeece6] bg-[#fcfbf9] p-3"><h3 className="text-xs font-semibold text-[#59615b]">{title} <span className="text-[#929791]">({findings.length})</span></h3>{findings.length ? <ul className="mt-2 space-y-2">{findings.map((finding, index) => <li key={`${scriptKey(finding)}-${index}`} className="text-xs leading-5 text-[#747b76]"><strong className="text-[#59615b]">{finding.script || 'Script'} · {finding.severity || 'Unknown'}</strong><span className="block">{finding.description || finding.rule_name || finding.rule_id}</span></li>)}</ul> : <p className="mt-2 text-xs text-[#929791]">None</p>}</div>)}</div><p className="mt-3 text-[10px] leading-4 text-[#929791]">“Only in” describes the selected report contents. It indicates a newly introduced risk only when report chronology and package identity support that conclusion.</p></> : <p className="mt-3 text-xs leading-5 text-[#766b50]">Script analysis is incomplete or unavailable for at least one report. The interface does not infer removed or newly introduced script risks.</p>}</Panel>

      <Panel><h2 className="text-sm font-semibold text-[#343A38]">Dependency information</h2><div className="mt-3 grid gap-3 md:grid-cols-2">{[left, right].map((option, index) => { const report = option.report; const counts = report.dependencies?.counts || {}; const affected = new Set((report.vulnerabilities?.vulnerabilities || []).flatMap((finding) => (finding.affected_packages || []).map((item) => item.name))); return <div key={option.id} className="rounded-lg border border-[#eeece6] bg-[#fcfbf9] p-3"><h3 className="text-xs font-semibold text-[#59615b]">Report {index ? 'B' : 'A'} · {option.report.package.name}</h3><div className="mt-2 grid grid-cols-2 gap-2"><SummaryMetric label="Total" value={counts.total ?? report.dependencies?.all?.length ?? 'Unavailable'} /><SummaryMetric label="Direct / transitive" value={`${counts.direct ?? '—'} / ${counts.transitive ?? '—'}`} /><SummaryMetric label="Unresolved" value={report.dependencies?.unresolved?.length ?? 'Unavailable'} /><SummaryMetric label="Affected by listed vulnerabilities" value={affected.size} /></div></div> })}</div><p className="mt-3 text-[10px] leading-4 text-[#929791]">Dependency counts describe each selected snapshot. Unresolved versions or incomplete manifests limit what can be concluded.</p></Panel>

      <Panel><h2 className="text-sm font-semibold text-[#343A38]">Security recommendations</h2><div className="mt-3 grid gap-3 md:grid-cols-2">{[left, right].map((option, index) => { const items = buildRecommendations(option.report).slice(0, 5); return <div key={option.id} className="rounded-lg border border-[#eeece6] bg-[#fcfbf9] p-3"><h3 className="text-xs font-semibold text-[#59615b]">Report {index ? 'B' : 'A'}</h3>{items.length ? <ol className="mt-2 space-y-2">{items.map((item, itemIndex) => <li key={`${item.title}-${itemIndex}`} className="text-xs leading-5 text-[#747b76]"><strong className="text-[#59615b]">{item.severity}: {item.title}</strong><span className="block">{item.detail}</span></li>)}</ol> : <p className="mt-2 text-xs text-[#858a85]">No finding-specific recommendations in this sample.</p>}</div> })}</div></Panel>
    </div>}
  </>
}
