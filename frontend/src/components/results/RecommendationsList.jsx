import Panel from '../Panel.jsx'

const rank = { CRITICAL: 0, HIGH: 1, MODERATE: 2, LOW: 3, UNKNOWN: 4 }

export function buildRecommendations(report) {
  const items = []
  for (const finding of report.vulnerabilities.vulnerabilities || []) {
    const affected = finding.affected_packages?.[0]
    const fixed = finding.fixed_versions || []
    items.push({
      severity: finding.severity || 'UNKNOWN',
      title: `${finding.id}: ${finding.summary || 'Review advisory'}`,
      detail: fixed.length && affected ? `Consider upgrading ${affected.name} to ${fixed.join(', ')}.` : 'Review the advisory details and confirm a supported remediation path.',
    })
  }
  for (const finding of report.suspicious_scripts.findings || []) {
    items.push({
      severity: finding.severity || 'UNKNOWN',
      title: `${finding.script}: ${finding.rule_name || finding.rule_id}`,
      detail: finding.remediation || 'Review the script behavior and package source.',
    })
  }
  if (report.data_completeness.missing_data?.length) {
    items.push({
      severity: 'MODERATE',
      title: 'Resolve analysis gaps',
      detail: `Review incomplete data: ${report.data_completeness.missing_data.join('; ')}.`,
    })
  }
  return items.sort((left, right) => (rank[left.severity] ?? 4) - (rank[right.severity] ?? 4))
}

export default function RecommendationsList({ report }) {
  const recommendations = buildRecommendations(report)
  return (
    <Panel data-gsap-reveal className="!p-4 sm:!p-6">
      <div><p className="text-[9px] font-bold uppercase tracking-[0.17em] text-[#71866D]">Prioritized next steps</p><h2 className="mt-1 text-base font-bold text-[#26382E]">Security recommendations <span className="ml-1 text-[10px] font-semibold text-[#68746a]">· demonstration data</span></h2></div>
      {report.risk.recommendation && <p className="mt-3 border-l-[3px] border-[#71866D] bg-[#f1f4ed] px-3.5 py-3 text-[13px] font-medium leading-5 text-[#354B3D]">{report.risk.recommendation}</p>}
      {recommendations.length ? <ol className="mt-4 space-y-2">{recommendations.map((item, index) => <li key={`${item.title}-${index}`} className="findings-card flex gap-3 rounded-md border border-[#e5e4dc] bg-[#fffdf9] p-3.5"><span className="grid h-7 w-7 shrink-0 place-items-center rounded-md bg-[#354B3D] text-[10px] font-bold text-[#F8F6F1]">{String(index + 1).padStart(2, '0')}</span><div className="min-w-0"><div className="flex flex-wrap items-center gap-2"><span className="break-words text-xs font-bold text-[#354B3D]">{item.title}</span><span className="rounded-sm bg-[#f1eee6] px-1.5 py-0.5 text-[9px] font-bold uppercase tracking-wider text-[#526653]">{item.severity}</span></div><p className="mt-1.5 text-[11px] leading-5 text-[#626d64]">{item.detail}</p></div></li>)}</ol> : <p className="mt-4 rounded-md border border-dashed border-[#d6dbd2] bg-[#f8f7f2] p-4 text-xs leading-5 text-[#626d64]">No finding-specific recommendations are listed in this sample. Continue normal verification; no scan can prove a package safe.</p>}
      <p className="mt-3 text-[9px] font-medium text-[#68746a]">Recommendations shown here are derived from the selected demonstration report.</p>
    </Panel>
  )
}
