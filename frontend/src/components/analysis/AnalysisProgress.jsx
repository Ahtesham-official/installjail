import { isActive } from '../../services/analysisApi.js'
import Panel from '../Panel.jsx'
import { useAnalysis } from '../../context/AnalysisContext.jsx'

export default function AnalysisProgress() {
  const { job, api, pending, error, retry } = useAnalysis()
  return (
    <Panel data-gsap-reveal className="!p-5 sm:!p-6">
      <p className="text-[9px] font-bold uppercase tracking-[0.17em] text-[#71866D]">03 / job status</p>
      <h2 className="mt-1 text-base font-bold tracking-tight text-[#26382E]">Analysis progress</h2>
      <div role="status" className="mt-4 rounded-lg bg-[#E9EDE5] p-3 text-xs leading-5 text-[#354B3D]">
        {pending || job?.status || (api ? 'Ready for submission' : 'Connect to begin')}
        {Number.isFinite(job?.progress) && <>
          <span className="float-right">{job.progress}%</span>
          <progress aria-label="Analysis progress" max="100" value={job.progress} className="mt-2 w-full accent-[#354B3D]" />
        </>}
        {job && <p className="mt-2 break-all">Job {job.job_id}</p>}
        {job?.status === 'QUEUED' && <p>Waiting for a SandboxWorker. Registry jobs cannot complete without one; upload a package.json or archive for backend analysis instead. You can return through History.</p>}
        {job?.error && <p className="mt-2 break-words">{job.error}</p>}
        {job && !job.report && !isActive(job.status) && <p>No report was returned.</p>}
      </div>
      {api && error && <div role="alert" className="mt-3 text-sm text-[#965f50]">{error}
        {job && <button type="button" onClick={retry} className="ml-2 font-bold underline">Retry status</button>}
      </div>}
    </Panel>
  )
}
