# InstallJail
AI-powered package security analysis and sandbox monitoring platform.

## Backend and sandbox queue

Follow the [FastAPI setup](backend/README.md) for uploads, MCP and the durable
npm queue. Submit a package name with `POST /api/v1/analyze` and poll
`GET /api/v1/jobs/{job_id}`. The worker runs separately and needs its own
Bearer credential. See the [API reference](backend/API_DOCUMENTATION.md) and
[React and SandboxWorker guide](backend/INTEGRATION_GUIDE.md) for the contracts
and the limits of reports without a package manifest.

## Risk engine

`risk_engine/` is a standalone, standard-library-only package analyzer for npm
manifests. It parses dependencies (including transitive lockfile entries),
detects suspicious install scripts, optionally queries OSV for vulnerabilities,
and scores risk into a JSON report.

Quick start:

```powershell
python -m risk_engine path\to\package.json
python -m risk_engine --no-osv --pretty path\to\package.json
```

See `risk_engine/README.md` for the Python API, report structure, scoring
model, OSV behavior, and tests.
