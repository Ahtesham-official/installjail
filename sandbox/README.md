# InstallJail Sandbox & Behavioral Monitoring

Isolated Ubuntu/Docker execution environment and behavioral telemetry pipeline for analyzing untrusted npm packages without executing them on the host.

## Architecture

```text
sandbox/
├── docker/
│   ├── Dockerfile             # Ubuntu 24.04 + Node.js + npm + strace + non-root user (10001)
│   └── docker-compose.yml     # Hardened runtime defaults (network_mode: none, cap_drop: ALL)
├── monitoring/
│   ├── process_monitor.py     # Parses strace execve/clone + command logs, flags suspicious tools
│   ├── network_monitor.py     # Parses strace connect() attempts & honeytoken exfiltration
│   └── file_monitor.py        # Parses strace openat/unlink + docker diff for credential/persistence access
├── runner/
│   ├── execution_manager.py   # Disposable container lifecycle manager & hardened Docker flags
│   └── package_runner.py      # Seeds synthetic honeytokens, runs strace-wrapped npm install, saves JSON logs
├── backend_client.py          # Stdlib HTTP client for FastAPI backend delivery
├── logs/                      # Timestamped JSON execution reports (<run_id>.json)
└── tests/                     # Unit tests + Docker live security tests
```

## Security Configuration Explained

Every container created by `ExecutionManager` or `docker-compose.yml` enforces:

| Setting | Value | Purpose |
| :--- | :--- | :--- |
| `--user` | `10001:10001` | Runs as unprivileged `sandbox` user; never root. |
| `--network` | `none` | Disables all outbound/inbound networking by default. |
| `--cap-drop` | `ALL` | Drops all Linux kernel capabilities. |
| `--security-opt` | `no-new-privileges:true` | Blocks setuid/setgid privilege escalation. |
| `--read-only` | `true` | Prevents writes to system binaries and `/etc`. |
| `--tmpfs` | `/tmp`, `/sandbox/work`, `/sandbox/telemetry`, `/home/sandbox` | Provides bounded, ephemeral writable space (`nosuid,nodev`). |
| `--cpus` / `--memory` / `--pids-limit` | `1.0` / `512m` / `64` | Prevents CPU exhaustion, OOM host impact, and fork bombs. |
| Docker socket & host mounts | None | Never exposes `/var/run/docker.sock` or sensitive host directories. |

## Setup & Docker Commands

Build the sandbox image:

```powershell
docker build -t installjail-sandbox:latest -f sandbox/docker/Dockerfile sandbox/docker
```

Or using Docker Compose:

```powershell
docker compose -f sandbox/docker/docker-compose.yml build
```

Run a package analysis from Python:

```python
from sandbox.backend_client import BackendClient
from sandbox.runner.package_runner import PackageRunner

client = BackendClient("http://127.0.0.1:8000")
runner = PackageRunner(logs_dir="sandbox/logs", backend_client=client)
report = runner.run_package("path/to/untrusted-npm-package")
print(report["summary"])
```

## FastAPI Backend Integration

`BackendClient` sends JSON payloads using Python's standard library `urllib.request`:

- `POST /api/v1/sandbox/results` — full execution report (`run_id`, `exit_code`, `timed_out`, `cleanup_ok`, `summary`, `events`).
- `POST /api/v1/sandbox/events` — batch of behavioral events:

```json
{
  "event_type": "credential_access",
  "file": ".env",
  "process": "node",
  "timestamp": "2026-12-24T10:00:00Z",
  "severity": "high"
}
```

## Testing

Run the full test suite:

```powershell
python -m unittest discover -s sandbox/tests -v
```

- `test_monitors.py` and `test_execution_and_runner.py` run in pure Python using controlled `strace` / `docker diff` fixtures and a mocked `command_runner`.
- `test_docker_security.py` runs live container isolation tests (`id -u == 10001`, blocked outbound fetch, container cleanup) and **automatically skips** when Docker is not installed.

## Known Limitations

- **Docker required for live execution:** On hosts without Docker installed/running, live container execution and `test_docker_security.py` cannot run.
- **Ptrace/strace overhead & evasion:** `strace` operates in user space; kernel-level eBPF (`Tracee` / `Falco`) or gVisor (`--runtime=runsc`) is recommended for production Linux deployments.
- **Offline default:** With `network_mode="none"`, `npm install` requires either `--offline` with pre-fetched tarballs/cache or a dedicated isolated proxy sidecar if registry fetches are needed.
- **Live FastAPI server:** `BackendClient` is implemented and tested against unreachable-server error handling; end-to-end integration against the FastAPI backend requires the backend service to be running.
