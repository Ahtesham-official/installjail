import { useRef, useState } from 'react'
import AppLink from '../components/AppLink.jsx'
import AnalysisProgress from '../components/analysis/AnalysisProgress.jsx'
import FileSelection from '../components/analysis/FileSelection.jsx'
import DisconnectedNotice from '../components/DisconnectedNotice.jsx'
import Icon from '../components/Icon.jsx'
import Panel from '../components/Panel.jsx'
import { runAnalysisUiDemo } from '../services/analysisUiDemo.js'
import { isSupportedPackageFile, validatePackageInput } from '../utils/packageInputValidation.js'

function fileKey(file) {
  return `${file.name}-${file.size}-${file.lastModified}`
}

export default function NewAnalysisPage({ onNavigate }) {
  const [packageName, setPackageName] = useState('')
  const [packageVersion, setPackageVersion] = useState('')
  const [files, setFiles] = useState([])
  const [fieldErrors, setFieldErrors] = useState({})
  const [fileError, setFileError] = useState('')
  const [status, setStatus] = useState('idle')
  const [activeStage, setActiveStage] = useState(-1)
  const [statusMessage, setStatusMessage] = useState('')
  const demoController = useRef(null)

  function clearFeedback() {
    setFieldErrors({})
    setFileError('')
    setStatusMessage('')
    if (status !== 'loading') setStatus('idle')
  }

  function handleFilesSelected(incomingFiles) {
    const unsupported = incomingFiles.filter((file) => !isSupportedPackageFile(file))
    const supported = incomingFiles.filter(isSupportedPackageFile)
    setFiles((current) => {
      const existing = new Set(current.map(fileKey))
      return [...current, ...supported.filter((file) => !existing.has(fileKey(file)))]
    })
    setFileError(unsupported.length ? `Unsupported file type: ${unsupported.map((file) => file.name).join(', ')}. Choose package.json, package-lock.json, ZIP, TGZ or TAR.GZ.` : '')
    setFieldErrors({})
    setStatus(unsupported.length ? 'error' : 'idle')
    setStatusMessage(unsupported.length ? 'One or more selected files are not supported.' : '')
  }

  function removeFile(fileToRemove) {
    const removeKey = fileKey(fileToRemove)
    setFiles((current) => current.filter((file) => fileKey(file) !== removeKey))
    setFileError('')
    setStatus('idle')
    setStatusMessage('')
  }

  function resetForm() {
    demoController.current?.abort()
    demoController.current = null
    setPackageName('')
    setPackageVersion('')
    setFiles([])
    setFieldErrors({})
    setFileError('')
    setStatus('idle')
    setActiveStage(-1)
    setStatusMessage('')
  }

  async function handleSubmit(event) {
    event.preventDefault()
    if (status === 'loading') return

    const validation = validatePackageInput({ packageName, packageVersion, files })
    setFieldErrors(validation.errors)
    setFileError('')
    if (!validation.valid) {
      setStatus('error')
      setStatusMessage('Check the highlighted fields before previewing the interface.')
      return
    }

    const controller = new AbortController()
    demoController.current = controller
    setStatus('loading')
    setActiveStage(-1)
    setStatusMessage('')

    try {
      await runAnalysisUiDemo(setActiveStage, controller.signal)
      if (!controller.signal.aborted) {
        setStatus('success')
        setStatusMessage('Demo flow complete. No package was analyzed and no security results were generated.')
      }
    } catch (error) {
      if (error.name !== 'AbortError') {
        setStatus('error')
        setStatusMessage('The local interface preview could not finish. No package analysis was performed.')
      }
    } finally {
      if (demoController.current === controller) demoController.current = null
    }
  }

  const locked = status === 'loading'

  return (
    <>
      <section data-gsap-reveal className="analysis-hero rounded-[16px] px-5 py-7 sm:px-8 sm:py-8 lg:px-10">
        <div className="relative z-[1] grid items-end gap-6 lg:grid-cols-[minmax(0,1fr)_250px]">
          <div className="max-w-3xl">
            <p className="text-[9px] font-bold uppercase tracking-[0.21em] text-[#71866D]">Package review · UI demonstration</p>
            <h1 className="mt-2 text-[34px] leading-tight text-[#26382E] sm:text-[42px]">Start with the package.</h1>
            <p className="mt-3 max-w-2xl text-[13px] leading-6 text-[#5f6c60] sm:text-sm">Add package details or choose a manifest to preview the review workspace. Nothing is inspected, uploaded or executed in this frontend demo.</p>
          </div>
          <div className="relative z-[1] border-l-2 border-[#A6B79F] pl-4 lg:ml-auto lg:max-w-[230px]">
            <p className="text-[9px] font-bold uppercase tracking-[0.18em] text-[#71866D]">Intake status</p>
            <p className="mt-1 text-sm font-bold text-[#354B3D]">Ready for a local preview</p>
            <p className="mt-1 text-[11px] leading-5 text-[#68746a]">Server and sandbox are not connected.</p>
          </div>
        </div>
      </section>

      <div className="mt-4"><DisconnectedNotice title="Demonstration mode only">
        The MVP server and sandbox are not connected. The progress preview below is conceptual and will not produce a risk score or security findings.
      </DisconnectedNotice></div>

      <div className="mt-5 grid gap-4 xl:grid-cols-[minmax(0,1.2fr)_minmax(290px,0.8fr)]">
        <Panel data-gsap-reveal className="!p-5 sm:!p-7">
          <div className="mb-6 flex flex-wrap items-end justify-between gap-3 border-b border-[#e7e5dc] pb-4">
            <div><p className="text-[9px] font-bold uppercase tracking-[0.17em] text-[#71866D]">01 / package intake</p><h2 className="mt-1 text-lg font-bold tracking-tight text-[#26382E]">Package information</h2><p className="mt-1 text-[12px] leading-5 text-[#626d64]">Use a name and version, a package manifest, or a supported archive.</p></div>
            <span className="rounded-md border border-[#dce1d6] bg-[#f4f6f0] px-2.5 py-1 text-[9px] font-bold uppercase tracking-[0.13em] text-[#536653]">Local UI only</span>
          </div>

          <form onSubmit={handleSubmit} noValidate className="space-y-4">
            <div className="grid gap-4 sm:grid-cols-2">
              <label className="block text-xs font-medium text-[#59615b]" htmlFor="package-name">npm package name <span className="text-[#929791]">(optional with files)</span>
                <input
                  id="package-name"
                  type="text"
                  name="packageName"
                  value={packageName}
                  onChange={(event) => { setPackageName(event.target.value); clearFeedback() }}
                  aria-invalid={Boolean(fieldErrors.packageName)}
                  aria-describedby={fieldErrors.packageName ? 'package-name-error' : undefined}
                  placeholder="e.g. express or @scope/package"
                  disabled={locked}
                  className={`mt-2 h-12 w-full rounded-md border bg-[#fffdf9] px-3.5 text-sm text-[#26382E] outline-none placeholder:text-[#858f86] focus:ring-2 focus:ring-[#dce6d7] disabled:opacity-60 ${fieldErrors.packageName ? 'border-[#c88774]' : 'border-[#d6dbd2] focus:border-[#71866D]'}`}
                />
                {fieldErrors.packageName && <span id="package-name-error" className="mt-1.5 block text-xs font-medium text-[#965f50]">{fieldErrors.packageName}</span>}
              </label>
              <label className="block text-xs font-medium text-[#59615b]" htmlFor="package-version">Package version <span className="text-[#929791]">(required with name)</span>
                <input
                  id="package-version"
                  type="text"
                  name="packageVersion"
                  value={packageVersion}
                  onChange={(event) => { setPackageVersion(event.target.value); clearFeedback() }}
                  aria-invalid={Boolean(fieldErrors.packageVersion)}
                  aria-describedby={fieldErrors.packageVersion ? 'package-version-error' : undefined}
                  placeholder="e.g. 4.18.2"
                  disabled={locked}
                  className={`mt-2 h-12 w-full rounded-md border bg-[#fffdf9] px-3.5 text-sm text-[#26382E] outline-none placeholder:text-[#858f86] focus:ring-2 focus:ring-[#dce6d7] disabled:opacity-60 ${fieldErrors.packageVersion ? 'border-[#c88774]' : 'border-[#d6dbd2] focus:border-[#71866D]'}`}
                />
                {fieldErrors.packageVersion && <span id="package-version-error" className="mt-1.5 block text-xs font-medium text-[#965f50]">{fieldErrors.packageVersion}</span>}
              </label>
            </div>

            {fieldErrors.packageSource && <p className="rounded-lg border border-[#eadbd3] bg-[#F2E5DF]/60 px-3 py-2.5 text-xs text-[#765344]" role="alert">{fieldErrors.packageSource}</p>}

            <FileSelection files={files} onFilesSelected={handleFilesSelected} onRemoveFile={removeFile} disabled={locked} fileError={fileError} />

            {statusMessage && status !== 'loading' && status !== 'success' && (
              <div className="rounded-lg border border-[#eadbd3] bg-[#F2E5DF]/60 px-3.5 py-3 text-sm text-[#765344]" role="alert">{statusMessage}</div>
            )}
            {status === 'success' && (
              <div className="rounded-lg border border-[#dfe6db] bg-[#E9EDE5]/60 px-3.5 py-3 text-sm leading-5 text-[#626c60]" role="status">{statusMessage}</div>
            )}

            <div className="flex flex-col gap-3 border-t border-[#e7e5dc] pt-5 sm:flex-row sm:items-center">
              <button type="submit" disabled={locked} className="primary-action inline-flex h-12 items-center justify-center gap-2 rounded-md px-5 text-sm font-bold disabled:cursor-wait disabled:opacity-70">
                {locked && <span className="h-4 w-4 animate-spin rounded-full border-2 border-[#c9d2c5] border-t-[#74866e]" />}
                {locked ? 'Previewing demo…' : 'Analyze Package'}
              </button>
              <button type="button" onClick={resetForm} className="inline-flex h-12 items-center justify-center rounded-md border border-[#d6dbd2] bg-white px-4 text-sm font-semibold text-[#52614f] hover:bg-[#f1eee6]">Reset</button>
              <span className="text-[11px] leading-5 text-[#68746a] sm:ml-auto sm:max-w-[225px]">Analyze starts a progress-only UI demo. It does not run analysis.</span>
            </div>
          </form>
        </Panel>

        <div className="space-y-5">
          <AnalysisProgress status={status} activeStage={activeStage} message={statusMessage} />
          <Panel data-gsap-reveal className="!p-5 sm:!p-6">
            <p className="text-[9px] font-bold uppercase tracking-[0.17em] text-[#71866D]">02 / what happens</p>
            <h2 className="mt-1 text-base font-bold tracking-tight text-[#26382E]">A preview of the review flow</h2>
            <p className="mt-2 text-[12px] leading-5 text-[#626d64]">Only the page state changes. Selected files stay in the browser and are not read, uploaded, installed or executed. Future job status and report data can arrive from the team API.</p>
            <AppLink to="/overview" onNavigate={onNavigate} className="mt-4 inline-flex items-center gap-2 text-xs font-bold text-[#354B3D] hover:text-[#71866D]">View overview <Icon name="arrow" className="h-4 w-4" /></AppLink>
          </Panel>
        </div>
      </div>
    </>
  )
}
