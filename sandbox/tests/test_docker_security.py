"""Live Docker security tests (skipped automatically when Docker daemon is unavailable)."""

import shutil
import subprocess
import unittest

from sandbox.executor.cleanup import SandboxCleaner
from sandbox.executor.launch import SandboxConfig, SandboxLauncher


def _docker_daemon_ready() -> bool:
    if shutil.which("docker") is None:
        return False
    try:
        res = subprocess.run(
            ["docker", "info"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        return res.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


DOCKER_READY = _docker_daemon_ready()


@unittest.skipUnless(DOCKER_READY, "Docker daemon is not running on this host")
class TestLiveDockerSecurity(unittest.TestCase):
    def setUp(self) -> None:
        self.launcher = SandboxLauncher(SandboxConfig())
        self.cleaner = SandboxCleaner()
        self.container_id: str | None = None

    def tearDown(self) -> None:
        if self.container_id:
            self.cleaner.remove_container(self.container_id)

    def test_container_isolation_non_root_network_readonly_and_cleanup(self) -> None:
        self.container_id = self.launcher.launch_container()

        uid_res = self.launcher.exec_command(self.container_id, ["id", "-u"])
        self.assertEqual(uid_res.returncode, 0)
        self.assertEqual(uid_res.stdout.strip(), "10001")

        ro_res = self.launcher.exec_command(self.container_id, ["sh", "-c", "touch /etc/evil 2>&1"])
        self.assertNotEqual(ro_res.returncode, 0)

        net_res = self.launcher.exec_command(
            self.container_id,
            [
                "node",
                "-e",
                "fetch('https://example.com').then(() => process.exit(0)).catch(() => process.exit(42))",
            ],
            timeout_seconds=10,
        )
        self.assertEqual(net_res.returncode, 42)

        cleanup_info = self.cleaner.cleanup_job(self.container_id, verify=True)
        self.assertTrue(cleanup_info["ok"])
        self.container_id = None


if __name__ == "__main__":
    unittest.main()
