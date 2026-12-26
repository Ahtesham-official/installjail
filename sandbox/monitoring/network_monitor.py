"""Network connection attempt and honeytoken exfiltration monitoring."""

from __future__ import annotations

import re
from typing import Any

from sandbox.monitoring import make_event, utc_now_iso

# Matches strace connect() syscalls:
# 1234 connect(3, {sa_family=AF_INET, sin_port=htons(443), sin_addr=inet_addr("93.184.216.34")}, 16) = -1 ENETUNREACH
# [pid 1234] connect(4, {sa_family=AF_INET6, sin6_port=htons(53), sin6_addr=inet_pton(AF_INET6, "::1", ...)}, 28) = -1
_STRACE_CONNECT_INET_RE = re.compile(
    r"^(?:\[pid\s+(?P<bracket_pid>\d+)\]|(?P<lead_pid>\d+))?\s*"
    r"(?:(?P<time>\d{2}:\d{2}:\d{2}(?:\.\d+)?)\s+)?"
    r"connect\(\d+,\s*\{sa_family=(?P<family>AF_INET6?),\s*"
    r"sin6?_port=htons\((?P<port>\d+)\),\s*"
    r"(?:sin_addr=inet_addr\(\"(?P<ipv4>[^\"]+)\"\)|[^\}]*\"(?P<ipv6>[^\"]+)\")[^\}]*\},\s*\d+\)\s*=\s*"
    r"(?P<ret>-?\d+)(?:\s+(?P<errno>[A-Z0-9_]+))?"
)


class NetworkMonitor:
    """Detects network connection attempts, DNS probes, and honeytoken leaks."""

    def parse_strace_lines(
        self,
        lines: list[str],
        *,
        base_timestamp: str | None = None,
    ) -> list[dict[str, Any]]:
        """Extract AF_INET / AF_INET6 connection attempts from strace logs."""
        events: list[dict[str, Any]] = []
        ts = base_timestamp or utc_now_iso()

        for raw_line in lines:
            line = raw_line.strip()
            if not line:
                continue

            match = _STRACE_CONNECT_INET_RE.match(line)
            if not match:
                continue

            pid = match.group("bracket_pid") or match.group("lead_pid")
            family = match.group("family")
            port = int(match.group("port"))
            ip = match.group("ipv4") or match.group("ipv6") or "unknown"
            ret = int(match.group("ret"))
            errno = match.group("errno")
            blocked = ret < 0 and errno in {"ENETUNREACH", "EACCES", "EPERM", "ECONNREFUSED"}

            is_dns = port == 53
            event_type = "dns_lookup_attempt" if is_dns else "network_connection_attempt"
            severity = "medium" if ip in {"127.0.0.1", "::1"} else "high"

            details: dict[str, Any] = {
                "address_family": family,
                "destination_ip": ip,
                "destination_port": port,
                "blocked": blocked,
                "return_code": ret,
            }
            if errno:
                details["errno"] = errno
            if pid:
                details["pid"] = int(pid)

            events.append(
                make_event(
                    event_type=event_type,
                    process="sandbox",
                    severity=severity,
                    timestamp=ts,
                    details=details,
                )
            )

        return events

    def scan_for_honeytokens(
        self,
        text: str,
        honeytokens: dict[str, str],
        *,
        source: str = "sandbox_output",
        timestamp: str | None = None,
    ) -> list[dict[str, Any]]:
        """Detect synthetic honeytoken values appearing in logs or network payloads."""
        events: list[dict[str, Any]] = []
        ts = timestamp or utc_now_iso()

        for token_name, token_value in honeytokens.items():
            if token_value and token_value in text:
                events.append(
                    make_event(
                        event_type="honeytoken_exfiltration",
                        process="sandbox",
                        severity="critical",
                        timestamp=ts,
                        details={
                            "token_name": token_name,
                            "source": source,
                        },
                    )
                )

        return events
