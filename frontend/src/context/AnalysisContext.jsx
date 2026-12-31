import { createContext, useContext, useEffect, useRef, useState } from 'react'
import { createAnalysisApi, isActive, MVP_API_TOKEN } from '../services/analysisApi.js'

const AnalysisContext = createContext(null)

export function AnalysisProvider({ children }) {
  const [api, setApi] = useState(null)
  const [job, setJob] = useState(null)
  const [pending, setPending] = useState('')
  const [error, setError] = useState('')
  const [revision, setRevision] = useState(0)
  const action = useRef(null)
  const jobId = job?.job_id
  const tracking = jobId && isActive(job.status)

  useEffect(() => () => action.current?.abort(), [])

  useEffect(() => {
    if (!api || !tracking) return
    const controller = new AbortController()
    const { signal } = controller
    let timer
    async function poll() {
      try {
        const next = await api.getAnalysisStatus(jobId, signal)
        if (signal.aborted) return
        setJob(next)
        if (isActive(next.status)) timer = setTimeout(poll, 3000)
      } catch (err) {
        if (!signal.aborted) setError(err.message)
      }
    }
    poll()
    return () => {
      clearTimeout(timer)
      controller.abort()
    }
  }, [api, jobId, tracking, revision])

  async function run(label, task) {
    if (action.current) return
    const controller = new AbortController()
    action.current = controller
    setPending(label)
    setError('')
    setJob(null)
    try {
      const result = await task(controller.signal)
      if (!controller.signal.aborted) {
        if (result.api) setApi(result.api)
        else if (result.job_id) setJob(result)
        else setError('Missing job ID. Check History before submitting again.')
      }
    } catch (err) {
      if (!controller.signal.aborted) setError(err.message)
    } finally {
      if (action.current === controller) {
        action.current = null
        setPending('')
      }
    }
  }

  function connect(token) {
    return run('Connecting', async signal => {
      const client = createAnalysisApi(token)
      await client.listHistory(signal, 1)
      return { api: client }
    })
  }

  function reset() {
    action.current?.abort()
    action.current = null
    setJob(null)
    setError('')
    setPending('')
  }

  const value = {
    api, job, error, pending, connect, reset,
    busy: Boolean(pending || (tracking && !error)),
    disconnect() { reset(); setApi(null) },
    retry() { setError(''); setRevision(n => n + 1) },
    submit: input => run(input.file ? 'Uploading' : 'Submitting', signal => api.submitAnalysis(input, signal)),
    openJob: id => run('Loading job', signal => api.getAnalysisStatus(id, signal)),
  }
  return <AnalysisContext.Provider value={value}>{children}</AnalysisContext.Provider>
}

export function useAnalysis() {
  return useContext(AnalysisContext)
}

export function ApiAccess() {
  const { api, connect, disconnect, pending, error } = useAnalysis()
  const connectRef = useRef(connect)
  const autoStarted = useRef(false)
  useEffect(() => { connectRef.current = connect })
  useEffect(() => {
    if (api || pending || autoStarted.current || !MVP_API_TOKEN) return
    autoStarted.current = true
    connectRef.current(MVP_API_TOKEN)
  }, [api, pending])
  if (!window.isSecureContext) {
    return <p role="alert" className="mb-4 text-sm text-[#965f50]">Open InstallJail over HTTPS or on localhost to enter an API token.</p>
  }
  if (api) return (
    <div className="mb-4 flex items-center justify-between rounded-md bg-[#E9EDE5] px-4 py-3 text-xs text-[#354B3D]">
      Connected to installjail.onrender.com
      <button type="button" onClick={disconnect} className="font-bold underline">Disconnect</button>
    </div>
  )

  function authenticate(event) {
    event.preventDefault()
    const input = event.currentTarget.querySelector('#api-access')
    const token = input.value.trim()
    input.value = ''
    if (token) connect(token)
  }

  return <form method="post" autoComplete="off" onSubmit={authenticate} className="mb-5 rounded-lg border border-[#dce1d6] bg-white p-4 text-xs text-[#354B3D]">
    <div className="flex flex-wrap items-center gap-3">
      <label htmlFor="api-access" className="font-bold">API token</label>
      <input id="api-access" autoComplete="off" type="password" required disabled={!!pending}
        className="min-w-0 flex-1 rounded-md border border-[#d6dbd2] p-3" placeholder="Render API_TOKEN" />
      <button disabled={!!pending} className="primary-action rounded-md px-4 py-3 font-bold">{pending || 'Connect'}</button>
    </div>
    <p className="mt-2">
      {MVP_API_TOKEN
        ? 'MVP uses the bundled API token. Paste another token to override. Reloading clears access.'
        : 'Use the API credential for installjail.onrender.com. Keep worker tokens private. Reloading clears access.'}
    </p>
    {error && <p role="alert" className="mt-2 text-[#965f50]">{error}</p>}
  </form>
}
