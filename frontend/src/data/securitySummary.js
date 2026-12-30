const SEVERITY_ORDER = ['CRITICAL', 'HIGH', 'MODERATE', 'LOW', 'UNKNOWN']

function countSeverity(counts = {}) {
  return SEVERITY_ORDER
    .map((severity) => [severity, Number(counts[severity] || 0)])
    .filter(([, count]) => count > 0)
    .map(([severity, count]) => `${count} ${severity.toLowerCase()}`)
}

function getSeverityCounts(report) {
  const provided = report?.vulnerabilities?.counts_by_severity
  if (provided) return provided
  const counts = Object.fromEntries(SEVERITY_ORDER.map((severity) => [severity, 0]))
  for (const finding of report?.vulnerabilities?.vulnerabilities || []) {
    const severity = String(finding.severity || 'UNKNOWN').toUpperCase()
    counts[severity] = (counts[severity] || 0) + 1
  }
  return counts
}

function getDependencyFacts(report) {
  const dependencies = report?.dependencies || {}
  const all = dependencies.all || [...(dependencies.direct || []), ...(dependencies.transitive || [])]
  const affected = new Set(report?.demo_affected_dependencies || [])
  for (const finding of report?.vulnerabilities?.vulnerabilities || []) {
    for (const item of finding.affected_packages || []) if (item.name) affected.add(item.name)
  }
  return {
    total: Number(dependencies.counts?.total ?? all.length),
    direct: Number(dependencies.counts?.direct ?? dependencies.direct?.length ?? 0),
    transitive: Number(dependencies.counts?.transitive ?? dependencies.transitive?.length ?? 0),
    unresolved: (dependencies.unresolved || all.filter((item) => !item.resolved_version)).length,
    affected: affected.size,
  }
}

function isFailed(report) {
  const status = String(report?.analysis?.status || '').toLowerCase()
  const checks = Object.values(report?.analysis?.checks || {})
  return ['failed', 'error'].includes(status) || checks.some((check) => ['failed', 'error'].includes(String(check?.status || '').toLowerCase()))
}

export function createSecuritySummary(report) {
  if (!report) return null

  const risk = report.risk || {}
  const analysis = report.analysis || {}
  const completeness = report.data_completeness || {}
  const vulnerabilities = report.vulnerabilities?.vulnerabilities || []
  const scripts = report.suspicious_scripts?.findings || []
  const severityCounts = getSeverityCounts(report)
  const dependency = getDependencyFacts(report)
  const severityText = countSeverity(severityCounts)
  const status = String(analysis.status || 'unknown').toLowerCase()
  const failed = isFailed(report)
  const incomplete = !failed && (
    ['partial', 'incomplete'].includes(status) || analysis.result_kind === 'incomplete' ||
    completeness.vulnerability_scan === false || completeness.lockfile === false ||
    completeness.dependencies_resolved === false || completeness.script_analysis === false
  )
  const score = Number.isFinite(Number(risk.score)) ? Number(risk.score) : null
  const classification = risk.level_label || (risk.level ? String(risk.level).replace(/^./, (letter) => letter.toUpperCase()) : 'Unavailable')
  const findingsTotal = vulnerabilities.length + scripts.length
  const statusLabel = failed ? 'Failed' : incomplete ? 'Incomplete' : status === 'success' ? 'Complete' : classification
  const dependencyText = `${dependency.total} dependencies (${dependency.direct} direct, ${dependency.transitive} transitive); ${dependency.affected} linked to vulnerability findings; ${dependency.unresolved} unresolved.`

  let technical
  let simple
  if (failed) {
    technical = `Analysis status is failed. The report does not provide a dependable result${score === null ? ' or risk score' : `; the available score is ${score}/100 (${classification})`}. Findings and dependency data below may be partial. Check the reported analysis errors before drawing conclusions.`
    simple = 'The analysis did not finish successfully, so its results may be missing or incomplete. Do not use this report to decide whether the package is safe.'
  } else if (incomplete) {
    technical = `Risk score: ${score ?? 'unavailable'}/100 (${classification}). The analysis is incomplete${severityText.length ? ` and returned ${severityText.join(', ')} vulnerability finding${vulnerabilities.length === 1 ? '' : 's'}` : ''}${scripts.length ? ` plus ${scripts.length} suspicious script finding${scripts.length === 1 ? '' : 's'}` : ''}. ${dependencyText} Missing checks or unresolved data can hide additional issues.`
    simple = `This sample has a ${classification.toLowerCase()} risk score${score === null ? '' : ` of ${score} out of 100`}, but some checks or package details are missing. ${vulnerabilities.length + scripts.length ? `It shows ${findingsTotal} finding${findingsTotal === 1 ? '' : 's'}. ` : ''}There may be other issues that the unfinished checks did not find.`
  } else if (findingsTotal > 0) {
    const vulnerabilityPhrase = vulnerabilities.length
      ? `${vulnerabilities.length} vulnerability finding${vulnerabilities.length === 1 ? '' : 's'} (${severityText.join(', ') || 'severity not supplied'})`
      : 'no vulnerability findings'
    technical = `Risk score: ${score ?? 'unavailable'}/100 (${classification}). Completed checks returned ${vulnerabilityPhrase} and ${scripts.length} suspicious script finding${scripts.length === 1 ? '' : 's'}. ${dependencyText} Review the listed advisories and script behavior before relying on this package.`
    simple = `This sample has a ${classification.toLowerCase()} risk score${score === null ? '' : ` of ${score} out of 100`}. The checks found ${vulnerabilities.length ? `${vulnerabilities.length} vulnerability issue${vulnerabilities.length === 1 ? '' : 's'}${severityText.length ? ` (${severityText.join(', ')})` : ''}` : 'no vulnerability issues'} and ${scripts.length} suspicious script${scripts.length === 1 ? '' : 's'}. Review those findings before using the package.`
  } else {
    technical = `Risk score: ${score ?? 'unavailable'}/100 (${classification}). The completed checks returned no vulnerability or suspicious-script findings. ${dependencyText} An empty result is not proof that the package is safe; results depend on the checks and data available.`
    simple = `The completed checks did not return any vulnerability or suspicious-script findings for this sample. That does not prove the package is safe; the checks can only report what they detect.`
  }

  return {
    statusLabel,
    tone: failed || incomplete ? 'caution' : findingsTotal ? 'findings' : 'quiet',
    technical,
    simple,
  }
}
