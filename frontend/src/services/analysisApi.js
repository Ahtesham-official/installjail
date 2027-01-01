export const API_ROOT = import.meta.env?.VITE_API_URL ?? 'https://installjail.onrender.com/api/v1'
export const isActive = status => status === 'QUEUED' || status === 'RUNNING'

export function createAnalysisApi(token) {
  if (!token) throw new Error('An API token is required.')
  async function request(path, signal, body) {
    const headers = { Authorization: 'Bearer ' + token }
    const multipart = body instanceof FormData
    if (body && !multipart) headers['Content-Type'] = 'application/json'
    let response
    try {
      response = await fetch(API_ROOT + path, {
        method: body ? 'POST' : 'GET',
        headers,
        body: multipart ? body : JSON.stringify(body),
        credentials: 'omit',
        redirect: 'error',
        cache: 'no-store',
        referrerPolicy: 'no-referrer',
        signal: AbortSignal.any([signal, AbortSignal.timeout(90000)]),
      })
    } catch {
      if (signal.aborted) throw signal.reason
      throw new Error('Could not reach InstallJail. Check your connection and allowed origin.' +
        (body ? ' Check History before resubmitting.' : ''))
    }
    const data = await response.json().catch(() => null)
    if (response.status === 401) throw new Error('Authentication failed. Check the API token and reconnect.')
    if (response.status === 403) throw new Error('Access denied. Check your API token and the allowed frontend origins.')
    if (!response.ok) throw new Error(data?.error?.message || 'Request failed (HTTP ' + response.status + ').')
    if (!data) throw new Error('InstallJail returned an empty or invalid response.')
    return data
  }

  return {
    async submitAnalysis({ packageName, packageVersion, file }, signal) {
      if (!file) {
        return request('/analyze', signal, {
          package_name: packageName.trim(), version: packageVersion.trim() || 'latest',
        })
      }
      const form = new FormData()
      form.append('file', file)
      const uploaded = await request('/packages/upload', signal, form)
      if (!uploaded.package_id) throw new Error('No package ID returned for the upload.')
      const job = await request('/analysis', signal, { package_id: uploaded.package_id })
      return { ...job, job_id: job.analysis_id }
    },
    async getAnalysisStatus(id, signal) {
      const job = await request('/jobs/' + encodeURIComponent(id), signal)
      if (job.job_id !== id || (job.report && job.report.analysis_id !== id) ||
          !['QUEUED', 'RUNNING', 'COMPLETED', 'PARTIAL', 'FAILED', 'CANCELLED'].includes(job.status)) {
        throw new Error('Unexpected job response. Try refreshing the status.')
      }
      return job
    },
    listHistory: (signal, limit = 50) => request('/analysis?limit=' + limit, signal),
    listReports: signal => request('/reports?limit=50', signal),
  }
}
