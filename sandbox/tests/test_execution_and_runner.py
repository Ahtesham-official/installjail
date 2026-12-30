"""Unit and security-policy tests for SandboxLauncher, PackageExecutor, SandboxCleaner, and BackendClient."""

import json
import tempfile
import unittest
from pathlib import Path

from sandbox.backend_client import BackendClient
from sandbox.executor.cleanup import SandboxCleaner
from sandbox.executor.execute_package import PackageExecutor
from sandbox.executor.launch import (
    AzureLimits,
    CommandResult,
    SandboxConfig,
    SandboxLauncher,
    compute_package_hash,
    validate_no_sensitive_mounts,
)


class TestExecutionAndSecurity(unittest.TestCase):
    def test_hardened_docker_flags_and_azure_limits(self) -> None:
        limits = AzureLimits(cpus="1.0", memory="512m", memory_swap="512m", pids_limit=64)
        launcher = SandboxLauncher(SandboxConfig(limits=limits))
        args = launcher.build_create_args("installjail-test", env_vars={"NPM_TOKEN": "fake"}, job_id="job123")

        self.assertIn("--network", args)
        self.assertEqual(args[args.index("--network") + 1], "none")
        self.assertIn("--cap-drop=ALL", args)
        self.assertIn("--security-opt=no-new-privileges:true", args)
        self.assertIn("--read-only", args)
        self.assertEqual(args[args.index("--user") + 1], "10001:10001")
        self.assertEqual(args[args.index("--cpus") + 1], "1.0")
        self.assertEqual(args[args.index("--memory") + 1], "512m")
        self.assertEqual(args[args.index("--memory-swap") + 1], "512m")
        self.assertEqual(args[args.index("--pids-limit") + 1], "64")
        self.assertIn("nofile=1024:1024", args)
        self.assertIn("installjail.job_id=job123", args)
        self.assertFalse(any("docker.sock" in item for item in args))

    def test_rejects_sensitive_host_directory_mounts(self) -> None:
        with self.assertRaises(ValueError):
            validate_no_sensitive_mounts(["docker", "create", "-v", "/var/run/docker.sock:/var/run/docker.sock"])
        with self.assertRaises(ValueError):
            validate_no_sensitive_mounts(["docker", "create", "-v", "/etc:/host_etc"])

    def test_package_hash_and_job_creation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            pkg_dir = Path(tmp_dir) / "pkg"
            pkg_dir.mkdir()
            (pkg_dir / "package.json").write_text('{"name":"demo","version":"1.0.0"}', encoding="utf-8")

            launcher = SandboxLauncher()
            job = launcher.create_job(pkg_dir, job_id="abc123")
            self.assertEqual(job.job_id, "abc123")
            self.assertEqual(len(job.package_hash), 64)
            self.assertEqual(job.package_hash, compute_package_hash(pkg_dir))

    def test_package_executor_cleans_up_and_logs_even_on_failure(self) -> None:
        recorded_commands: list[list[str]] = []

        def fake_runner(args: list[str], timeout: int | None) -> CommandResult:
            recorded_commands.append(args)
            if args[:2] == ["docker", "create"]:
                return CommandResult(0, "container-123\n", "")
            if args[:2] == ["docker", "exec"] and "strace" in args:
                return CommandResult(1, "", "simulated install failure", timed_out=False)
            if args[:2] == ["docker", "cp"] and "strace.log" in args[2]:
                return CommandResult(1, "", "no strace log")
            if args[:2] == ["docker", "inspect"]:
                return CommandResult(1, "", "Error: No such object: container-123")
            return CommandResult(0, "", "")

        with tempfile.TemporaryDirectory() as tmp_dir:
            pkg_dir = Path(tmp_dir) / "sample-pkg"
            pkg_dir.mkdir()
            (pkg_dir / "package.json").write_text('{"name":"sample","version":"1.0.0"}', encoding="utf-8")
            logs_dir = Path(tmp_dir) / "logs"

            launcher = SandboxLauncher(command_runner=fake_runner)
            cleaner = SandboxCleaner(command_runner=fake_runner)
            executor = PackageExecutor(launcher=launcher, cleaner=cleaner, logs_dir=logs_dir)
            report = executor.execute_package(pkg_dir, job_id="job-fail-1")

            self.assertTrue(report["cleanup_ok"])
            self.assertTrue(report["cleanup"]["verified_gone"])
            self.assertEqual(report["exit_code"], 1)
            self.assertEqual(len(report["package_hash"]), 64)
            self.assertTrue(any(cmd[:3] == ["docker", "rm", "-f"] for cmd in recorded_commands))

            log_file = logs_dir / "job-fail-1.json"
            self.assertTrue(log_file.exists())
            parsed = json.loads(log_file.read_text(encoding="utf-8"))
            self.assertEqual(parsed["job_id"], "job-fail-1")

    def test_cleaner_prunes_stale_containers(self) -> None:
        removed: list[str] = []

        def fake_runner(args: list[str], timeout: int | None) -> CommandResult:
            if args[:2] == ["docker", "ps"]:
                return CommandResult(0, "cid-1\ncid-2\n", "")
            if args[:3] == ["docker", "rm", "-f"]:
                removed.append(args[3])
                return CommandResult(0, "", "")
            return CommandResult(0, "", "")

        cleaner = SandboxCleaner(command_runner=fake_runner)
        count = cleaner.prune_stale_containers()
        self.assertEqual(count, 2)
        self.assertEqual(removed, ["cid-1", "cid-2"])

    def test_backend_client_handles_unreachable_server(self) -> None:
        client = BackendClient("http://127.0.0.1:1", timeout_seconds=1, max_retries=0)
        result = client.send_events(
            [
                {
                    "event_type": "credential_access",
                    "file": ".env",
                    "process": "node",
                    "timestamp": "2026-12-24T10:00:00Z",
                    "severity": "high",
                }
            ]
        )
        self.assertFalse(result["ok"])
        self.assertIsNotNone(result["error"])


if __name__ == "__main__":
    unittest.main()
