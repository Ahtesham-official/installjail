# InstallJail Cloud Sandbox & Behavioral Monitoring

Isolated Ubuntu/Docker execution environment and behavioral telemetry pipeline for analyzing untrusted npm packages on Azure Ubuntu VMs without executing them on the host.

## Architecture

```text
sandbox/
├── docker/
│   ├── Dockerfile             # Ubuntu 24.04 + Node.js + npm + strace + non-root user (10001)
│   └── docker-compose.yml     # Hardened runtime defaults (network_mode: none, cap_drop: ALL, Azure limits)
├── images/
│   ├── README.md              # Rootfs image documentation
│   └── build_ext4.sh          # Builds node-sandbox.ext4 rootfs on Azure Ubuntu hosts
├── executor/
│   ├── launch.py              # Package SHA-256 hashing, job creation, hardened Docker launcher
│   ├── execute_package.py     # Honeytoken planting, strace-wrapped execution, telemetry pipeline
│   └── cleanup.py             # Container destruction, verification, stale container pruning
├── monitoring/
│   ├── process_monitor.py     # Parses strace execve/clone + command logs, flags suspicious tools
│   ├── network_monitor.py     # Parses strace connect() attempts & honeytoken exfiltration
│   ├── filesystem_monitor.py  # Parses strace openat/rename/unlink + docker diff
│   └── log_processor.py       # JSON normalization, timestamps, multi-event pattern correlation
├── backend_client.py          # Stdlib HTTP client with retry for FastAPI backend delivery
├── logs/                      # Timestamped JSON execution reports (<job_id>.json)
└── tests/                     # Unit tests + security verification tests + live Docker tests
```

## Security & Azure Resource Limits

Every container created by `SandboxLauncher` or `docker-compose.yml` enforces:

| Setting | Value | Purpose |
| :--- | :--- | :--- |
| `--user` | `10001:10001` | Runs as unprivileged `sandbox` user; never root. |
| `--network` | `none` | Disables all outbound/inbound networking by default. |
| `--cap-drop` | `ALL` | Drops all Linux kernel capabilities. |
| `--security-opt` | `no-new-privileges:true` | Blocks setuid/setgid privilege escalation. |
| `--read-only` | `true` | Prevents writes to system binaries and `/etc`. |
| `--tmpfs` | `/tmp`, `/sandbox/work`, `/sandbox/telemetry`, `/home/sandbox` | Bounded ephemeral writable space (`nosuid,nodev`). |
| `--cpus` / `--memory` / `--memory-swap` | `1.0` / `512m` / `512m` | Enforces Azure VM CPU/memory quotas and disables swap. |
| `--pids-limit` / `--ulimit` | `64` / `nofile=1024`, `fsize=64MB` | Prevents fork bombs, FD exhaustion, and disk fill. |
| Host mounts | None (validated) | Rejects `/var/run/docker.sock`, `/etc`, `/root`, `/proc`, `/sys`. |

## Setup & Usage

Build the sandbox image:

```powershell
docker build -t installjail-sandbox:latest -f sandbox/docker/Dockerfile sandbox/docker
```

On an Azure Ubuntu VM, build `sandbox/images/node-sandbox.ext4`:

```bash
bash sandbox/images/build_ext4.sh
```

Run a package analysis from Python:

```python
from sandbox.backend_client import BackendClient
from sandbox.executor.execute_package import PackageExecutor

client = BackendClient("http://127.0.0.1:8000")
executor = PackageExecutor(logs_dir="sandbox/logs", backend_client=client)
report = executor.execute_package("path/to/untrusted-npm-package")
print(report["summary"], report["suspicious_patterns"])
```

## FastAPI Backend Integration

`BackendClient` sends JSON payloads using Python's standard library `urllib.request`:

- `POST /api/v1/sandbox/results` — full execution report (`job_id`, `package_hash`, `exit_code`, `timed_out`, `cleanup_ok`, `summary`, `suspicious_patterns`, `events`).
- `POST /api/v1/sandbox/events` — behavioral monitoring events matching:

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
