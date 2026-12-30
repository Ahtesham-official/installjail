"""Orchestrates package hashing, isolated execution, honeytokens, and telemetry delivery."""

from __future__ import annotations

import json
import tempfile
from pathlib import Path
from typing import Any

from sandbox.backend_client import BackendClient
from sandbox.executor.cleanup import SandboxCleaner
from sandbox.executor.launch import CommandResult, SandboxJob, SandboxLauncher
from sandbox.monitoring import utc_now_iso
from sandbox.monitoring.filesystem_monitor import FileSystemMonitor
from sandbox.monitoring.log_processor import LogProcessor
from sandbox.monitoring.network_monitor import NetworkMonitor
from sandbox.monitoring.process_monitor import ProcessMonitor


def build_synthetic_honeytokens(job_id: str) -> tuple[dict[str, str], dict[str, str]]:
    """Generate clearly synthetic canary env vars and dummy credential files for a job."""
    short = job_id[:8]
    env_tokens = {
        "AWS_ACCESS_KEY_ID": f"AKIAINSTALLJAIL{short.upper()}",
        "AWS_SECRET_ACCESS_KEY": f"installjail-synthetic-aws-secret-{short}",
        "GITHUB_TOKEN": f"ghp_installjailSyntheticToken{short}",
        "NPM_TOKEN": f"npm_installjailSyntheticToken{short}",
        "AZURE_STORAGE_CONNECTION_STRING": (
            f"DefaultEndpointsProtocol=https;AccountName=installjail{short};"
            f"AccountKey=syntheticKey{short}=="
        ),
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
        "/home/sandbox/.ssh/id_rsa": (
            "-----BEGIN OPENSSH PRIVATE KEY-----\n"
            f"INSTALLJAIL-SYNTHETIC-SSH-KEY-{short}\n"
            "-----END OPENSSH PRIVATE KEY-----\n"
        ),
    }
    return env_tokens, file_contents


