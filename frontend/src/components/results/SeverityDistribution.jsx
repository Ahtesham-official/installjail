const severities = [
  { key: 'CRITICAL', label: 'Critical', color: 'bg-[#A45F50]', text: 'text-[#85483D]' },
  { key: 'HIGH', label: 'High', color: 'bg-[#BC8168]', text: 'text-[#925D49]' },
  { key: 'MODERATE', label: 'Moderate', color: 'bg-[#897A9C]', text: 'text-[#625470]' },
  { key: 'LOW', label: 'Low', color: 'bg-[#71866D]', text: 'text-[#53694E]' },
  { key: 'UNKNOWN', label: 'Unknown', color: 'bg-[#687D88]', text: 'text-[#526872]' },
]

export default function SeverityDistribution({ counts = {} }) {
  const visible = severities.filter((item) => item.key !== 'UNKNOWN' || Number(counts.UNKNOWN || 0) > 0)
  const total = severities.reduce((sum, item) => sum + Number(counts[item.key] || 0), 0)

  return (
    <div>
      <div className="flex items-center justify-between gap-3">
        <h3 className="text-xs font-semibold text-[#59615b]">Vulnerabilities by severity</h3>
        <span className="rounded-md bg-[#f1eee6] px-2 py-1 text-[10px] font-bold tabular-nums text-[#536653]">{total} total</span>
      </div>
      <div className="mt-4 flex h-5 overflow-hidden rounded-sm bg-[#edece5] ring-1 ring-inset ring-[#e1e0d7]" role="img" aria-label={total ? `Severity distribution across ${total} demonstration vulnerabilities` : 'No vulnerabilities listed in this demonstration report'}>
        {total > 0 && visible.map((item) => {
          const count = Number(counts[item.key] || 0)
          if (!count) return null
          return <span data-gsap-chart-bar key={item.key} className={`${item.color} h-full`} style={{ width: `${(count / total) * 100}%` }} title={`${item.label}: ${count}`} />
        })}
      </div>
      <div className="mt-4 grid grid-cols-2 gap-x-4 gap-y-3 sm:grid-cols-3">
        {visible.map((item) => (
          <div key={item.key} className="flex items-center gap-2 text-xs">
            <span className={`h-2.5 w-2.5 rounded-[2px] ${item.color}`} />
            <span className="font-medium text-[#53614F]">{item.label}</span>
            <span className={`ml-auto font-semibold tabular-nums ${item.text}`}>{Number(counts[item.key] || 0)}</span>
          </div>
        ))}
      </div>
      {total === 0 && <p className="mt-3 text-[11px] leading-5 text-[#858a85]">No vulnerability findings are listed in this sample. This is not proof that a real package is safe.</p>}
    </div>
  )
}
