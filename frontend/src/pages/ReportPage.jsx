import DisconnectedNotice from '../components/DisconnectedNotice.jsx'
import Icon from '../components/Icon.jsx'
import PageHeading from '../components/PageHeading.jsx'
import Panel from '../components/Panel.jsx'
import AppLink from '../components/AppLink.jsx'

const reportSections = ['Package information and analysis date', 'Risk score and classification', 'Vulnerability and script findings', 'Dependency analysis and recommendations', 'Executive summary']

export default function ReportPage({ onNavigate }) {
  return (
    <>
      <PageHeading
        eyebrow="Exportable assessment"
        title="Security reports"
        description="Generate a print-ready PDF from the currently selected demonstration report on the Overview page."
        action={<AppLink to="/overview" onNavigate={onNavigate} className="inline-flex h-10 items-center gap-2 rounded-lg border border-[#dce3d7] bg-[#E9EDE5] px-4 text-sm font-semibold text-[#52614f]">Open report overview</AppLink>}
      />
      <DisconnectedNotice title="Demonstration reports only">The frontend has no backend-generated reports yet. The Overview page can print the selected fictional demonstration report; it is clearly labeled as sample data.</DisconnectedNotice>
      <Panel className="mt-5 !p-5 sm:!p-7">
        <p className="text-[9px] font-bold uppercase tracking-[0.17em] text-[#71866D]">Print-ready report</p>
        <h2 className="mt-1 text-lg font-bold tracking-tight text-[#26382E]">Included PDF sections</h2>
        <ul className="mt-4 grid gap-3 sm:grid-cols-2">
          {reportSections.map((section) => <li key={section} className="flex items-center gap-2.5 text-sm text-[#747b76]"><span className="h-1.5 w-1.5 rounded-full bg-[#a2b09c]" />{section}</li>)}
        </ul>
        <div className="mt-5 flex items-start gap-2 border-t border-[#eeece6] pt-4 text-xs leading-5 text-[#858a85]"><Icon name="file" className="mt-0.5 h-4 w-4 shrink-0 text-[#7b8976]" />The Overview export uses the browser’s native print dialog. Choose Save as PDF; no PDF package or server connection is required.</div>
      </Panel>
    </>
  )
}
