"""Behavioral monitoring modules for InstallJail sandbox execution."""

from datetime import datetime, timezone
from typing import Any


def utc_now_iso() -> str:
    """Return the current UTC timestamp formatted as ISO-8601 with trailing Z."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def make_event(
    event_type: str,
    process: str,
    severity: str,
    *,
    timestamp: str | None = None,
    file: str | None = None,
    details: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build a standardized JSON-serializable monitoring event."""
    event: dict[str, Any] = {
        "event_type": event_type,
        "process": process,
        "timestamp": timestamp or utc_now_iso(),
        "severity": severity,
    }
    if file is not None:
        event["file"] = file
    if details:
        event["details"] = details
    return event


from sandbox.monitoring.filesystem_monitor import FileSystemMonitor  # noqa: E402
from sandbox.monitoring.log_processor import LogProcessor  # noqa: E402
from sandbox.monitoring.network_monitor import NetworkMonitor  # noqa: E402
from sandbox.monitoring.process_monitor import ProcessMonitor  # noqa: E402

__all__ = [
    "FileSystemMonitor",
    "LogProcessor",
    "NetworkMonitor",
    "ProcessMonitor",
    "make_event",
    "utc_now_iso",
]
