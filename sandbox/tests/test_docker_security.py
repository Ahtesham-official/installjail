"""Live Docker security tests (skipped automatically when Docker is unavailable)."""

import shutil
import unittest

from sandbox.runner.execution_manager import ExecutionManager, SandboxConfig

DOCKER_AVAILABLE = shutil.which("docker") is not None


@unittest.skipUnless(DOCKER_AVAILABLE, "Docker CLI is not installed on this host")
class TestLiveDockerSecurity(unittest.TestCase):
    def setUp(self) -> None:
        self.manager = ExecutionManager(SandboxConfig())
        self.container_id: str | None = None

    def tearDown(self) -> None:
        if self.container_id:
            self.manager.remove_container(self.container_id)

    def test_container_runs_as_non_root_and_blocks_network(self) -> None:
        self.container_id = self.manager.create_container()
        self.manager.start_container(self.container_id)

        uid_res = self.manager.exec_command(self.container_id, ["id", "-u"])
        self.assertEqual(uid_res.returncode, 0)
        self.assertEqual(uid_res.stdout.strip(), "10001")

        net_res = self.manager.exec_command(
            self.container_id,
            ["node", "-e", "fetch('https://example.com').then(() => process.exit(0)).catch(() => process.exit(42))"],
            timeout_seconds=10,
        )
        self.assertEqual(net_res.returncode, 42)

        cleanup_ok = self.manager.remove_container(self.container_id)
        self.assertTrue(cleanup_ok)
        self.container_id = None


if __name__ == "__main__":
    unittest.main()
