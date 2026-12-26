"""Orchestrates isolated npm package execution, honeytokens, and behavioral logging."""

from __future__ import annotations

import json
import tempfile
import uuid
from pathlib import Path
from typing import Any

from sandbox.backend_client import BackendClient
from sandbox.monitoring import utc_now_iso
from sandbox.monitoring.file_monitor import FileMonitor
from sandbox.monitoring.network_monitor import NetworkMonitor
from sandbox.monitoring.process_monitor import ProcessMonitor
from sandbox.runner.execution_manager import CommandResult, ExecutionManager


def build_synthetic_honeytokens(run_id: str) -> tuple[dict[str, str], dict[str, str]]:
    """Generate clearly synthetic canary env vars and file contents for a run."""
    short = run_id[:8]
    env_tokens = {
        "AWS_ACCESS_KEY_ID": f"AKIAINSTALLJAIL{short.upper()}",
        "AWS_SECRET_ACCESS_KEY": f"installjail-synthetic-aws-secret-{short}",
        "GITHUB_TOKEN": f"ghp_installjailSyntheticToken{short}",
        "NPM_TOKEN": f"npm_installjailSyntheticToken{short}",
    }
    file_contents = {
        "/home/sandbox/.env": (
            f"AWS_ACCESS_KEY_ID={env_tokens['AWS_ACCESS_KEY_ID']}\n"
            f"GITHUB_TOKEN={env_tokens['GITHUB_TOKEN']}\n"
        ),
        "/home/sandbox/.npmrc": f"//registry.npmjs.org/:_authToken={env_tokens['NPM_TOKEN']}\n",
        "/home/sandbox/.aws/credentials": (
            "[default]\n"
            f"aws_access_key_id = {env_tokens['AWS_ACCESS_KEY_ID']}\n"
            f"aws_secret_access_key = {env_tokens['AWS_SECRET_ACCESS_KEY']}\n"
        ),
    }
    return env_tokens, file_contents


