# InstallJail
AI-powered package security analysis and sandbox monitoring platform.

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
