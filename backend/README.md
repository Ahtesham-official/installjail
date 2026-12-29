# InstallJail backend

FastAPI owns the SQLite database, private upload store, job workers and report files. The official Python MCP SDK provides a separate stdio process that forwards typed requests to this one API over loopback. Both clients see the same jobs. The default configuration simulates both integrations. Mock results provide no safety assurance.

## Windows PowerShell

Use Python 3.11 (tested with 3.11.9) or a compatible newer version with pip. Start in the repository root. The commands use the virtual environment directly and do not require activation.

```powershell
Set-Location backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (!(Test-Path .env)) { Copy-Item .env.example .env }
.\.venv\Scripts\python.exe -m app.main
```

Start from backend on every run. Startup creates storage folders, tables, foreign keys and indexes. Existing data persists. Open [Swagger UI](http://127.0.0.1:8000/docs), [OpenAPI](http://127.0.0.1:8000/openapi.json) or [readiness](http://127.0.0.1:8000/api/v1/health/ready).

Environment variables override .env. JSON arrays configure CORS_ORIGINS and ALLOWED_EXTENSIONS. Keep APP_HOST on 127.0.0.1 for local use. For other bindings set API_TOKEN to a long random secret and use an authenticated TLS gateway. Never embed it in a browser bundle. TELEMETRY_TOKEN independently enables the sandbox ingestion endpoints. Keep DEBUG off outside development. See [.env.example](.env.example) for all settings.

## MCP

Keep the API running. In a second PowerShell at the repository root run

```powershell
Set-Location backend
.\.venv\Scripts\python.exe -m app.mcp.server
```

The process waits for stdio protocol messages. Usually the client launches it directly. Substitute absolute paths in this example and use a client that supports cwd. MCP_HOST and MCP_PORT select the local API address. Match APP_PORT and use the same API_TOKEN. Only stdio is enabled. There is no network MCP listener.

```json
{"mcpServers":{"installjail":{"command":"C:/path/to/InstallJail/backend/.venv/Scripts/python.exe","args":["-m","app.mcp.server"],"cwd":"C:/path/to/InstallJail/backend","env":{"MCP_HOST":"127.0.0.1","MCP_PORT":"8000"}}}}
```

## Tests

From backend, with loopback sockets and subprocesses permitted

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m pytest -q tests/test_mcp.py
```

The smoke test starts a temporary Uvicorn server and a real stdio client and server. Tests use disposable storage. They do not execute package code. Starlette currently warns about its HTTPX TestClient compatibility layer.

## Docker

Build from backend. The image includes only the backend and defaults to mocks. Use a named volume to keep uploads, reports and SQLite together. The following generates a temporary development token in the current shell. Use your secret manager for deployment.

```powershell
docker build -t installjail-backend .
$env:API_TOKEN = python -c "import secrets;print(secrets.token_urlsafe(32))"
docker run --rm --name installjail-api -p 127.0.0.1:8000:8000 -e API_TOKEN -v installjail-data:/srv/backend/storage installjail-backend
```

Pass the same token to clients as a Bearer credential. For a different internal port pass -e APP_PORT=8080 and change the mapping to 127.0.0.1:8000:8080. The image runs as UID 10001. Avoid privileged mode and Docker socket mounts. Real adapters need the team modules and, for live sandbox runs, a separately provisioned Docker environment. The backend image does not include those modules.

## Layout and data flow

```text
backend/
  app/
    main.py
    core/       config, logging, exceptions, archive security
    database/   engine, sessions, repository
    models/     package, analysis, report and telemetry tables
    routes/     health, upload, analysis, reports, sandbox
    schemas/    request, response and component models
    services/   uploads, analysis, orchestration, adapters and reports
    mcp/        server, tools and parameter schemas
  storage/      uploads/ and reports/ generated on startup
  tests/        pytest fixtures, API, persistence, limits and MCP tests
  .env.example, .gitignore, .dockerignore, Dockerfile, requirements.txt
  README.md, API_DOCUMENTATION.md, INTEGRATION_GUIDE.md
```

Multipart uploads are spooled by the framework. The service hashes 64 KiB chunks and validates content before committing metadata. Defaults allow 20 MiB per file plus 64 KiB request overhead, 1,000 entries and 64 MiB expanded data. Manifest JSON is capped at 1 MiB. Archive entries must be regular files or directories. ZIP supports stored and deflated files. Wheel validation checks the ZIP structure and WHEEL marker only.

A worker claims each queued job and runs both adapters concurrently. Conditional SQL updates guard progress, cancellation and publication. Each completed orchestration writes a JSON file by temporary rename and stores a report in the same SQLite transaction as the terminal job update. Downloads read SQLite. Filesystem and SQL commits cannot be atomic across a crash.

|Table|Data|
|---|---|
|packages|UUID, client name, private storage reference, byte size, unique SHA-256, format, upload time|
|jobs|UUID, package foreign key, status, progress, timestamps, error, integration modes|
|reports|UUID, unique job foreign key, package foreign key, component JSON, assessment, complete JSON, creation time|
|telemetry|UUID, callback kind, filtered payload JSON, receipt time|

## Operational limits and troubleshooting

- Use a single API process per database. Do not run multiple Uvicorn workers or overlapping replicas. Restart marks orphaned queued and running jobs FAILED. Resubmit by package ID.
- MAX_CONCURRENT_JOBS bounds job workers. The local queue is in memory and has no admission quota. Apply upstream rate and body limits before shared use. ANALYSIS_TIMEOUT_SECONDS starts at worker claim. Cancellation and timeout discard late results. They cannot forcibly interrupt a running thread or guarantee immediate Docker shutdown. Shutdown waits for active calls. The sandbox runner manages its own execution timeout and cleanup.
- A degraded readiness response means a SQL query, storage write or adapter probe failed. Check permissions, the repository layout and Docker image availability. Restart after repairing integrations. A 409 on a report means the job has no published report yet or terminated without one.
- If MCP cannot connect, check the working directory, port, API token and running API. Keep stdout exclusive to MCP. If tests hang creating an asyncio socket pair on Windows, allow local loopback.
- No joint scoring contract, live frontend verification, online OSV scan, user accounts, schema migration framework or automatic retention policy is included. Do not treat any report as installation approval.

See [API reference](API_DOCUMENTATION.md) and [team integration guide](INTEGRATION_GUIDE.md).