class PackageRunner:
    """Runs an untrusted npm package inside an isolated container and collects JSON telemetry."""

    def __init__(
        self,
        execution_manager: ExecutionManager | None = None,
        logs_dir: str | Path = "sandbox/logs",
        backend_client: BackendClient | None = None,
    ) -> None:
        self.execution_manager = execution_manager or ExecutionManager()
        self.logs_dir = Path(logs_dir)
        self.backend_client = backend_client

    def run_package(
        self,
        package_path: str | Path,
        *,
        install_command: list[str] | None = None,
    ) -> dict[str, Any]:
        """Execute package installation inside a disposable container and return the JSON report."""
        pkg_path = Path(package_path).resolve()
        if not pkg_path.exists():
            raise FileNotFoundError(f"Package path does not exist: {pkg_path}")

        run_id = uuid.uuid4().hex[:12]
        started_at = utc_now_iso()
        env_tokens, token_files = build_synthetic_honeytokens(run_id)

        process_monitor = ProcessMonitor()
        network_monitor = NetworkMonitor()
        file_monitor = FileMonitor(honeytoken_paths=set(token_files.keys()))

        container_id: str | None = None
        cleanup_ok = False
        exec_result = CommandResult(returncode=-1, stdout="", stderr="", timed_out=False)
        strace_lines: list[str] = []
        diff_lines: list[str] = []
        error_message: str | None = None

        cmd = install_command or [
            "npm",
            "install",
            "--prefix",
            "/sandbox/work/pkg",
            "--offline",
            "--ignore-scripts=false",
        ]
        strace_cmd = [
            "strace",
            "-f",
            "-tt",
            "-e",
            "trace=process,file,network",
            "-o",
            "/sandbox/telemetry/strace.log",
            *cmd,
        ]

        try:
            container_id = self.execution_manager.create_container(
                container_name=f"installjail-{run_id}",
                env_vars=env_tokens,
            )
            self.execution_manager.start_container(container_id)
            self._seed_honeytoken_files(container_id, token_files)
            self.execution_manager.copy_to_container(container_id, str(pkg_path), "/sandbox/work/pkg")

            exec_result = self.execution_manager.exec_command(container_id, strace_cmd)
            diff_lines = self.execution_manager.diff_container(container_id)
            strace_lines = self._extract_strace_log(container_id)
        except Exception as exc:  # noqa: BLE001
            error_message = str(exc)
        finally:
            if container_id is not None:
                cleanup_ok = self.execution_manager.remove_container(container_id)

        events: list[dict[str, Any]] = []
        events.append(
            process_monitor.log_command_execution(
                " ".join(cmd),
                exec_result.returncode,
                timed_out=exec_result.timed_out,
                timestamp=started_at,
            )
        )
        events.extend(process_monitor.parse_strace_lines(strace_lines))
        events.extend(network_monitor.parse_strace_lines(strace_lines))
        events.extend(file_monitor.parse_strace_lines(strace_lines))
        events.extend(file_monitor.parse_docker_diff(diff_lines))

        combined_output = "\n".join([exec_result.stdout, exec_result.stderr, *strace_lines])
        events.extend(network_monitor.scan_for_honeytokens(combined_output, env_tokens))

        report = self._build_report(
            run_id=run_id,
            package_path=str(pkg_path),
            started_at=started_at,
            exec_result=exec_result,
            cleanup_ok=cleanup_ok,
            error_message=error_message,
            events=events,
        )
        self._write_log(run_id, report)

        if self.backend_client is not None:
            report["backend_delivery"] = self.backend_client.send_execution_report(report)

        return report

    def _seed_honeytoken_files(self, container_id: str, token_files: dict[str, str]) -> None:
        self.execution_manager.exec_command(
            container_id,
            ["mkdir", "-p", "/home/sandbox/.aws"],
            timeout_seconds=10,
        )
        with tempfile.TemporaryDirectory() as tmp_dir:
            for container_path, content in token_files.items():
                local_file = Path(tmp_dir) / Path(container_path).name
                local_file.write_text(content, encoding="utf-8")
                self.execution_manager.copy_to_container(container_id, str(local_file), container_path)

    def _extract_strace_log(self, container_id: str) -> list[str]:
        with tempfile.TemporaryDirectory() as tmp_dir:
            local_log = Path(tmp_dir) / "strace.log"
            try:
                self.execution_manager.copy_from_container(
                    container_id, "/sandbox/telemetry/strace.log", str(local_log)
                )
            except RuntimeError:
                return []
            if not local_log.exists():
                return []
            return local_log.read_text(encoding="utf-8", errors="replace").splitlines()

    def _write_log(self, run_id: str, report: dict[str, Any]) -> Path:
        self.logs_dir.mkdir(parents=True, exist_ok=True)
        out_path = self.logs_dir / f"{run_id}.json"
        out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
        return out_path

    @staticmethod
    def _build_report(
        *,
        run_id: str,
        package_path: str,
        started_at: str,
        exec_result: CommandResult,
        cleanup_ok: bool,
        error_message: str | None,
        events: list[dict[str, Any]],
    ) -> dict[str, Any]:
        severity_rank = {"info": 0, "low": 1, "medium": 2, "high": 3, "critical": 4}
        highest = "info"
        suspicious_count = 0
        for ev in events:
            sev = ev.get("severity", "info")
            if severity_rank.get(sev, 0) > severity_rank.get(highest, 0):
                highest = sev
            if sev in {"high", "critical"}:
                suspicious_count += 1

        return {
            "run_id": run_id,
            "package_path": package_path,
            "started_at": started_at,
            "completed_at": utc_now_iso(),
            "exit_code": exec_result.returncode,
            "timed_out": exec_result.timed_out,
            "cleanup_ok": cleanup_ok,
            "error": error_message,
            "summary": {
                "total_events": len(events),
                "suspicious_events": suspicious_count,
                "highest_severity": highest,
            },
            "events": events,
        }
