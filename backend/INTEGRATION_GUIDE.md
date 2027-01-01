# Team integration guide

## Vaishnavi · React

This branch contains no React client. The service in `origin/vaishnavi-frontend:frontend/src/services/analysisApi.js` currently has placeholder methods. The examples below are for that integration. Backend tests cover multipart, CORS preflight, registry job polling and downloads. Set CORS_ORIGINS to a JSON array of exact origins such as `["http://localhost:5173"]`. These calls assume local development. For shared deployments use a trusted server-side proxy that handles API authentication. Never send worker or telemetry credentials to a browser.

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

async function inspectRegistry(package_name, version, setJob, setReport, setError, signal) {
  setReport(null)
  setError(null)
  try {
    let job = await (await request("/analyze", {
      method: "POST", headers: {"Content-Type": "application/json"},
      body: JSON.stringify({package_name, version: version || "latest"}), signal
    })).json()
    setJob(job)
    while (["QUEUED", "RUNNING"].includes(job.status)) {
      await new Promise(resolve => setTimeout(resolve, 1500))
      job = await (await request("/jobs/" + job.job_id, {cache: "no-store", signal})).json()
      setJob(job)
    }
    if (job.error) setError(job.error)
    if (job.report) setReport(job.report)
  } catch (error) {
    if (!signal?.aborted) setError(error.message)
  }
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

Pass an AbortController signal and abort on unmount or a new search. Aborting polling leaves the job active. Use `POST /analysis/{job_id}/cancel` for server cancellation. Show PARTIAL as incomplete and keep diagnostic reports visible. Render job.status, job.progress, report.is_mock, integration_modes, warnings and overall_assessment prominently. Render findings as escaped text, for example `<pre>{JSON.stringify(report.findings, null, 2)}</pre>`. Keep error state visible. The browser sets the multipart boundary automatically.

## Ahtesham · risk engine

Backend entry point `app.services.risk_engine_service.analyze(path: Path, fmt: str, c: Settings) -> Risk` receives a private UUID path. Set RISK_ENGINE_MODE=real and restart from backend in this checkout. The adapter validates the upload, materializes it in a private temp directory, and calls `risk_engine.analyze_package_json(text, package_root=..., osv_enabled=False)` so `package-lock.json` is used when present. It does not read host paths. It selects package.json at root or a single one-level wrapper. Packages without a usable npm manifest cannot receive a real scan. Wheel storage does not imply Python ecosystem support.

The engine owns scoring, severity weights, caps and penalties. The adapter copies risk.score and risk.level, suspicious_scripts.findings, recommendation, analysis warnings, limitations and completeness evidence. An incomplete engine result maps to partial. No online vulnerability coverage is claimed; lockfile coverage is local and limited to uploaded archives. Run `python -m pytest tests/test_integration.py` in the environment. Agree on dependency disclosure and lockfile handling before enabling online checks.

## Tanya · sandbox

### External registry worker

The contract was checked against `origin/feature/sandbox-tanya` at `af6eb11` and `origin/main` at `fa705dc`. This backend checkout has the earlier direct runner. Run the external worker from a separate checkout containing `sandbox/worker/queue_worker.py`, `npm_fetcher.py`, `sandbox/executor/execute_package.py` and `sandbox/backend_client.py`. Follow that checkout's sandbox README for the image and isolation tests.

1. On the API server, set WORKER_TOKENS to a private JSON array, one high-entropy Bearer secret per worker. Restart the API. Leave SANDBOX_MODE set for the direct workflow. It has no effect on external assignments. Health and sandbox/status describe direct adapters only.
2. Give each worker only its own secret. Configure `BackendClient(base_url, api_key=...)` with the API origin, without the `/api/v1` suffix. Use HTTPS for remote workers and a private gateway that forwards Authorization, disables caching and does not automatically retry claim requests. Configure API_TOKEN for remote API bindings.
3. On the isolated worker host, supply the origin and secret through the process environment. The following starts the same worker using its default executor and fetcher. The CLI also supports `--backend-url`, `--api-key`, `--runtime` and `--poll-interval`. Avoid putting credentials in process arguments.

```python
import os
from sandbox.backend_client import BackendClient
from sandbox.worker.queue_worker import SandboxWorker

client = BackendClient(os.environ["INSTALLJAIL_API_ORIGIN"],
                       api_key=os.environ["INSTALLJAIL_WORKER_SECRET"])
SandboxWorker(client).run_forever()
```

The worker uses a single Bearer token for polling, results and events. A lease identifies one attempt. There is no heartbeat. Size WORKER_LEASE_SECONDS to include download, Docker startup, execution, cleanup and HTTP delivery. A fetch exception before execution produces no callback. Expired assignments are retried on demand, and earlier callbacks cannot overwrite newer ones. Cancellation closes the backend job but cannot stop a remote container. See the [wire contract](API_DOCUMENTATION.md#registry-jobs).

**Current evidence limits.** PackageExecutor posts its report before SandboxWorker adds package_name and package_version to its local return value. It sends no manifest, resolved registry version or explicit trace-completeness flag. The backend stores the requested spec, reports the worker's directory hash and leaves static risk unavailable. For static scoring of registry jobs, coordinate delivery of a verified manifest tied to the exact artifact with Tanya. Until then, use the upload path for static analysis. Verify a harmless fixture and cleanup on the actual isolated host before deployment.

### Contract verification

Run the regular suite from backend with `python -m pytest -q tests`. The mock HTTP tests in `tests/test_worker_queue.py` exercise concurrency, ownership, retry limits, cancellation, restart and publication. To run the separate loopback contract test, point pytest at a trusted checkout containing Tanya's worker. It uses the real poller, executor, monitors, backend client and HTTP server. The registry fetcher and Docker command runner are test doubles. No npm code runs.

```powershell
.\.venv\Scripts\python.exe -m pytest -q -o pythonpath=C:/path/to/worker-checkout tests/worker_contract.py
```

### Direct uploads and standalone telemetry

Backend entry point `app.services.sandbox_service.analyze(path: Path, fmt: str, c: Settings) -> Behavior` stages validated files only in a fresh temporary directory for the existing Docker runner. From the repository root build `docker build -t installjail-sandbox:latest sandbox/docker` on an approved isolated worker. Set SANDBOX_MODE=real and restart. The startup probe checks the image. Verify the team's live isolation tests and a harmless fixture before allowing untrusted workloads. Docker execution has not been verified on this machine.

The adapter invokes `sandbox.runner.PackageRunner(logs_dir=...).run_package(package_path)` with the manifest directory and the team's default offline command. No caller controls a command or host path. A nonzero exit, error or failed cleanup is a failure. Timed-out runs retain timeout status. run_id maps to sandbox_job_id. File, process and network events populate activity arrays. High and critical events become findings. Mock mode returns empty activity with a simulation warning. Real errors never select mock mode.

For standalone delivery set TELEMETRY_TOKEN and supply the same value as api_key to `sandbox.backend_client.BackendClient(base_url, api_key=...)`. Use base_url http://127.0.0.1:8000. send_execution_report and send_events post to the two documented routes. Legacy run_id payloads and standalone executor runs with automatically generated 12-hex IDs receive separate telemetry receipts. This token cannot claim jobs or publish assignment results. Treat event payloads as sensitive.

## Chaitanya · operations

Maintain schema changes in models and repository together. Stop the single API process before copying the entire storage directory for backup or restore. create_all only creates missing tables. Plan explicit migrations before changing existing columns. Reconcile orphaned UUID files after crashes against packages.storage and reports.report_id. Keep storage private and restrict access to the service account.

Use the [setup guide](README.md) for configuration, tests and deployment. Keep API_TOKEN and TELEMETRY_TOKEN separate. Apply upstream authentication, TLS, quotas and log retention. Check readiness and run the MCP smoke test after changing routes. The MCP proxy uses typed REST models and the official SDK. Register tools in app/mcp/tools.py, update discovery expectations in tests/test_mcp.py and revise the [API reference](API_DOCUMENTATION.md) together. Integration availability is probed at startup. Select unavailable explicitly to exercise degraded operation.
