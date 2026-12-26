"""Docker container lifecycle manager with strict security defaults."""

from __future__ import annotations

import subprocess
import uuid
from dataclasses import dataclass
from typing import Callable


@dataclass(frozen=True)
class SandboxConfig:
    """Immutable security and resource configuration for a sandbox container."""

    image: str = "installjail-sandbox:latest"
    user: str = "10001:10001"
    network_mode: str = "none"
    cpus: str = "1.0"
    memory: str = "512m"
    pids_limit: int = 64
    timeout_seconds: int = 60
    read_only: bool = True
    runtime: str | None = None


@dataclass
class CommandResult:
    """Result of a subprocess or container exec invocation."""

    returncode: int
    stdout: str
    stderr: str
    timed_out: bool = False


CommandRunner = Callable[[list[str], int | None], CommandResult]


def _default_command_runner(args: list[str], timeout: int | None) -> CommandResult:
    try:
        completed = subprocess.run(
            args,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        return CommandResult(
            returncode=completed.returncode,
            stdout=completed.stdout,
            stderr=completed.stderr,
            timed_out=False,
        )
    except subprocess.TimeoutExpired as exc:
        return CommandResult(
            returncode=124,
            stdout=exc.stdout.decode() if isinstance(exc.stdout, bytes) else (exc.stdout or ""),
            stderr=exc.stderr.decode() if isinstance(exc.stderr, bytes) else (exc.stderr or ""),
            timed_out=True,
        )


class ExecutionManager:
    """Manages disposable, hardened Docker containers for package analysis."""

    def __init__(
        self,
        config: SandboxConfig | None = None,
        command_runner: CommandRunner | None = None,
    ) -> None:
        self.config = config or SandboxConfig()
        self._run = command_runner or _default_command_runner

    def build_create_args(
        self,
        container_name: str,
        env_vars: dict[str, str] | None = None,
    ) -> list[str]:
        """Construct hardened `docker create` arguments without weakening isolation."""
        args = [
            "docker",
            "create",
            "--name",
            container_name,
            "--user",
            self.config.user,
            "--network",
            self.config.network_mode,
            "--cap-drop=ALL",
            "--security-opt=no-new-privileges:true",
            "--cpus",
            self.config.cpus,
            "--memory",
            self.config.memory,
            "--pids-limit",
            str(self.config.pids_limit),
        ]

        if self.config.read_only:
            args.append("--read-only")

        for tmpfs_spec in (
            "/tmp:rw,noexec,nosuid,nodev,size=64m",
            "/sandbox/work:rw,nosuid,nodev,size=128m",
            "/sandbox/telemetry:rw,noexec,nosuid,nodev,size=32m",
            "/home/sandbox:rw,nosuid,nodev,size=64m",
        ):
            args.extend(["--tmpfs", tmpfs_spec])

        if self.config.runtime:
            args.extend(["--runtime", self.config.runtime])

        for key, value in (env_vars or {}).items():
            args.extend(["-e", f"{key}={value}"])

        args.append(self.config.image)
        return args

    def create_container(
        self,
        *,
        container_name: str | None = None,
        env_vars: dict[str, str] | None = None,
    ) -> str:
        """Create a stopped sandbox container and return its name/ID."""
        name = container_name or f"installjail-{uuid.uuid4().hex[:12]}"
        args = self.build_create_args(name, env_vars=env_vars)
        result = self._run(args, 30)
        if result.returncode != 0:
            raise RuntimeError(f"Failed to create container '{name}': {result.stderr.strip()}")
        return result.stdout.strip() or name

    def start_container(self, container_id: str) -> None:
        """Start an existing sandbox container."""
        result = self._run(["docker", "start", container_id], 30)
        if result.returncode != 0:
            raise RuntimeError(f"Failed to start container '{container_id}': {result.stderr.strip()}")

    def exec_command(
        self,
        container_id: str,
        command: list[str],
        *,
        timeout_seconds: int | None = None,
    ) -> CommandResult:
        """Execute a command inside the running container with timeout enforcement."""
        timeout = timeout_seconds if timeout_seconds is not None else self.config.timeout_seconds
        args = ["docker", "exec", container_id, *command]
        return self._run(args, timeout)

    def copy_to_container(self, container_id: str, local_path: str, container_path: str) -> None:
        """Copy a local file or directory into the sandbox container."""
        result = self._run(["docker", "cp", local_path, f"{container_id}:{container_path}"], 30)
        if result.returncode != 0:
            raise RuntimeError(
                f"Failed to copy '{local_path}' to '{container_id}:{container_path}': {result.stderr.strip()}"
            )

    def copy_from_container(self, container_id: str, container_path: str, local_path: str) -> None:
        """Copy telemetry or artifacts out of the sandbox container."""
        result = self._run(["docker", "cp", f"{container_id}:{container_path}", local_path], 30)
        if result.returncode != 0:
            raise RuntimeError(
                f"Failed to copy '{container_id}:{container_path}' to '{local_path}': {result.stderr.strip()}"
            )

    def diff_container(self, container_id: str) -> list[str]:
        """Return `docker diff` lines showing filesystem changes inside the container."""
        result = self._run(["docker", "diff", container_id], 30)
        if result.returncode != 0:
            return []
        return [line for line in result.stdout.splitlines() if line.strip()]

    def remove_container(self, container_id: str) -> bool:
        """Forcefully stop and remove the disposable container."""
        result = self._run(["docker", "rm", "-f", container_id], 30)
        return result.returncode == 0
