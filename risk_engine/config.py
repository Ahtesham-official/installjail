"""Shared defaults and configuration for the InstallJail risk engine."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

ENGINE_NAME = "installjail-risk-engine"
ENGINE_VERSION = "1.0.0"
SCHEMA_VERSION = "1.0.0"

OSV_BASE_URL = "https://api.osv.dev"
OSV_QUERY_BATCH_ENDPOINT = "/v1/querybatch"
OSV_VULN_ENDPOINT = "/v1/vulns/{vulnerability_id}"
ECOSYSTEM_NPM = "npm"
QUERY_BATCH_SIZE = 100
DETAIL_FETCH_WORKERS = 8
DETAIL_FETCH_ATTEMPTS = 3

DEFAULT_OSV_TIMEOUT_SECONDS = 10.0
DEFAULT_OSV_RETRIES = 2
DEFAULT_SCRIPT_MAX_LENGTH = 2_000_000
DEFAULT_REPORT_MAX_DETAILS_CHARS = 12_000

SEVERITY_LEVELS = ("CRITICAL", "HIGH", "MODERATE", "LOW", "UNKNOWN")
SEVERITY_RANK = {
    "CRITICAL": 5,
    "HIGH": 4,
    "MODERATE": 3,
    "LOW": 2,
    "UNKNOWN": 1,
}

RISK_LEVELS = ("low", "moderate", "medium", "high", "critical")
RISK_LEVEL_LABELS = {
    "low": "Low",
    "moderate": "Moderate",
    "medium": "Medium",
    "high": "High",
    "critical": "Critical",
    "unknown": "Unknown",
}

ANALYSIS_STATUSES = ("success", "partial", "failed", "incomplete")
SCAN_STATUSES = ("ok", "partial", "error", "skipped", "not_run")


@dataclass(frozen=True)
class RiskEngineConfig:
    """Runtime defaults that callers can override without editing source."""

    osv_base_url: str = OSV_BASE_URL
    osv_timeout_seconds: float = DEFAULT_OSV_TIMEOUT_SECONDS
    osv_retries: int = DEFAULT_OSV_RETRIES
    osv_retry_backoff_seconds: float = 0.5
    include_dev_dependencies: bool = True
    query_batch_size: int = QUERY_BATCH_SIZE
    detail_fetch_workers: int = DETAIL_FETCH_WORKERS
    script_max_length: int = DEFAULT_SCRIPT_MAX_LENGTH
    report_max_details_chars: int = DEFAULT_REPORT_MAX_DETAILS_CHARS
    analyze_additional_scripts: bool = True
    user_agent: str = f"InstallJail-RiskEngine/{ENGINE_VERSION}"

    def to_dict(self) -> dict[str, Any]:
        return {
            "osv_base_url": self.osv_base_url,
            "osv_timeout_seconds": self.osv_timeout_seconds,
            "osv_retries": self.osv_retries,
            "include_dev_dependencies": self.include_dev_dependencies,
            "query_batch_size": self.query_batch_size,
            "detail_fetch_workers": self.detail_fetch_workers,
            "script_max_length": self.script_max_length,
            "report_max_details_chars": self.report_max_details_chars,
        }