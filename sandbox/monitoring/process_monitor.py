"""Process creation, execution, and suspicious command monitoring."""

from __future__ import annotations

import re
from pathlib import PurePosixPath
from typing import Any

from sandbox.monitoring import make_event, utc_now_iso

# Matches strace lines like:
# 1234  12:34:56.789012 execve("/usr/bin/curl", ["curl", "https://evil.test"], 0x...) = 0
# [pid  1234] execve("/bin/sh", ["sh", "-c", "whoami"], ...) = 0
_STRACE_EXECVE_RE = re.compile(
    r"^(?:\[pid\s+(?P<bracket_pid>\d+)\]|(?P<lead_pid>\d+))?\s*"
    r"(?:(?P<time>\d{2}:\d{2}:\d{2}(?:\.\d+)?)\s+)?"
    r"execve\(\"(?P<binary>[^\"]+)\",\s*\[(?P<args>[^\]]*)\]"
)

_STRACE_CLONE_RE = re.compile(
    r"^(?:\[pid\s+(?P<bracket_pid>\d+)\]|(?P<lead_pid>\d+))?\s*"
    r"(?:(?P<time>\d{2}:\d{2}:\d{2}(?:\.\d+)?)\s+)?"
    r"(?P<syscall>clone|clone3|vfork|fork)\(.*\)\s*=\s*(?P<ret>-?\d+)"
)

_SUSPICIOUS_BINARIES: dict[str, tuple[str, str]] = {
    "curl": ("high", "Outbound HTTP tool invoked inside sandbox"),
    "wget": ("high", "Outbound HTTP downloader invoked inside sandbox"),
    "nc": ("critical", "Netcat network utility invoked"),
    "ncat": ("critical", "Ncat network utility invoked"),
    "netcat": ("critical", "Netcat network utility invoked"),
    "socat": ("critical", "Socat socket relay invoked"),
    "ssh": ("high", "SSH client invoked"),
    "scp": ("high", "SCP transfer tool invoked"),
    "base64": ("medium", "Base64 encoding/decoding utility invoked"),
    "whoami": ("medium", "Host/user reconnaissance command invoked"),
    "uname": ("low", "System kernel reconnaissance command invoked"),
    "printenv": ("high", "Environment variable dump command invoked"),
    "env": ("medium", "Environment inspection command invoked"),
}

_SUSPICIOUS_CMD_PATTERNS: list[tuple[re.Pattern[str], str, str]] = [
    (re.compile(r"\b(bash|sh)\s+-i\b"), "critical", "Interactive reverse-shell pattern"),
    (re.compile(r"\|\s*(sh|bash)\b"), "critical", "Pipe-to-shell execution pattern"),
    (re.compile(r"\bpython[23]?\s+-c\b"), "high", "Inline Python execution"),
    (re.compile(r"\bnode\s+-e\b"), "medium", "Inline Node.js execution"),
    (re.compile(r"/dev/tcp/"), "critical", "Bash /dev/tcp network redirection"),
    (re.compile(r"\bchmod\s+\+x\b"), "medium", "Executable permission grant"),
]


class ProcessMonitor:
    """Parses strace process syscalls and command logs into JSON events."""

    def parse_strace_lines(
        self,
        lines: list[str],
        *,
        base_timestamp: str | None = None,
    ) -> list[dict[str, Any]]:
        """Extract process creation and execve events from strace output."""
        events: list[dict[str, Any]] = []
        ts = base_timestamp or utc_now_iso()

        for raw_line in lines:
            line = raw_line.strip()
            if not line:
                continue

            exec_match = _STRACE_EXECVE_RE.match(line)
            if exec_match:
                pid = exec_match.group("bracket_pid") or exec_match.group("lead_pid")
                binary = exec_match.group("binary")
                args_raw = exec_match.group("args")
                argv = re.findall(r'"([^"]*)"', args_raw)
                command_str = " ".join(argv) if argv else binary
                proc_name = PurePosixPath(binary).name

                severity, reason = self._classify_command(proc_name, command_str)
                event_type = (
                    "suspicious_process" if severity in {"high", "critical"} else "process_execution"
                )
                details: dict[str, Any] = {
                    "binary": binary,
                    "argv": argv,
                    "command": command_str,
                }
                if pid:
                    details["pid"] = int(pid)
                if reason:
                    details["reason"] = reason

                events.append(
                    make_event(
                        event_type=event_type,
                        process=proc_name,
                        severity=severity,
                        timestamp=ts,
                        details=details,
                    )
                )
                continue

            clone_match = _STRACE_CLONE_RE.match(line)
            if clone_match:
                ret = int(clone_match.group("ret"))
                if ret > 0:
                    pid = clone_match.group("bracket_pid") or clone_match.group("lead_pid")
                    details = {"syscall": clone_match.group("syscall"), "child_pid": ret}
                    if pid:
                        details["parent_pid"] = int(pid)
                    events.append(
                        make_event(
                            event_type="process_spawn",
                            process="sandbox",
                            severity="info",
                            timestamp=ts,
                            details=details,
                        )
                    )

        return events

    def log_command_execution(
        self,
        command: str,
        exit_code: int | None,
        *,
        timed_out: bool = False,
        timestamp: str | None = None,
    ) -> dict[str, Any]:
        """Create an execution-command audit event."""
        severity = "high" if timed_out else ("medium" if exit_code not in (0, None) else "info")
        return make_event(
            event_type="command_execution",
            process="npm",
            severity=severity,
            timestamp=timestamp,
            details={
                "command": command,
                "exit_code": exit_code,
                "timed_out": timed_out,
            },
        )

    @staticmethod
    def _classify_command(proc_name: str, command_str: str) -> tuple[str, str | None]:
        severity = "info"
        reasons: list[str] = []

        if proc_name in _SUSPICIOUS_BINARIES:
            bin_sev, bin_reason = _SUSPICIOUS_BINARIES[proc_name]
            severity = _max_severity(severity, bin_sev)
            reasons.append(bin_reason)

        for pattern, pat_sev, pat_reason in _SUSPICIOUS_CMD_PATTERNS:
            if pattern.search(command_str):
                severity = _max_severity(severity, pat_sev)
                reasons.append(pat_reason)

        return severity, "; ".join(reasons) if reasons else None


_SEVERITY_ORDER = {"info": 0, "low": 1, "medium": 2, "high": 3, "critical": 4}


def _max_severity(current: str, candidate: str) -> str:
    return candidate if _SEVERITY_ORDER.get(candidate, 0) > _SEVERITY_ORDER.get(current, 0) else current