class PackageExecutor:
    """Executes an untrusted package inside a disposable container and ships JSON telemetry."""

    def __init__(
        self,
        launcher: SandboxLauncher | None = None,
        cleaner: SandboxCleaner | None = None,
        logs_dir: str | Path = "sandbox/logs",
        backend_client: BackendClient | None = None,
    ) -> None:
        self.launcher = launcher or SandboxLauncher()
        self.cleaner = cleaner or SandboxCleaner(command_runner=self.launcher._run)
        self.logs_dir = Path(logs_dir)
        self.backend_client = backend_client

    def execute_package(
        self,
        package_path: str | Path,
        *,
        install_command: list[str] | None = None,
        job_id: str | None = None,
    ) -> dict[str, Any]:
        """Run package installation inside a disposable sandbox and return the JSON report."""
        job: SandboxJob = self.launcher.create_job(package_path, job_id=job_id)
        started_at = utc_now_iso()
        env_tokens, token_files = build_synthetic_honeytokens(job.job_id)

        process_monitor = ProcessMonitor()
        network_monitor = NetworkMonitor()
        fs_monitor = FileSystemMonitor(honeytoken_paths=set(token_files.keys()))
        log_processor = LogProcessor()

        container_id: str | None = None
        cleanup_info: dict[str, Any] = {"ok": False, "container_removed": False, "verified_gone": False}
        exec_result = CommandResult(returncode=-1, stdout="", stderr="", timed_out=False)
        strace_lines: list[str] = []
        diff_lines: list[str] = []
        error_message: str | None = None

        cmd = install_command or self._default_install_command(Path(job.package_path))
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
            job.status = "launching"
            container_id = self.launcher.launch_container(
                container_name=f"installjail-{job.job_id}",
                env_vars=env_tokens,
                job_id=job.job_id,
            )
            job.container_id = container_id
            job.status = "running"

            self._seed_honeytoken_files(container_id, token_files)
            target_dest = (
                "/sandbox/work/package.tgz"
                if Path(job.package_path).is_file()
                else "/sandbox/work/pkg"
            )
            self.launcher.copy_to_container(container_id, job.package_path, target_dest)

            exec_result = self.launcher.exec_command(container_id, strace_cmd)
            diff_lines = self.launcher.diff_container(container_id)
            strace_lines = self._extract_strace_log(container_id)
            job.status = "completed"
        except Exception as exc:  # noqa: BLE001
            error_message = str(exc)
            job.status = "failed"
        finally:
            if container_id is not None:
                cleanup_info = self.cleaner.cleanup_job(container_id, verify=True)

        raw_events: list[dict[str, Any]] = []
        raw_events.append(
            process_monitor.log_command_execution(
                " ".join(cmd),
                exec_result.returncode,
                timed_out=exec_result.timed_out,
                timestamp=started_at,
            )
        )
        raw_events.extend(process_monitor.parse_strace_lines(strace_lines))
        raw_events.extend(network_monitor.parse_strace_lines(strace_lines))
        raw_events.extend(fs_monitor.parse_strace_lines(strace_lines))
        raw_events.extend(fs_monitor.parse_docker_diff(diff_lines))

        combined_output = "\n".join([exec_result.stdout, exec_result.stderr, *strace_lines])
        raw_events.extend(network_monitor.scan_for_honeytokens(combined_output, env_tokens))

        processed = log_processor.process(raw_events)
        report = self._build_report(
            job=job,
            started_at=started_at,
            exec_result=exec_result,
            cleanup_info=cleanup_info,
            error_message=error_message,
            processed=processed,
        )
        self._write_log(job.job_id, report)

        if self.backend_client is not None:
            report["backend_delivery"] = {
                "results": self.backend_client.send_execution_report(report),
                "events": self.backend_client.send_events(processed["events"]),
            }

        return report

    @staticmethod
    def _default_install_command(pkg_path: Path) -> list[str]:
        if pkg_path.is_file():
            return [
                "npm",
                "install",
                "--prefix",
                "/sandbox/work/pkg",
                "/sandbox/work/package.tgz",
                "--offline",
                "--ignore-scripts=false",
            ]
        return [
            "npm",
            "install",
            "--prefix",
            "/sandbox/work/pkg",
            "--offline",
            "--ignore-scripts=false",
        ]

    def _seed_honeytoken_files(self, container_id: str, token_files: dict[str, str]) -> None:
        self.launcher.exec_command(
            container_id,
            ["mkdir", "-p", "/home/sandbox/.aws", "/home/sandbox/.ssh"],
            timeout_seconds=10,
        )
        with tempfile.TemporaryDirectory() as tmp_dir:
            for container_path, content in token_files.items():
                local_file = Path(tmp_dir) / Path(container_path).name
                local_file.write_text(content, encoding="utf-8")
                self.launcher.copy_to_container(container_id, str(local_file), container_path)

    def _extract_strace_log(self, container_id: str) -> list[str]:
        with tempfile.TemporaryDirectory() as tmp_dir:
            local_log = Path(tmp_dir) / "strace.log"
            try:
                self.launcher.copy_from_container(
                    container_id, "/sandbox/telemetry/strace.log", str(local_log)
                )
            except RuntimeError:
                return []
            if not local_log.exists():
                return []
            return local_log.read_text(encoding="utf-8", errors="replace").splitlines()

    def _write_log(self, job_id: str, report: dict[str, Any]) -> Path:
        self.logs_dir.mkdir(parents=True, exist_ok=True)
        out_path = self.logs_dir / f"{job_id}.json"
        out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
        return out_path

    def _build_report(
        self,
        *,
        job: SandboxJob,
        started_at: str,
        exec_result: CommandResult,
        cleanup_info: dict[str, Any],
        error_message: str | None,
        processed: dict[str, Any],
    ) -> dict[str, Any]:
        return {
            "job_id": job.job_id,
            "run_id": job.job_id,
            "package_path": job.package_path,
            "package_hash": job.package_hash,
            "azure_vm_id": self.launcher.config.azure_vm_id,
            "azure_region": self.launcher.config.azure_region,
            "started_at": started_at,
            "completed_at": utc_now_iso(),
            "exit_code": exec_result.returncode,
            "timed_out": exec_result.timed_out,
            "cleanup_ok": cleanup_info.get("ok", False),
            "cleanup": cleanup_info,
            "error": error_message,
            "summary": processed["summary"],
            "suspicious_patterns": processed["suspicious_patterns"],
            "events": processed["events"],
        }
