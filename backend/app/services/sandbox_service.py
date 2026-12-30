import subprocess
import tempfile
from pathlib import Path

from ..core.config import Mode, Settings
from ..core.security import inspect_package
from ..schemas.common import Behavior
from ..schemas.request import Execution


def mode(c: Settings) -> Mode:
    if c.sandbox_mode == "real":
        try:
            from sandbox.runner import SandboxConfig

            subprocess.run(
                ["docker", "image", "inspect", SandboxConfig().image],
                timeout=4,
                check=True,
                capture_output=True,
            )
        except (ImportError, OSError, subprocess.SubprocessError):
            return "unavailable"
    return c.sandbox_mode


def normalize(data: dict) -> Behavior:
    return behavior(Execution.model_validate(data, strict=True), "real")


def behavior(run, integration_mode):
    status = (
        "timeout"
        if run.timed_out
        else "failed"
        if run.error is not None or run.exit_code or not run.cleanup_ok
        else "success"
    )
    result = Behavior(
        status=status, integration_mode=integration_mode, sandbox_job_id=run.run_id
    )
    if status != "success":
        result.warnings.append("Sandbox " + status)
    if not run.cleanup_ok:
        result.warnings.append("Container cleanup failed")
    for event in run.events:
        item = event.model_dump()
        if event.severity in ("high", "critical"):
            result.findings.append(item)
        if event.event_type.startswith("file") or event.file:
            result.file_activity.append(item)
        elif event.event_type.startswith(
            ("process", "command", "exec", "child", "suspicious_process")
        ):
            result.process_activity.append(item)
        else:
            result.network_activity.append(item)
    return result


def analyze(path: Path, fmt: str, c: Settings) -> Behavior:
    if c.sandbox_mode == "mock":
        return Behavior(
            status="success",
            integration_mode="mock",
            sandbox_job_id="mock-" + path.name,
            warnings=["Mock sandbox. Nothing executed."],
        )
    from sandbox.runner import PackageRunner

    with tempfile.TemporaryDirectory() as folder:
        dest = Path(folder) / "input"
        dest.mkdir()
        _, root = inspect_package(path, fmt, c, dest)
        if not root:
            raise ValueError("npm manifest required")
        return normalize(
            PackageRunner(logs_dir=Path(folder) / "logs").run_package(
                (dest / root).parent
            )
        )
