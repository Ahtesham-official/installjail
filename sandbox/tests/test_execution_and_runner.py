"""Unit tests for ExecutionManager, PackageRunner, and BackendClient."""

import json
import tempfile
import unittest
from pathlib import Path

from sandbox.backend_client import BackendClient
from sandbox.runner.execution_manager import CommandResult, ExecutionManager, SandboxConfig
from sandbox.runner.package_runner import PackageRunner


class TestExecutionAndRunner(unittest.TestCase):
    def test_hardened_docker_create_flags(self) -> None:
        manager = ExecutionManager(SandboxConfig())
        args = manager.build_create_args("installjail-test", env_vars={"NPM_TOKEN": "fake"})

        self.assertIn("--network", args)
        self.assertEqual(args[args.index("--network") + 1], "none")
        self.assertIn("--cap-drop=ALL", args)
        self.assertIn("--security-opt=no-new-privileges:true", args)
        self.assertIn("--read-only", args)
        self.assertEqual(args[args.index("--user") + 1], "10001:10001")
        self.assertEqual(args[args.index("--pids-limit") + 1], "64")
        self.assertFalse(any("docker.sock" in item for item in args))

    def test_package_runner_cleans_up_after_failed_execution(self) -> None:
        recorded_commands: list[list[str]] = []

        def fake_runner(args: list[str], timeout: int | None) -> CommandResult:
            recorded_commands.append(args)
            if args[:2] == ["docker", "create"]:
                return CommandResult(0, "container-123\n", "")
            if args[:2] == ["docker", "exec"] and "strace" in args:
                return CommandResult(1, "", "simulated install failure", timed_out=False)
            if args[:2] == ["docker", "cp"] and "strace.log" in args[2]:
                return CommandResult(1, "", "no strace log")
            return CommandResult(0, "", "")

        with tempfile.TemporaryDirectory() as tmp_dir:
            pkg_dir = Path(tmp_dir) / "sample-pkg"
            pkg_dir.mkdir()
            (pkg_dir / "package.json").write_text('{"name":"sample","version":"1.0.0"}', encoding="utf-8")
            logs_dir = Path(tmp_dir) / "logs"

            manager = ExecutionManager(command_runner=fake_runner)
            runner = PackageRunner(execution_manager=manager, logs_dir=logs_dir)
            report = runner.run_package(pkg_dir)

            self.assertTrue(report["cleanup_ok"])
            self.assertEqual(report["exit_code"], 1)
            self.assertTrue(any(cmd[:3] == ["docker", "rm", "-f"] for cmd in recorded_commands))

            log_file = logs_dir / f"{report['run_id']}.json"
            self.assertTrue(log_file.exists())
            parsed = json.loads(log_file.read_text(encoding="utf-8"))
            self.assertEqual(parsed["run_id"], report["run_id"])

    def test_backend_client_handles_unreachable_server(self) -> None:
        client = BackendClient("http://127.0.0.1:1", timeout_seconds=1)
        result = client.send_events([{"event_type": "test", "process": "node", "severity": "info", "timestamp": "2026-12-26T00:00:00Z"}])
        self.assertFalse(result["ok"])
        self.assertIsNotNone(result["error"])


if __name__ == "__main__":
    unittest.main()
