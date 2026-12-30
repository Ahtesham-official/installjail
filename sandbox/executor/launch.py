"""Disposable Docker container launcher with Azure resource limits and Linux hardening."""

from __future__ import annotations

import hashlib
import io
import subprocess
import tarfile
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

SENSITIVE_HOST_PREFIXES = (
    "/var/run/docker.sock",
    "/etc",
    "/root",
    "/proc",
    "/sys",
    "/dev",
    "/boot",
    "/var/lib/docker",
)


@dataclass(frozen=True)
class AzureLimits:
    """Resource quotas enforced on each disposable sandbox container on Azure VMs."""

    cpus: str = "1.0"
    memory: str = "512m"
    memory_swap: str = "512m"
    pids_limit: int = 64
    nofile_limit: int = 1024
    fsize_limit_bytes: int = 67_108_864  # 64 MB max file size
    timeout_seconds: int = 60


@dataclass(frozen=True)
class SandboxConfig:
    """Immutable security and runtime configuration for a cloud sandbox container."""

    image: str = "installjail-sandbox:latest"
    user: str = "10001:10001"
    network_mode: str = "none"
    read_only: bool = True
    runtime: str | None = None
    limits: AzureLimits = field(default_factory=AzureLimits)
    azure_region: str | None = None
    azure_vm_id: str | None = None


@dataclass
class SandboxJob:
    """Represents an automated sandbox analysis job created for a submitted package."""

    job_id: str
    package_path: str
    package_hash: str
    created_at: str
    container_id: str | None = None
    status: str = "created"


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


def compute_package_hash(package_path: str | Path) -> str:
    """Compute a deterministic SHA-256 digest for a package file or directory."""
    path = Path(package_path).resolve()
    if not path.exists():
        raise FileNotFoundError(f"Package path does not exist: {path}")

    digest = hashlib.sha256()
    if path.is_file():
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(65536), b""):
                digest.update(chunk)
        return digest.hexdigest()

    files = sorted(p for p in path.rglob("*") if p.is_file())
    for file_path in files:
        rel = file_path.relative_to(path).as_posix().encode("utf-8")
        digest.update(rel)
        digest.update(b"\0")
        with file_path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(65536), b""):
                digest.update(chunk)
        digest.update(b"\0")
    return digest.hexdigest()


def validate_no_sensitive_mounts(args: list[str]) -> None:
    """Reject any docker arguments attempting to mount sensitive host directories."""
    for idx, token in enumerate(args):
        if token in {"-v", "--volume", "--mount"} and idx + 1 < len(args):
            mount_spec = args[idx + 1]
            for prefix in SENSITIVE_HOST_PREFIXES:
                if prefix in mount_spec:
                    raise ValueError(f"Sensitive host mount forbidden: {mount_spec}")
        if any(prefix in token for prefix in SENSITIVE_HOST_PREFIXES):
            raise ValueError(f"Sensitive host path forbidden in container args: {token}")


