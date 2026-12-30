import Panel from '../Panel.jsx'

export default function DependencyTable({ report }) {
  const dependencies = report.dependencies.all || []
  const affectedNames = new Set((report.vulnerabilities.vulnerabilities || []).flatMap((item) => (item.affected_packages || []).map((pkg) => pkg.name)))
  const counts = report.dependencies.counts || {}

  return (
    <Panel data-gsap-reveal className="!p-4 sm:!p-6">
      <div className="flex flex-col justify-between gap-2 sm:flex-row sm:items-end"><div><p className="text-[9px] font-bold uppercase tracking-[0.17em] text-[#71866D]">Package composition</p><h2 className="mt-1 text-base font-bold text-[#26382E]">Dependency analysis <span className="ml-1 text-[10px] font-semibold text-[#68746a]">· demonstration data</span></h2></div><span className="rounded-md bg-[#E4EBF1] px-2.5 py-1 text-[10px] font-bold text-[#526872]">{counts.direct || 0} direct · {counts.transitive || 0} transitive</span></div>
      <p className="mt-2 text-[11px] leading-5 text-[#626d64]">A dependency without a matching finding is not marked safe. This table reflects only the selected fictional report.</p>
      <div className="mt-4 overflow-x-auto">
        <table className="w-full min-w-[580px] border-collapse text-left text-xs">
          <thead><tr className="border-b border-[#dfe3da] bg-[#f1eee6] text-[9px] uppercase tracking-[0.12em] text-[#526653]"><th scope="col" className="px-2 py-2 font-bold">Dependency</th><th scope="col" className="px-2 py-2 font-bold">Version</th><th scope="col" className="px-2 py-2 font-bold">Type</th><th scope="col" className="px-2 py-2 font-bold">Sample status</th></tr></thead>
          <tbody>{dependencies.map((dependency) => {
            const affected = affectedNames.has(dependency.name)
            const resolved = Boolean(dependency.resolved_version)
            return <tr key={`${dependency.name}-${dependency.dependency_kind}`} className="border-b border-[#eeede6] last:border-0 hover:bg-[#fbfaf6]">
              <td className="px-2 py-3 font-semibold text-[#354B3D]">{dependency.name}{dependency.dev && <span className="ml-2 text-[9px] font-medium text-[#71866D]">dev</span>}</td>
              <td className="px-2 py-3 font-mono text-[10px] text-[#56645A]">{dependency.resolved_version || 'Unresolved'}</td>
              <td className="px-2 py-3 capitalize text-[#626d64]">{dependency.dependency_kind}</td>
              <td className="px-2 py-3"><span className={`inline-flex rounded-sm px-2 py-1 text-[9px] font-bold ${!resolved ? 'bg-[#f7f0df] text-[#746440]' : affected ? 'bg-[#F2E5DF] text-[#85483D]' : 'bg-[#e8eee5] text-[#53694E]'}`}>{!resolved ? 'Needs version review' : affected ? 'Finding linked' : 'No finding linked in sample'}</span></td>
            </tr>
          })}</tbody>
        </table>
      </div>
      {dependencies.length === 0 && <p className="mt-4 text-xs text-[#858a85]">No dependencies are listed in this sample report.</p>}
    </Panel>
  )
}
