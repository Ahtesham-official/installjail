/**
 * Integration seam for the team MVP server.
 * Endpoint URLs and payloads are intentionally not defined until the team
 * confirms its API contract. These methods make no network requests.
 */
async function notConfigured() {
  throw new Error('The InstallJail MVP server API is not configured yet.')
}

export const analysisApi = Object.freeze({
  submitAnalysis: notConfigured,
  getAnalysisStatus: notConfigured,
  getReport: notConfigured,
  listHistory: notConfigured,
})
