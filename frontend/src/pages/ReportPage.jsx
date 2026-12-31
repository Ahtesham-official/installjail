import PageHeading from '../components/PageHeading.jsx'
import Panel from '../components/Panel.jsx'
import AppLink from '../components/AppLink.jsx'
import ReportState from '../components/results/ReportState.jsx'
import PrintableSecurityReport from '../components/results/PrintableSecurityReport.jsx'

export default function ReportPage({ onNavigate }) {
  return <>
    <PageHeading eyebrow="Exportable assessment" title="Security reports" description="Print the selected report or save it as a PDF." action={<PrintableSecurityReport />} />
    <ReportState>{report => <Panel className="space-y-3 break-all text-sm">
      <h2 className="font-bold">Report {report.report_id}</h2>
      <p>Job {report.analysis_id}</p>
      <p>SHA-256 {report.sha256}</p>
      <p>Duration {report.analysis_duration} s</p>
      <AppLink to="/overview" onNavigate={onNavigate} className="inline-block font-bold underline">Open overview</AppLink>
      <details><summary className="cursor-pointer">Original backend JSON including integration modes</summary>
        <pre className="mt-3 overflow-auto whitespace-pre-wrap text-xs">{JSON.stringify(report, null, 2)}</pre>
      </details>
    </Panel>}</ReportState>
  </>
}
