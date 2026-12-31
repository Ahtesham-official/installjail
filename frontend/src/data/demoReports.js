const severityKeys = ['CRITICAL', 'HIGH', 'MODERATE', 'LOW', 'UNKNOWN']

function makeDependency(name, version, dependencyKind, { dev = false, unresolved = false } = {}) {
  return {
    name,
    alias: null,
    spec: version ? `^${version}` : '*',
    version: unresolved ? null : version,
    resolved_version: unresolved ? null : version,
    version_status: unresolved ? 'unresolved' : 'locked',
    dev,
    optional: false,
    peer: false,
    source: 'package-lock.json',
    dependency_kind: dependencyKind,
    lockfile_path: `node_modules/${name}`,
    registry: true,
    is_pinned: !unresolved,
    notes: unresolved ? ['Version not resolved in this fictional example.'] : [],
  }
}

function makeVulnerability({ id, name, severity, packageName, version, description, fixedVersions = [] }) {
  return {
    id,
    summary: name,
    details: description,
    severity,
    cvss: null,
    affected_packages: [{ name: packageName, version, ecosystem: 'npm' }],
    fixed_versions: fixedVersions,
    references: [],
    details_available: true,
  }
}

function makeScriptFinding({ ruleId, ruleName, severity, script, category, description, remediation, line = 1 }) {
  return {
    rule_id: ruleId,
    rule_name: ruleName,
    category,
    severity,
    confidence: 0.92,
    script,
    line,
    column: 1,
    snippet: 'Demonstration script text; not sourced from a package.',
    matched: 'Demonstration match',
    description,
    remediation,
    indicator_type: category,
    is_core_lifecycle: true,
  }
}

