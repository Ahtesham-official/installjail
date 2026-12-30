import Icon from '../Icon.jsx'
import Panel from '../Panel.jsx'

const stages = ['Package inspection', 'Vulnerability checks', 'Suspicious-script analysis']

export default function AnalysisProgress({ status, activeStage = -1, message }) {
  const busy = status === 'loading'
  const complete = status === 'success'
  const failed = status === 'error'

  return (
    <Panel data-gsap-reveal className="!p-5 sm:!p-6">
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="text-[9px] font-bold uppercase tracking-[0.17em] text-[#71866D]">03 / progress preview</p>
          <h2 className="mt-1 text-base font-bold tracking-tight text-[#26382E]">Analysis progress</h2>
          <p className="mt-1 text-[11px] leading-5 text-[#626d64]">Conceptual stages for a future server-backed analysis.</p>
        </div>
        <span className="rounded-full border border-[#dce1d6] bg-[#f1eee6] px-2 py-1 text-[9px] font-bold uppercase tracking-[0.13em] text-[#536653]">UI demo</span>
      </div>

      {busy && <div className="mt-4 rounded-lg border border-[#dfe6db] bg-[#E9EDE5]/50 p-3 text-xs leading-5 text-[#626c60]" role="status" aria-live="polite">Previewing the progress interface only. No files are being analyzed and no server request is being made.</div>}
      {complete && <div className="mt-4 rounded-lg border border-[#dfe6db] bg-[#E9EDE5]/50 p-3 text-xs leading-5 text-[#626c60]" role="status" aria-live="polite">Demo flow complete. No package was analyzed and no security results were generated.</div>}
      {failed && <div className="mt-4 rounded-lg border border-[#eadbd3] bg-[#F2E5DF]/60 p-3 text-xs leading-5 text-[#765344]" role="alert">{message || 'Please review the highlighted input fields.'}</div>}
      {!busy && !complete && !failed && <div className="mt-4 rounded-lg border border-[#e8e5de] bg-[#fcfbf9] p-3 text-xs leading-5 text-[#858a85]">Ready to preview the interface. Starting the demo will not inspect or upload a package.</div>}

      <ol className="mt-5 space-y-3">
        {stages.map((stage, index) => {
          const reached = busy && index <= activeStage
          const done = complete
          const active = busy && index === activeStage
          return (
            <li key={stage} className="flex items-center gap-3">
              <span className={`grid h-8 w-8 shrink-0 place-items-center rounded-md border text-xs font-bold ${done || reached ? 'border-[#71866D] bg-[#354B3D] text-[#F8F6F1]' : 'border-[#dce1d6] bg-white text-[#71866D]'}`}>
                {active ? <span className="h-3 w-3 animate-spin rounded-full border-2 border-[#c9d2c5] border-t-[#74866e]" /> : done ? <Icon name="check" className="h-3.5 w-3.5" /> : index + 1}
              </span>
              <span className={`text-xs ${active || done ? 'font-semibold text-[#354B3D]' : 'text-[#68746a]'}`}>{stage}</span>
              {active && <span className="ml-auto text-[10px] text-[#858a85]">Demo step</span>}
            </li>
          )
        })}
      </ol>
    </Panel>
  )
}
