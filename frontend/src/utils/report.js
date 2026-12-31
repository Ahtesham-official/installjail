export function summarize(report) {
  const risk = report.risk_engine_results
  const sandbox = report.sandbox_results
  const modes = [risk.integration_mode, sandbox.integration_mode]
  const mock = report.is_mock || modes.includes('mock')
  const realRisk = risk.integration_mode === 'real'
  const runtime = ['worker', 'real'].includes(sandbox.integration_mode)
  const findings = [
    ...(realRisk ? risk.findings : []),
    ...(runtime ? sandbox.findings : []),
  ]
  const counts = {}
  for (const item of findings) {
    let key = String(item.severity).toUpperCase()
    if (key === 'MEDIUM') key = 'MODERATE'
    if (!['CRITICAL', 'HIGH', 'MODERATE', 'LOW', 'INFO'].includes(key)) key = 'UNKNOWN'
    counts[key] = (counts[key] || 0) + 1
  }
  return {
    name: report.package_metadata.original_filename,
    score: realRisk && Number.isFinite(risk.risk_score) ? risk.risk_score : null,
    classification: realRisk ? risk.classification : null,
    mock, findings, counts, risk, sandbox, runtime,
    recommendations: mock
      ? [...(realRisk ? risk.recommendations : []), ...(runtime ? sandbox.recommendations : [])]
      : report.recommendations,
  }
}

export function findingTitle(item) {
  return String(item.rule_name || item.pattern || item.event_type || item.title || item.rule_id || 'Finding')
}