class SandboxLauncher:
    """Creates, configures, and starts disposable hardened Docker containers."""

    def __init__(
        self,
        config: SandboxConfig | None = None,
        command_runner: CommandRunner | None = None,
    ) -> None:
        self.config = config or SandboxConfig()
        self._run = command_runner or _default_command_runner

    def create_job(self, package_path: str | Path, *, job_id: str | None = None) -> SandboxJob:
        """Create a tracked SandboxJob with SHA-256 package hash."""
        resolved = Path(package_path).resolve()
        pkg_hash = compute_package_hash(resolved)
        return SandboxJob(
            job_id=job_id or uuid.uuid4().hex[:12],
            package_path=str(resolved),
            package_hash=pkg_hash,
            created_at=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        )

    def build_create_args(
        self,
        container_name: str,
        *,
        env_vars: dict[str, str] | None = None,
        job_id: str | None = None,
    ) -> list[str]:
        """Construct hardened `docker create` arguments with Azure resource limits."""
        limits = self.config.limits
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
            limits.cpus,
            "--memory",
            limits.memory,
            "--memory-swap",
            limits.memory_swap,
            "--pids-limit",
            str(limits.pids_limit),
            "--ulimit",
            f"nofile={limits.nofile_limit}:{limits.nofile_limit}",
            "--ulimit",
            f"fsize={limits.fsize_limit_bytes}:{limits.fsize_limit_bytes}",
            "--label",
            "installjail.managed=true",
        ]

        if job_id:
            args.extend(["--label", f"installjail.job_id={job_id}"])

        if self.config.read_only:
            args.append("--read-only")

        uid_gid = ""
        if ":" in self.config.user:
            uid, gid = self.config.user.split(":", 1)
            if uid.isdigit() and gid.isdigit():
                uid_gid = f",uid={uid},gid={gid}"

        for tmpfs_spec in (
            f"/tmp:rw,noexec,nosuid,nodev,size=64m,mode=1777{uid_gid}",
            f"/sandbox/work:rw,nosuid,nodev,size=128m,mode=0755{uid_gid}",
            f"/sandbox/telemetry:rw,noexec,nosuid,nodev,size=32m,mode=0755{uid_gid}",
            f"/home/sandbox:rw,nosuid,nodev,size=64m,mode=0755{uid_gid}",
        ):
            args.extend(["--tmpfs", tmpfs_spec])

        if self.config.runtime:
            args.extend(["--runtime", self.config.runtime])

        for key, value in (env_vars or {}).items():
            args.extend(["-e", f"{key}={value}"])

        args.append(self.config.image)
        validate_no_sensitive_mounts(args)
        return args

    def create_container(
        self,
        *,
        container_name: str | None = None,
        env_vars: dict[str, str] | None = None,
        job_id: str | None = None,
    ) -> str:
        """Create a stopped sandbox container and return its container ID or name."""
        name = container_name or f"installjail-{job_id or uuid.uuid4().hex[:12]}"
        args = self.build_create_args(name, env_vars=env_vars, job_id=job_id)
        result = self._run(args, 30)
        if result.returncode != 0:
            raise RuntimeError(f"Failed to create container '{name}': {result.stderr.strip()}")
        return result.stdout.strip() or name

    def start_container(self, container_id: str) -> None:
        """Start an existing sandbox container."""
        result = self._run(["docker", "start", container_id], 30)
        if result.returncode != 0:
            raise RuntimeError(f"Failed to start container '{container_id}': {result.stderr.strip()}")

    def launch_container(
        self,
        *,
        container_name: str | None = None,
        env_vars: dict[str, str] | None = None,
        job_id: str | None = None,
    ) -> str:
        """Create and start a disposable sandbox container."""
        container_id = self.create_container(
            container_name=container_name,
            env_vars=env_vars,
            job_id=job_id,
        )
        self.start_container(container_id)
        return container_id

    def exec_command(
        self,
        container_id: str,
        command: list[str],
        *,
        timeout_seconds: int | None = None,
    ) -> CommandResult:
        """Execute a command inside the running container with timeout enforcement."""
        timeout = (
            timeout_seconds if timeout_seconds is not None else self.config.limits.timeout_seconds
        )
        args = ["docker", "exec", container_id, *command]
        return self._run(args, timeout)

    def copy_to_container(self, container_id: str, local_path: str, container_path: str) -> None:
        """Copy a local file or directory into the sandbox container.

        When `--read-only` is enabled, `docker cp` fails on tmpfs mounts because it
        checks the rootfs. For real Docker runs, stream via `docker exec -i` into
        the writable tmpfs mount instead.
        """
        if self.config.read_only and self._run is _default_command_runner:
            src = Path(local_path)
            if src.is_dir():
                buf = io.BytesIO()
                with tarfile.open(fileobj=buf, mode="w") as tf:
                    for item in src.rglob("*"):
                        tf.add(item, arcname=str(item.relative_to(src)).replace("\\", "/"))
                proc = subprocess.run(
                    [
                        "docker",
                        "exec",
                        "-i",
                        container_id,
                        "sh",
                        "-c",
                        'mkdir -p "$1" && tar -xf - -C "$1"',
                        "_",
                        container_path,
                    ],
                    input=buf.getvalue(),
                    capture_output=True,
                    timeout=30,
                    check=False,
                )
            else:
                proc = subprocess.run(
                    [
                        "docker",
                        "exec",
                        "-i",
                        container_id,
                        "sh",
                        "-c",
                        'mkdir -p "$(dirname "$1")" && cat > "$1"',
                        "_",
                        container_path,
                    ],
                    input=src.read_bytes(),
                    capture_output=True,
                    timeout=30,
                    check=False,
                )
            if proc.returncode != 0:
                stderr = proc.stderr.decode("utf-8", errors="replace").strip()
                raise RuntimeError(
                    f"Failed to stream '{local_path}' to '{container_id}:{container_path}': {stderr}"
                )
            return

        result = self._run(["docker", "cp", local_path, f"{container_id}:{container_path}"], 30)
        if result.returncode != 0:
            raise RuntimeError(
                f"Failed to copy '{local_path}' to '{container_id}:{container_path}': {result.stderr.strip()}"
            )

    def copy_from_container(self, container_id: str, container_path: str, local_path: str) -> None:
        """Copy telemetry or artifacts out of the sandbox container."""
        if self.config.read_only and self._run is _default_command_runner:
            result = self._run(["docker", "exec", container_id, "cat", container_path], 30)
            if result.returncode != 0:
                raise RuntimeError(
                    f"Failed to read '{container_id}:{container_path}' to '{local_path}': {result.stderr.strip()}"
                )
            Path(local_path).write_text(result.stdout, encoding="utf-8")
            return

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
