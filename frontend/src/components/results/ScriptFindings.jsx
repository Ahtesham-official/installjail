import Panel from '../Panel.jsx'

const severityStyles = {
  CRITICAL: 'bg-[#F2E5DF] text-[#85483D] ring-[#dfc7bd]',
  HIGH: 'bg-[#f4e9e1] text-[#925D49] ring-[#e4d1c4]',
  MODERATE: 'bg-[#EAE5F0] text-[#625470] ring-[#d4cbdc]',
  LOW: 'bg-[#e8eee5] text-[#53694E] ring-[#d1ddcd]',
}

export default function ScriptFindings({ findings = [] }) {
  return (
    <Panel data-gsap-reveal className="findings-section !p-4 sm:!p-6">
      <div className="flex items-end justify-between gap-3"><div><p className="text-[10px] font-semibold uppercase tracking-[0.16em] text-[#929791]">Static script review</p><h2 className="mt-1 text-base font-semibold text-[#343A38]">Suspicious scripts <span className="ml-1 text-xs font-normal text-[#858a85]">· demonstration data</span></h2></div><span className="text-xs text-[#858a85]">{findings.length} signals</span></div>
      {findings.length ? <div className="mt-4 space-y-3">{findings.map((finding, index) => (
        <article key={`${finding.rule_id}-${finding.script}-${index}`} className={`findings-card severity-card rounded-md border border-[#e5e4dc] bg-[#fffdf9] p-4 ${finding.severity === 'CRITICAL' ? 'border-l-[#A45F50]' : finding.severity === 'HIGH' ? 'border-l-[#BC8168]' : finding.severity === 'MODERATE' ? 'border-l-[#897A9C]' : 'border-l-[#71866D]'}`}>
          <div className="flex flex-wrap items-center justify-between gap-2"><div className="flex items-center gap-2"><span className="rounded-md border border-[#e8e5de] bg-white px-2 py-1 font-mono text-[11px] text-[#59615b]">{finding.script}</span><span className="text-sm font-medium text-[#414844]">{finding.rule_name || finding.rule_id}</span></div><span className={`rounded-md px-2 py-1 text-[10px] font-semibold uppercase tracking-wide ring-1 ring-inset ${severityStyles[finding.severity] || 'bg-[#E4EBF1] text-[#596971] ring-[#d5dfe5]'}`}>{finding.severity || 'UNKNOWN'}</span></div>
          <p className="mt-3 text-sm leading-6 text-[#69716b]">{finding.description || 'No explanation was provided in this report.'}</p>
          {finding.snippet && <code className="mt-3 block overflow-x-auto rounded-md border border-[#eeece6] bg-[#f5f3ee] px-3 py-2.5 font-mono text-[11px] text-[#58645a]">{finding.snippet}</code>}
          <p className="mt-3 border-t border-[#eeece6] pt-3 text-xs leading-5 text-[#626a64]"><span className="font-semibold text-[#59615b]">Recommended action: </span>{finding.remediation || 'Review the script behavior and package source.'}</p>
        </article>
      ))}</div> : <p className="mt-4 rounded-lg border border-dashed border-[#e4e2dc] bg-[#fcfbf9] p-4 text-xs leading-5 text-[#858a85]">No suspicious-script findings are listed in this sample. Static checks and missing runtime context mean this is not proof of safety.</p>}
    </Panel>
  )
}
