# InstallJail Risk Engine

Static package-security analysis for npm packages, with optional OSV-backed
vulnerability lookup. It never executes package install scripts or runtime code.

The engine produces a JSON report with a risk score, severity counts, findings,
limitations, and a recommendation. Version `1.0.0`, schema `1.0.0`.

## Requirements

- Python 3.11+ (developed/tested with 3.13)
- Standard library only; no third-party dependencies

## Quick start

Scan a package directory or a `package.json` file:

```powershell
python -m risk_engine path\to\package.json
```

Useful flags:

| Flag | Description |
| --- | --- |
| `--no-osv` | Skip OSV lookup and mark the vulnerability scan as `skipped` |
| `--no-dev` | Exclude development dependencies from OSV scanning |
| `--timeout` | OSV request timeout in seconds (default `10`) |
| `--retries` | OSV retry count (default `2`) |
| `--json-out` | Write the full JSON report to a file |
| `--pretty` | Pretty-print the report to stdout |

Examples in `examples/sample_packages/`:

- `benign/package.json` - no dependencies or scripts, scores `0` / low
- `suspicious/package.json` - `postinstall` downloads and pipes a remote script into `sh`, scoring `85` / critical

## Python API

```python
import risk_engine

report = risk_engine.analyze_package("path/to/package", osv_enabled=False)

print(report["risk"]["score"], report["risk"]["level"])
print(report["analysis"]["result_kind"])
print(report["recommendation"])
```

`analyze_package_json(text, ...)` accepts the same options plus the manifest
text instead of a path. Both accept `include_dev_dependencies`, OSV timeout and
retry settings, a custom `http_client`, and a `risk_config`.

The public API is in `risk_engine/__init__.py`.

## Report overview

Key top-level sections:

- `package` - manifest, dependencies (direct/transitive), lockfile, anomalies
- `analysis` - status, `result_kind` (`clean`, `findings`, `incomplete`, `failed`), check statuses, warnings, limitations
- `vulnerabilities` - scan status, OSV advisories with CVSS/severity, skipped/excluded dependencies, errors
- `suspicious_scripts` - lifecycle and custom script findings with rule IDs, severity, confidence, remediation
- `security_indicators` - findings grouped by behavior category
- `risk` - score, level, category totals, caps, critical floor, contributions, dedup counts, reasons
- `data_completeness` - per-check availability, confidence, and missing data
- `recommendation` - human-readable next action

`result_kind` is the simplest signal for integration:

- `clean` - no vulnerabilities, script findings, or anomalies
- `findings` - risk evidence was found
- `incomplete` - analysis ran but required data (usually a lockfile or exact versions) was unavailable
- `failed` - the manifest could not be analyzed

## Scoring model

Risk is the sum of weighted contributions, capped per category, then clamped to
`0`-`100`:

- Vulnerability weights: CRITICAL 40, HIGH 22, MODERATE 14, LOW 6, UNKNOWN 5
- Script/anomaly weights: CRITICAL 40, HIGH 25, MODERATE 12, LOW 4, UNKNOWN 3
- Caps: vulnerabilities 60, script findings 70, anomalies 25
- Non-core script findings use a `0.75` weight factor
- A critical finding applies a floor of `85`
- Scan errors add `25`; partial scans add `10`

Dedup and overlap suppression are applied before scoring. Full details are in
`scoring/risk_calculator.py`.

## OSV behavior

- Queries the npm ecosystem through the OSV `querybatch` endpoint, then fetches
  each advisory detail.
- Only dependencies with an exact resolved version are queried. Unpinned ranges
  and dependencies without a lockfile entry are skipped and reflected as
  `partial`/`incomplete`, never treated as clean.
- Pagination (`next_page_token`) is followed; a repeated or invalid token marks
  the scan `partial`.
- Detail requests that fail produce a stub vulnerability with
  `details_available: false` and a `detail_error`; the scan is `partial`.
- Transport/HTTP failures produce a scan error or partial status. The engine
  never fabricates vulnerability results.
- `osv_enabled=False` is supported for offline or hermetic runs.

## Tests

```powershell
python -m unittest discover -s risk_engine/tests
```

Coverage includes manifest/lockfile parsing (including transitive dependencies),
OSV success/failure/detail stubs/unpinned skips, pagination, script detection,
scoring caps/floor/dedup, and end-to-end report generation.