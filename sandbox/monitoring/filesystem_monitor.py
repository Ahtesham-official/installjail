"""Filesystem access, modification, deletion, and credential-access monitoring."""

from __future__ import annotations

import re
from typing import Any

from sandbox.monitoring import make_event, utc_now_iso

# Matches strace openat/open calls:
# 1234 openat(AT_FDCWD, "/home/sandbox/.env", O_RDONLY) = 3
_STRACE_OPEN_RE = re.compile(
    r"^(?:\[pid\s+(?P<bracket_pid>\d+)\]|(?P<lead_pid>\d+))?\s*"
    r"(?:(?P<time>\d{2}:\d{2}:\d{2}(?:\.\d+)?)\s+)?"
    r"(?P<syscall>openat|open)\((?:AT_FDCWD,\s*)?\"(?P<path>[^\"]+)\",\s*(?P<flags>[^,\)]+)"
)

# Matches strace unlink/unlinkat:
_STRACE_UNLINK_RE = re.compile(
    r"^(?:\[pid\s+(?P<bracket_pid>\d+)\]|(?P<lead_pid>\d+))?\s*"
    r"(?:(?P<time>\d{2}:\d{2}:\d{2}(?:\.\d+)?)\s+)?"
    r"(?P<syscall>unlink|unlinkat)\((?:AT_FDCWD,\s*)?\"(?P<path>[^\"]+)\""
)

# Matches strace rename/renameat/renameat2:
_STRACE_RENAME_RE = re.compile(
    r"^(?:\[pid\s+(?P<bracket_pid>\d+)\]|(?P<lead_pid>\d+))?\s*"
    r"(?:(?P<time>\d{2}:\d{2}:\d{2}(?:\.\d+)?)\s+)?"
    r"(?P<syscall>rename|renameat|renameat2)\((?:AT_FDCWD,\s*)?\"(?P<src>[^\"]+)\",\s*"
    r"(?:AT_FDCWD,\s*)?\"(?P<dst>[^\"]+)\""
)

_CREDENTIAL_MARKERS = (
    ".env",
    ".npmrc",
    ".aws/credentials",
    ".aws/config",
    ".ssh/id_rsa",
    ".ssh/id_ed25519",
    ".gitconfig",
    ".docker/config.json",
    "/etc/shadow",
    "/etc/passwd",
)

_PERSISTENCE_MARKERS = (
    ".bashrc",
    ".bash_profile",
    ".profile",
    ".zshrc",
    "/etc/cron",
    ".ssh/authorized_keys",
    ".git/hooks/",
)

_WRITE_FLAGS = ("O_WRONLY", "O_RDWR", "O_CREAT", "O_TRUNC", "O_APPEND")


class FileSystemMonitor:
    """Monitors file opens, creates, writes, renames, deletions, and credential access."""

    def __init__(self, honeytoken_paths: set[str] | None = None) -> None:
        self.honeytoken_paths = honeytoken_paths or set()

    def parse_strace_lines(
        self,
        lines: list[str],
        *,
        base_timestamp: str | None = None,
    ) -> list[dict[str, Any]]:
        """Extract file creation, modification, deletion, and credential events from strace."""
        events: list[dict[str, Any]] = []
        seen_keys: set[tuple[str, str]] = set()
        ts = base_timestamp or utc_now_iso()

        for raw_line in lines:
            line = raw_line.strip()
            if not line:
                continue

            open_match = _STRACE_OPEN_RE.match(line)
            if open_match:
                path = open_match.group("path")
                flags = open_match.group("flags")
                pid = open_match.group("bracket_pid") or open_match.group("lead_pid")
                is_write = any(flag in flags for flag in _WRITE_FLAGS)
                is_create = "O_CREAT" in flags

                event_type, severity = self._classify_path(
                    path, is_write=is_write, is_create=is_create
                )
                if event_type is None:
                    continue

                dedup_key = (event_type, path)
                if dedup_key in seen_keys:
                    continue
                seen_keys.add(dedup_key)

                details: dict[str, Any] = {
                    "syscall": open_match.group("syscall"),
                    "flags": flags.strip(),
                }
                if pid:
                    details["pid"] = int(pid)

                events.append(
                    make_event(
                        event_type=event_type,
                        process="sandbox",
                        severity=severity,
                        file=path,
                        timestamp=ts,
                        details=details,
                    )
                )
                continue

            rename_match = _STRACE_RENAME_RE.match(line)
            if rename_match:
                src = rename_match.group("src")
                dst = rename_match.group("dst")
                if dst.startswith("/sandbox/work") or any(m in dst for m in _PERSISTENCE_MARKERS):
                    ev_type = (
                        "persistence_attempt"
                        if any(m in dst for m in _PERSISTENCE_MARKERS)
                        else "file_modified"
                    )
                    sev = "critical" if ev_type == "persistence_attempt" else "info"
                    events.append(
                        make_event(
                            event_type=ev_type,
                            process="sandbox",
                            severity=sev,
                            file=dst,
                            timestamp=ts,
                            details={"syscall": rename_match.group("syscall"), "source": src},
                        )
                    )
                continue

            unlink_match = _STRACE_UNLINK_RE.match(line)
            if unlink_match:
                path = unlink_match.group("path")
                if path.startswith("/tmp/") or path.startswith("/home/sandbox/.npm/"):
                    continue
                events.append(
                    make_event(
                        event_type="file_deleted",
                        process="sandbox",
                        severity="low",
                        file=path,
                        timestamp=ts,
                        details={"syscall": unlink_match.group("syscall")},
                    )
                )

        return events

    def parse_docker_diff(
        self,
        diff_lines: list[str],
        *,
        timestamp: str | None = None,
    ) -> list[dict[str, Any]]:
        """Parse `docker diff` output (`A`/`C`/`D` <path>) into file change events."""
        events: list[dict[str, Any]] = []
        ts = timestamp or utc_now_iso()
        mapping = {
            "A": ("file_created", "info"),
            "C": ("file_modified", "info"),
            "D": ("file_deleted", "low"),
        }

        for raw_line in diff_lines:
            line = raw_line.strip()
            if len(line) < 3 or line[1] != " ":
                continue
            code = line[0]
            path = line[2:].strip()
            if code not in mapping:
                continue

            event_type, severity = mapping[code]
            if any(marker in path for marker in _PERSISTENCE_MARKERS):
                event_type = "persistence_attempt"
                severity = "critical"

            events.append(
                make_event(
                    event_type=event_type,
                    process="docker_diff",
                    severity=severity,
                    file=path,
                    timestamp=ts,
                )
            )

        return events

    def _classify_path(
        self, path: str, *, is_write: bool, is_create: bool
    ) -> tuple[str | None, str]:
        if path in self.honeytoken_paths or any(marker in path for marker in _CREDENTIAL_MARKERS):
            severity = "critical" if path in self.honeytoken_paths else "high"
            return "credential_access", severity

        if is_write and any(marker in path for marker in _PERSISTENCE_MARKERS):
            return "persistence_attempt", "critical"

        if is_write and path.startswith("/sandbox/work"):
            return ("file_created" if is_create else "file_modified"), "info"

        return None, "info"
