# InstallJail API v1

Use http://127.0.0.1:8000 locally. All identifiers are UUIDs except the sandbox's own run ID. Successful responses are JSON with HTTP 200 unless indicated. POST requests need Content-Length. The server returns X-Request-ID. Health is public. Supply Authorization with a Bearer token when API_TOKEN is configured. The two telemetry POSTs always require a separate TELEMETRY_TOKEN.

## REST

|Method|Path|Body or query|Result|
|---|---|---|---|
|GET|`/health`|—|Health (unversioned)|
|GET|`/api/v1/health`|—|Health|
|GET|`/api/v1/health/ready`|—|Health, 503 when degraded|
|POST|`/api/v1/packages/upload`|multipart file|PackageInfo, 201 new or 200 duplicate|
|GET|`/api/v1/packages`|pagination|Page[PackageInfo]|
|GET|`/api/v1/packages/{package_id}`|—|PackageInfo|
|POST|`/api/v1/analysis`|Create|JobInfo, 202|
|GET|`/api/v1/analysis`|pagination|Page[JobInfo]|
|GET|`/api/v1/analysis/{analysis_id}`|—|JobInfo|
|GET|`/api/v1/analysis/{analysis_id}/status`|—|JobInfo|
|POST|`/api/v1/analysis/{analysis_id}/cancel`|—|JobInfo|
|GET|`/api/v1/analysis/{analysis_id}/report`|—|Unified|
|GET|`/api/v1/reports`|pagination|Page[Unified]|
|GET|`/api/v1/reports/{report_id}`|—|Unified|
|GET|`/api/v1/reports/{report_id}/download`|—|Unified JSON attachment|
|GET|`/api/v1/sandbox/status`|—|{integration_mode}|
|GET|`/api/v1/sandbox/{analysis_id}`|—|Behavior|
|POST|`/api/v1/sandbox/results`|Execution|{receipt_id}, 201|
|POST|`/api/v1/sandbox/events`|Events|{receipt_id}, 201|

`GET /docs` opens Swagger UI, `GET /redoc` opens ReDoc and `GET /openapi.json` returns machine-readable schemas. In token mode use an authenticated client to fetch documentation.

## Types

- **Health** contains status (ok or degraded), database and storage booleans, risk_engine and sandbox modes and version. Each mode is mock, real or unavailable. Readiness checks storage writes, a SQL query and startup adapter availability.
- **PackageInfo** contains package_id, original_filename, file_size in bytes, sha256 in lowercase hex, package_type, uploaded_at and status UPLOADED. Send one multipart field named file. Supported names are package.json, *.zip, *.whl, *.tgz and *.tar.gz. Repeated content returns original metadata and X-Duplicate true.
- **Create** requires only package_id. **JobInfo** contains analysis_id, package_id, status, integer progress (0–100), created_at, nullable started_at, completed_at and error, and integration_modes mapping risk_engine and sandbox to modes. Timestamps use ISO 8601 UTC.
- **Page[T]** contains integer total, offset, limit and items (array of T). Query offset defaults to 0 and must be nonnegative. Limit defaults to 20 and ranges from 1 through 100. Newest first.
- **Risk** and **Behavior** both contain status (success, partial, failed, timeout or unavailable), integration_mode, findings (object array), warnings and recommendations (string arrays), and duration in seconds. Risk adds nullable risk_score and classification and an evidence object. Behavior adds nullable sandbox_job_id and arrays file_activity, process_activity and network_activity.
- **Unified** contains report_id, analysis_id, package_id, package_metadata (PackageInfo), sha256, analysis_status, risk_engine_results (Risk), sandbox_results (Behavior), overall_assessment, findings, recommendations, warnings, integration_modes, is_mock (boolean), created_at and analysis_duration in seconds. The assessment is INCONCLUSIVE pending a joint verdict policy.
- **Events** requires events, an array of objects with string event_type, timestamp, process, severity, optional file and optional details object. **Execution** additionally requires run_id (string), exit_code (integer), timed_out and cleanup_ok (booleans), error (string or null) and summary (object). Receipts contain a UUID. Extra runner fields such as package_path are discarded.

## Lifecycle and errors

QUEUED → RUNNING → COMPLETED when both components succeed, PARTIAL when only some evidence is available, or FAILED when neither succeeds. Mock completion describes workflow completion only. Either active state can become CANCELLED. Cancellation wins if its database update commits before report publication. Interrupted jobs become FAILED on startup. Integration errors and timeouts are represented in the job and component results. A failed job may have a diagnostic report. Cancelled jobs have none.

|HTTP|Meaning|
|---|---|
|400 / 415|Malformed archive or unsafe filename / unsupported extension|
|401 / 403|Invalid credentials / telemetry disabled or origin denied|
|404 / 405|Unknown resource / unsupported method|
|409|Terminal cancellation or report unavailable|
|411 / 413|Missing length / size limit exceeded|
|422|Invalid ID, pagination, body or multipart field|
|500 / 503|Internal failure / database failure or degraded readiness|

Application errors use this shape. Readiness returns Health even on 503.

```json
{"error":{"code":404,"message":"Package not found","request_id":"654e8e2d-ce6e-4f2f-b5da-3323b02c94f0"}}
```

## Examples

```powershell
$api = "http://127.0.0.1:8000/api/v1"
$p = curl.exe -fsS -F "file=@../risk_engine/examples/sample_packages/benign/package.json" "$api/packages/upload" | ConvertFrom-Json
$j = Invoke-RestMethod "$api/analysis" -Method Post -ContentType application/json -Body (@{package_id=$p.package_id} | ConvertTo-Json)
Invoke-RestMethod "$api/analysis/$($j.analysis_id)/status"
Invoke-RestMethod "$api/reports?limit=5&offset=0"
```

Example health response and accepted job

```json
{"status":"ok","database":true,"storage":true,"risk_engine":"mock","sandbox":"mock","version":"1.0.0"}
```

```json
{"analysis_id":"e44ca7b8-27ae-4bd8-8194-c28c29fe65de","package_id":"36560c07-95ca-4635-9173-c187cd39c201","status":"QUEUED","progress":0,"created_at":"2026-12-27T08:00:00+00:00","started_at":null,"completed_at":null,"error":null,"integration_modes":{"risk_engine":"mock","sandbox":"mock"}}
```

## MCP stdio

Initialize, call tools/list, then tools/call. Structured content follows the REST types above. Invalid parameters and HTTP failures yield tool errors. Example call arguments for analyze_package are `{"package_id":"36560c07-95ca-4635-9173-c187cd39c201"}`.

|Tool|Arguments|Structured content|Purpose|
|---|---|---|---|
|`check_health`|{}|Health|Check database, storage and configured integrations.|
|`get_package_info`|package_id UUID|PackageInfo|Read metadata and SHA-256.|
|`list_packages`|limit, offset optional|Page[PackageInfo]|Page through stored packages.|
|`analyze_package`|package_id UUID|JobInfo|Queue an existing package for analysis.|
|`get_analysis_status`|analysis_id UUID|JobInfo|Check job state and progress.|
|`get_analysis_result`|analysis_id UUID|Unified|Retrieve the finished analysis including partial results.|
|`get_risk_report`|analysis_id UUID|Risk|Read static findings and risk evidence.|
|`get_sandbox_report`|analysis_id UUID|Behavior|Read sandbox activity.|
|`get_unified_report`|analysis_id UUID|Unified|Read the complete unified report.|
|`list_analyses`|limit, offset optional|Page[JobInfo]|Page through job history.|
|`cancel_analysis`|analysis_id UUID|JobInfo|Cancel a queued or running job.|