function makeDemoReport({ id, label, packageName, scanStatus, dependencies, vulnerabilities, scripts, missingData = [] }) {
  const direct = dependencies.filter((item) => item.dependency_kind === 'direct')
  const transitive = dependencies.filter((item) => item.dependency_kind === 'transitive')
  const countsBySeverity = Object.fromEntries(severityKeys.map((severity) => [
    severity,
    vulnerabilities.filter((item) => item.severity === severity).length,
  ]))
  const scriptsBySeverity = Object.fromEntries(severityKeys.map((severity) => [
    severity,
    scripts.filter((item) => item.severity === severity).length,
  ]))
  const vulnerabilityWeights = { CRITICAL: 40, HIGH: 22, MODERATE: 14, LOW: 6, UNKNOWN: 5 }
  const scriptWeights = { CRITICAL: 45, HIGH: 25, MODERATE: 12, LOW: 4, UNKNOWN: 3 }
  const vulnerabilityRaw = vulnerabilities.reduce((sum, item) => sum + (vulnerabilityWeights[item.severity] || vulnerabilityWeights.UNKNOWN), 0)
  const scriptRaw = scripts.reduce((sum, item) => sum + (scriptWeights[item.severity] || scriptWeights.UNKNOWN), 0)
  const vulnerabilityTotal = Math.min(vulnerabilityRaw, 60)
  const scriptTotal = Math.min(scriptRaw, 70)
  const scanPenalty = scanStatus === 'partial' ? 10 : 0
  const rawScore = vulnerabilityRaw + scriptRaw + scanPenalty
  const criticalIndicator = vulnerabilities.some((item) => item.severity === 'CRITICAL') || scripts.some((item) => item.severity === 'CRITICAL')
  const floorApplied = criticalIndicator && rawScore < 85
  const score = Math.min(100, Math.max(criticalIndicator ? 85 : 0, rawScore))
  const level = score <= 20 ? 'low' : score <= 40 ? 'moderate' : score <= 60 ? 'medium' : score <= 80 ? 'high' : 'critical'
  const unresolved = dependencies.some((item) => !item.resolved_version)
  const analysisStatus = scanStatus === 'partial' ? 'partial' : 'success'
  const resultKind = analysisStatus === 'partial' ? 'incomplete' : vulnerabilities.length || scripts.length ? 'findings' : 'clean'
  const levelLabel = level === 'moderate' || level === 'medium' ? 'Moderate' : level[0].toUpperCase() + level.slice(1)
  const affectedNames = new Set(vulnerabilities.flatMap((item) => item.affected_packages.map((affected) => affected.name)))
  const recommendation = level === 'critical'
    ? 'Critical demonstration findings: do not install until the severe findings are reviewed and resolved.'
    : level === 'high'
      ? 'High-risk demonstration: review the flagged dependencies and install scripts before use.'
      : level === 'moderate' || level === 'medium'
        ? 'Moderate demonstration findings: review the advisory and script guidance before production use.'
        : 'No findings appear in this fictional example. This does not prove that any real package is safe.'

  return {
    id,
    demo: true,
    demo_label: label,
    schema_version: '1.0.0',
    report_type: 'package_security_analysis',
    generated_at: null,
    package: {
      present: true,
      valid_json: true,
      status: analysisStatus,
      manifest_path: null,
      package_root: null,
      name: packageName,
      version: '1.0.0-demo',
      description: 'Fictional package used only to demonstrate the InstallJail interface.',
      license: null,
      package_type: null,
      engines: {},
      package_manager: 'npm',
      script_names: scripts.map((item) => item.script),
      dependencies: [...dependencies],
      direct_dependencies: direct,
      transitive_dependencies: transitive,
      counts: { total: dependencies.length, direct: direct.length, transitive: transitive.length, dev: dependencies.filter((item) => item.dev).length, optional: 0, peer: 0, non_registry: 0 },
      lockfile: { present: true, path: null, version: 3, valid: !unresolved, error: null },
      warnings: unresolved ? ['Some fictional dependency versions are unresolved.'] : [],
      errors: [],
      anomalies: [],
    },
    analysis: {
      status: analysisStatus,
      result_kind: resultKind,
      started_at: null,
      finished_at: null,
      duration_ms: null,
      checks: {
        manifest: { status: 'success', present: true, valid_json: true },
        scripts: { status: 'success', script_count: scripts.length, finding_count: scripts.length },
        vulnerability_scan: { status: scanStatus, dependencies_checked: dependencies.length, vulnerability_count: vulnerabilities.length },
        risk: { status: 'success', score, level },
      },
      warnings: scanStatus === 'partial' ? ['Demonstration vulnerability results are partial.'] : [],
      errors: [],
      limitations: ['Fictional demonstration data; no package was scanned.'],
    },
    dependencies: {
      direct,
      transitive,
      all: dependencies,
      counts: { total: dependencies.length, direct: direct.length, transitive: transitive.length },
      unresolved: dependencies.filter((item) => !item.resolved_version),
      non_registry: [],
    },
    vulnerabilities: {
      scan_status: scanStatus,
      status: scanStatus,
      vulnerabilities,
      count: vulnerabilities.length,
      counts_by_severity: countsBySeverity,
      skipped: [],
      excluded: [],
      details_unavailable: [],
      errors: [],
      warnings: [],
      scanned_at: null,
    },
    suspicious_scripts: {
      status: 'success',
      scripts_analyzed: scripts.map((item) => ({ name: item.script, is_core_lifecycle: true, length: 0, finding_count: 1 })),
      script_count: scripts.length,
      findings: scripts,
      count: scripts.length,
      core_finding_count: scripts.length,
      findings_by_severity: scriptsBySeverity,
      warnings: [],
      errors: [],
      static_analysis_only: true,
      scripts_executed: false,
    },
    security_indicators: { known_malicious_indicators: scripts.filter((item) => item.severity === 'CRITICAL').length, by_category: {}, malicious: [] },
    risk: {
      score,
      level,
      level_label: levelLabel,
      available: true,
      raw_score: rawScore,
      capped_score: score,
      category_totals: { vulnerabilities: vulnerabilityTotal, script_findings: scriptTotal, anomalies: 0, scan_unverified: scanPenalty },
      category_raw_totals: { vulnerabilities: vulnerabilityRaw, script_findings: scriptRaw, anomalies: 0 },
      caps: { vulnerabilities: 60, script_findings: 70, anomalies: 25 },
      cap_applied: vulnerabilityRaw > vulnerabilityTotal || scriptRaw > scriptTotal,
      critical_floor: criticalIndicator ? 85 : 0,
      floor_applied: floorApplied,
      scan_status: scanStatus,
      scan_unverified_penalty: scanStatus === 'partial' ? 10 : 0,
      contributions: [],
      deduped: { vulnerabilities: vulnerabilities.length, script_findings: scripts.length, anomalies: 0, vulnerability_duplicates_removed: 0, script_duplicates_removed: 0, script_findings_suppressed: 0, anomaly_duplicates_removed: 0 },
      malicious_indicators: [],
      reasons: [`${vulnerabilities.length} fictional vulnerability finding(s) and ${scripts.length} fictional script finding(s).`],
      recommendation,
      config: null,
    },
    recommendation,
    data_completeness: {
      manifest: true,
      lockfile: !unresolved,
      dependencies_resolved: !unresolved,
      vulnerability_scan: scanStatus === 'ok',
      script_analysis: true,
      score_available: true,
      confidence: scanStatus === 'partial' || unresolved ? 'medium' : 'high',
      missing_data: missingData,
    },
    metadata: { engine: { name: 'installjail-risk-engine', version: '1.0.0', schema_version: '1.0.0' }, generated_by: 'InstallJail demonstration data' },
    demo_affected_dependencies: [...affectedNames],
  }
}

const sharedDependencies = [
  makeDependency('sample-parser', '2.4.1', 'direct'),
  makeDependency('sample-http', '1.2.0', 'direct'),
  makeDependency('sample-token', '0.8.2', 'transitive'),
  makeDependency('sample-logger', '2.0.1', 'transitive', { dev: true }),
]

