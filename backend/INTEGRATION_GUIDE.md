# Team integration guide

## Vaishnavi · React

This branch contains no React client. Backend contract tests cover multipart, CORS preflight, job polling and downloads. Verify this browser example in the frontend checkout. Set CORS_ORIGINS to a JSON array of exact origins such as `["http://localhost:5173"]`. These calls assume local development. For shared deployments use a trusted server-side proxy that handles authentication.

```javascript
const api = "http://127.0.0.1:8000/api/v1"

async function request(path, options = {}) {
  const response = await fetch(api + path, options)
  if (!response.ok) {
    const {error} = await response.json()
    throw new Error(error ? error.message + " (" + error.request_id + ")" : "HTTP " + response.status)
  }
  return response
}

async function inspect(file, setJob, setReport, setError) {
  try {
    const form = new FormData()
    form.append("file", file)
    const pkg = await (await request("/packages/upload", {method:"POST", body:form})).json()
    let job = await (await request("/analysis", {
      method:"POST", headers:{"Content-Type":"application/json"},
      body:JSON.stringify({package_id:pkg.package_id})
    })).json()
    const path = "/analysis/" + job.analysis_id
    setJob(job)
    while (["QUEUED","RUNNING"].includes(job.status)) {
      await new Promise(resolve => setTimeout(resolve, 1000))
      job = await (await request(path + "/status")).json()
      setJob(job)
    }
    if (job.status === "CANCELLED") return
    if (job.error) setError(job.error)
    setReport(await (await request(path + "/report")).json())
  } catch (error) {
    setError(error.message)
  }
}

async function download(report, setError) {
  try {
    const res = await request("/reports/" + report.report_id + "/download")
    const a = document.createElement("a")
    a.href = URL.createObjectURL(await res.blob())
    a.download = report.report_id + ".json"
    a.click()
    setTimeout(() => URL.revokeObjectURL(a.href), 1000)
  } catch (error) {
    setError(error.message)
  }
}
```

Render job.status, job.progress, report.is_mock, integration_modes, warnings and overall_assessment prominently. Render findings as escaped text, for example `<pre>{JSON.stringify(report.findings, null, 2)}</pre>`. Keep error state visible. The browser sets the multipart boundary automatically.

## Ahtesham · risk engine

Backend entry point `app.services.risk_engine_service.analyze(path: Path, fmt: str, c: Settings) -> Risk` receives a private UUID path. Set RISK_ENGINE_MODE=real and restart from backend in this checkout. The standard-library module also exposes analyze_package(path), but the adapter uses `risk_engine.analyze_package_json(text, osv_enabled=False)` to avoid host directory and lockfile lookups. It selects package.json at root or a single one-level wrapper. Packages without a usable npm manifest cannot receive a real scan. Wheel storage does not imply Python ecosystem support.

The engine owns scoring, severity weights, caps and penalties. The adapter copies risk.score and risk.level, suspicious_scripts.findings, recommendation, analysis warnings, limitations and completeness evidence. An incomplete engine result maps to partial. No online vulnerability or lockfile coverage is claimed. Run `python -m pytest tests/test_integration.py` in the environment. Agree on dependency disclosure and lockfile handling before enabling online checks.

## Tanya · sandbox

Backend entry point `app.services.sandbox_service.analyze(path: Path, fmt: str, c: Settings) -> Behavior` stages validated files only in a fresh temporary directory for the existing Docker runner. From the repository root build `docker build -t installjail-sandbox:latest sandbox/docker` on an approved isolated worker. Set SANDBOX_MODE=real and restart. The startup probe checks the image. Verify the team's live isolation tests and a harmless fixture before allowing untrusted workloads. Docker execution has not been verified on this machine.

The adapter invokes `sandbox.runner.PackageRunner(logs_dir=...).run_package(package_path)` with the manifest directory and the team's default offline command. No caller controls a command or host path. A nonzero exit, error or failed cleanup is a failure. Timed-out runs retain timeout status. run_id maps to sandbox_job_id. File, process and network events populate activity arrays. High and critical events become findings. Mock mode returns empty activity with a simulation warning. Real errors never select mock mode.

For standalone delivery set TELEMETRY_TOKEN and supply the same value as api_key to `sandbox.backend_client.BackendClient(base_url, api_key=...)`. Use base_url http://127.0.0.1:8000. send_execution_report and send_events post to the two documented routes. Receipts are stored separately because callbacks lack an authenticated backend job correlation field. They cannot overwrite analysis results. Treat event payloads as sensitive.

## Chaitanya · operations

Maintain schema changes in models and repository together. Stop the single API process before copying the entire storage directory for backup or restore. create_all only creates missing tables. Plan explicit migrations before changing existing columns. Reconcile orphaned UUID files after crashes against packages.storage and reports.report_id. Keep storage private and restrict access to the service account.

Use the [setup guide](README.md) for configuration, tests and deployment. Keep API_TOKEN and TELEMETRY_TOKEN separate. Apply upstream authentication, TLS, quotas and log retention. Check readiness and run the MCP smoke test after changing routes. The MCP proxy uses typed REST models and the official SDK. Register tools in app/mcp/tools.py, update discovery expectations in tests/test_mcp.py and revise the [API reference](API_DOCUMENTATION.md) together. Integration availability is probed at startup. Select unavailable explicitly to exercise degraded operation.
