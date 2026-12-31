import { useEffect, useState } from 'react'
import { useAnalysis } from '../context/AnalysisContext.jsx'

export default function useReportHistory(includeJobs = false) {
  const { api, job } = useAnalysis()
  const [result, setResult] = useState({})
  const [revision, setRevision] = useState(0)
  const status = job?.status

  useEffect(() => {
    if (!api) {
      setResult({})
      return
    }
    const controller = new AbortController()
    const { signal } = controller
    setResult({ api, loading: true })
    Promise.all([api.listReports(signal), includeJobs ? api.listHistory(signal) : null])
      .then(([reports, jobs]) => {
        if (!signal.aborted) setResult({ api, reports: reports.items, jobs: jobs?.items })
      })
      .catch(error => {
        if (!signal.aborted) setResult({ api, error: error.message })
      })
    return () => controller.abort()
  }, [api, status, includeJobs, revision])

  return {
    reports: [], jobs: [],
    ...(api && result.api === api ? result : {}),
    refresh: () => setRevision(n => n + 1),
  }
}