export const DEMO_REPORTS = [
  makeDemoReport({
    id: 'critical-demo',
    label: 'Critical · incomplete sample',
    packageName: 'fictional-ember-demo',
    scanStatus: 'partial',
    dependencies: [...sharedDependencies, makeDependency('sample-unresolved', null, 'transitive', { unresolved: true })],
    vulnerabilities: [
      makeVulnerability({ id: 'DEMO-CRIT-001', name: 'Example remote-code issue', severity: 'CRITICAL', packageName: 'sample-parser', version: '2.4.1', description: 'Fictional critical advisory used to demonstrate the critical severity presentation.', fixedVersions: ['2.4.3'] }),
      makeVulnerability({ id: 'DEMO-HIGH-002', name: 'Example request handling issue', severity: 'HIGH', packageName: 'sample-http', version: '1.2.0', description: 'Fictional high-severity advisory used only in this interface example.', fixedVersions: ['1.2.2'] }),
      makeVulnerability({ id: 'DEMO-MOD-003', name: 'Example validation weakness', severity: 'MODERATE', packageName: 'sample-token', version: '0.8.2', description: 'Fictional moderate advisory with an example fixed version.', fixedVersions: ['0.9.0'] }),
      makeVulnerability({ id: 'DEMO-LOW-004', name: 'Example low-impact issue', severity: 'LOW', packageName: 'sample-logger', version: '2.0.1', description: 'Fictional low-severity advisory for the severity chart example.', fixedVersions: ['2.0.2'] }),
    ],
    scripts: [
      makeScriptFinding({ ruleId: 'DEMO-DOWNLOAD-EXEC', ruleName: 'Download and execute pattern', severity: 'CRITICAL', script: 'postinstall', category: 'download_execution', description: 'Fictional script signal showing a remote download followed by execution.', remediation: 'Remove the remote execution behavior and review the package source.' }),
      makeScriptFinding({ ruleId: 'DEMO-CREDENTIAL-READ', ruleName: 'Credential access pattern', severity: 'HIGH', script: 'install', category: 'credential_access', description: 'Fictional script signal illustrating access to a credential-like environment variable.', remediation: 'Remove unnecessary credential access and rotate exposed credentials if this were a real finding.' }),
    ],
    missingData: ['Vulnerability results are partial.', 'One dependency version is unresolved.'],
  }),
  makeDemoReport({
    id: 'moderate-demo',
    label: 'Moderate · complete sample',
    packageName: 'fictional-willow-demo',
    scanStatus: 'ok',
    dependencies: [...sharedDependencies.slice(0, 3)],
    vulnerabilities: [
      makeVulnerability({ id: 'DEMO-MOD-101', name: 'Example input validation issue', severity: 'MODERATE', packageName: 'sample-parser', version: '2.4.1', description: 'Fictional moderate advisory for demonstrating a complete report.', fixedVersions: ['2.4.3'] }),
    ],
    scripts: [
      makeScriptFinding({ ruleId: 'DEMO-NETWORK-102', ruleName: 'Network request in lifecycle script', severity: 'MODERATE', script: 'prepare', category: 'network_access', description: 'Fictional network behavior that would need context and review.', remediation: 'Confirm the destination and purpose of the request.' }),
    ],
  }),
  makeDemoReport({
    id: 'high-demo',
    label: 'High · complete sample',
    packageName: 'fictional-cedar-demo',
    scanStatus: 'ok',
    dependencies: [...sharedDependencies],
    vulnerabilities: [
      makeVulnerability({ id: 'DEMO-HIGH-201', name: 'Example request handling issue', severity: 'HIGH', packageName: 'sample-http', version: '1.2.0', description: 'Fictional high-severity advisory used only in this interface example.', fixedVersions: ['1.2.2'] }),
    ],
    scripts: [
      makeScriptFinding({ ruleId: 'DEMO-HIGH-SCRIPT-202', ruleName: 'Sensitive environment access', severity: 'HIGH', script: 'install', category: 'credential_access', description: 'Fictional signal illustrating a lifecycle script reading sensitive environment values.', remediation: 'Review whether the access is required and remove it if not.' }),
      makeScriptFinding({ ruleId: 'DEMO-HIGH-SCRIPT-203', ruleName: 'Unexpected network behavior', severity: 'HIGH', script: 'postinstall', category: 'network_access', description: 'Fictional signal illustrating network activity during package installation.', remediation: 'Verify the destination and purpose before allowing this behavior.' }),
    ],
  }),
  makeDemoReport({
    id: 'low-demo',
    label: 'Low · no findings sample',
    packageName: 'fictional-meadow-demo',
    scanStatus: 'ok',
    dependencies: [...sharedDependencies.slice(1, 3)],
    vulnerabilities: [],
    scripts: [],
  }),
]
