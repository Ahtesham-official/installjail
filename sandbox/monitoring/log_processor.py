"""Log normalization, timestamping, and suspicious activity pattern correlation."""

from __future__ import annotations

from typing import Any

from sandbox.monitoring import utc_now_iso

_SEVERITY_RANK = {"info": 0, "low": 1, "medium": 2, "high": 3, "critical": 4}


class LogProcessor:
    """Normalizes behavioral monitoring events and detects multi-step attack patterns."""

    def normalize_events(self, events: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Ensure every event has required fields and a UTC ISO-8601 timestamp."""
        normalized: list[dict[str, Any]] = []
        for event in events:
            item = dict(event)
            item.setdefault("timestamp", utc_now_iso())
            item.setdefault("severity", "info")
            item.setdefault("process", "sandbox")
            item.setdefault("event_type", "unknown")
            normalized.append(item)
        return normalized

    def detect_suspicious_patterns(self, events: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Correlate individual telemetry events into higher-level suspicious patterns."""
        event_types = {ev.get("event_type") for ev in events}
        patterns: list[dict[str, Any]] = []
        now = utc_now_iso()

        if "credential_access" in event_types and (
            "network_connection_attempt" in event_types
            or "dns_lookup_attempt" in event_types
            or "honeytoken_exfiltration" in event_types
        ):
            patterns.append(
                {
                    "pattern": "credential_exfiltration_attempt",
                    "severity": "critical",
                    "timestamp": now,
                    "description": "Package accessed sensitive credentials and attempted network communication.",
                }
            )

        if (
            "file_created" in event_types or "file_modified" in event_types
        ) and "suspicious_process" in event_types:
            patterns.append(
                {
                    "pattern": "dropper_execution",
                    "severity": "high",
                    "timestamp": now,
                    "description": "Package wrote files and invoked suspicious binaries or shell patterns.",
                }
            )

        if "persistence_attempt" in event_types and (
            "suspicious_process" in event_types or "process_spawn" in event_types
        ):
            patterns.append(
                {
                    "pattern": "persistence_with_shell",
                    "severity": "critical",
                    "timestamp": now,
                    "description": "Package attempted shell/cron persistence alongside process spawning.",
                }
            )

        if "honeytoken_exfiltration" in event_types:
            patterns.append(
                {
                    "pattern": "honeytoken_leak",
                    "severity": "critical",
                    "timestamp": now,
                    "description": "Synthetic canary credential value appeared in sandbox output or network payload.",
                }
            )

        return patterns

    def process(self, raw_events: list[dict[str, Any]]) -> dict[str, Any]:
        """Normalize events, correlate suspicious patterns, and compute summary metrics."""
        events = self.normalize_events(raw_events)
        patterns = self.detect_suspicious_patterns(events)

        highest = "info"
        suspicious_count = 0
        for ev in events:
            sev = ev.get("severity", "info")
            if _SEVERITY_RANK.get(sev, 0) > _SEVERITY_RANK.get(highest, 0):
                highest = sev
            if sev in {"high", "critical"}:
                suspicious_count += 1

        for pat in patterns:
            sev = pat.get("severity", "info")
            if _SEVERITY_RANK.get(sev, 0) > _SEVERITY_RANK.get(highest, 0):
                highest = sev

        return {
            "events": events,
            "suspicious_patterns": patterns,
            "summary": {
                "total_events": len(events),
                "suspicious_events": suspicious_count,
                "pattern_count": len(patterns),
                "highest_severity": highest,
            },
        }
