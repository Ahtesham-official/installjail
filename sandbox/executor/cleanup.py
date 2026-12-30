"""Container destruction and Azure host resource cleanup utilities."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

from sandbox.executor.launch import CommandRunner, _default_command_runner


class SandboxCleaner:
    """Forcefully removes disposable containers and reclaims temporary host resources."""

    def __init__(self, command_runner: CommandRunner | None = None) -> None:
        self._run = command_runner or _default_command_runner

    def remove_container(self, container_id: str) -> bool:
        """Forcefully stop and remove a disposable container."""
        result = self._run(["docker", "rm", "-f", container_id], 30)
        return result.returncode == 0

    def verify_removed(self, container_id: str) -> bool:
        """Verify the container no longer exists in Docker."""
        result = self._run(["docker", "inspect", container_id], 15)
        return result.returncode != 0

    def cleanup_job(
        self,
        container_id: str | None,
        *,
        temp_paths: list[Path] | None = None,
        verify: bool = True,
    ) -> dict[str, Any]:
        """Destroy the container, remove temporary host staging paths, and verify cleanup."""
        container_removed = True
        verified_gone = True
        if container_id:
            container_removed = self.remove_container(container_id)
            verified_gone = self.verify_removed(container_id) if verify else container_removed

        temp_cleaned = True
        for path in temp_paths or []:
            try:
                if path.is_dir():
                    shutil.rmtree(path, ignore_errors=False)
                elif path.exists():
                    path.unlink()
            except OSError:
                temp_cleaned = False

        return {
            "container_removed": container_removed,
            "verified_gone": verified_gone,
            "temp_cleaned": temp_cleaned,
            "ok": container_removed and verified_gone and temp_cleaned,
        }

    def prune_stale_containers(self, label: str = "installjail.managed=true") -> int:
        """Remove any leftover InstallJail-managed containers on the host VM."""
        list_result = self._run(
            ["docker", "ps", "-aq", "--filter", f"label={label}"],
            30,
        )
        if list_result.returncode != 0:
            return 0
        ids = [line.strip() for line in list_result.stdout.splitlines() if line.strip()]
        removed = 0
        for cid in ids:
            if self.remove_container(cid):
                removed += 1
        return removed
