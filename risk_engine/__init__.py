"""InstallJail risk engine public API.

Use ``analyze_package(path)`` to run static analysis and generate a report.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

from .config import DEFAULT_OSV_RETRIES, DEFAULT_OSV_TIMEOUT_SECONDS, ENGINE_VERSION
from .reports.report_generator import generate_report, report_to_json
from .scoring.risk_calculator import RiskScoringConfig, calculate_risk_score
from .static_analysis.dependency_checker import OsvDependencyChecker
from .static_analysis.package_analyzer import analyze_package_path, analyze_package_json as _analyze_package_json
from .static_analysis.script_analyzer import analyze_scripts

__all__ = ["analyze_package", "analyze_package_json", "__version__"]
__version__ = ENGINE_VERSION

logger = logging.getLogger("risk_engine")


def _default_config() -> RiskScoringConfig:
    return RiskScoringConfig()


def analyze_package_json(
    package_json_text: str,
    *,
    package_root: str | Path | None = None,
    include_dev_dependencies: bool = True,
    osv_enabled: bool = True,
    osv_timeout_seconds: float = DEFAULT_OSV_TIMEOUT_SECONDS,
    osv_retries: int = DEFAULT_OSV_RETRIES,
    http_client: Any = None,
    risk_config: RiskScoringConfig | None = None,
) -> dict[str, Any]:
    """Analyze package.json content and return a report."""

    return _analyze_package(
        _analyze_package_json(package_json_text, package_root=package_root),
        include_dev_dependencies=include_dev_dependencies,
        osv_enabled=osv_enabled,
        osv_timeout_seconds=osv_timeout_seconds,
        osv_retries=osv_retries,
        http_client=http_client,
        risk_config=risk_config,
    )


def analyze_package(
    package_path: str | Path,
    *,
    include_dev_dependencies: bool = True,
    osv_enabled: bool = True,
    osv_timeout_seconds: float = DEFAULT_OSV_TIMEOUT_SECONDS,
    osv_retries: int = DEFAULT_OSV_RETRIES,
    http_client: Any = None,
    risk_config: RiskScoringConfig | None = None,
) -> dict[str, Any]:
    """Analyze a package directory or package.json and return a structured report."""

    package = analyze_package_path(package_path)
    return _analyze_package(
        package,
        include_dev_dependencies=include_dev_dependencies,
        osv_enabled=osv_enabled,
        osv_timeout_seconds=osv_timeout_seconds,
        osv_retries=osv_retries,
        http_client=http_client,
        risk_config=risk_config,
    )


def _analyze_package(
    package,
    *,
    include_dev_dependencies: bool,
    osv_enabled: bool,
    osv_timeout_seconds: float,
    osv_retries: int,
    http_client: Any,
    risk_config: RiskScoringConfig | None,
) -> dict[str, Any]:
    started_at = datetime.now(timezone.utc)
    risk_config = risk_config or _default_config()

    if not package.present or not package.valid_json:
        finished_at = datetime.now(timezone.utc)
        scripts = analyze_scripts(package) if package.present else None
        from .static_analysis.script_analyzer import ScriptAnalysis

        if scripts is None:
            scripts = ScriptAnalysis(status="not_run", errors=("No valid package manifest.",))
        scan_status = "not_run"
        scan = _empty_scan(scan_status, "No valid package manifest; OSV was not invoked.")
        risk = calculate_risk_score(
            [],
            [],
            list(package.anomalies) if package.anomalies else [],
            config=risk_config,
            scan_status=scan_status,
        )
        risk["available"] = False
        risk["score"] = None
        risk["level"] = "unknown"
        risk["level_label"] = "Unknown"
        risk["recommendation"] = "Fix the package manifest before analysis can continue."
        report = generate_report(
            package,
            scripts,
            scan,
            risk,
            started_at=started_at,
            finished_at=finished_at,
            include_dev=include_dev_dependencies,
            osv_base_url="https://api.osv.dev",
            osv_timeout_seconds=osv_timeout_seconds,
            osv_retries=osv_retries,
            risk_config=risk_config,
        )
        return report

    scripts = analyze_scripts(package, include_additional_scripts=True)
    dependencies = package.dependencies

    if package.status == "failed":
        scan_status = "not_run"
        scan = _empty_scan(scan_status, "Manifest analysis failed; OSV was not invoked.")
    else:
        try:
            if not osv_enabled:
                scan = _empty_scan("skipped", "OSV was disabled by the caller.")
            else:
                checker = OsvDependencyChecker(
                    base_url="https://api.osv.dev",
                    timeout=osv_timeout_seconds,
                    retries=osv_retries,
                    http_client=http_client,
                    user_agent=f"InstallJail-RiskEngine/{ENGINE_VERSION}",
                )
                scan = checker.scan(dependencies, include_dev=include_dev_dependencies)
        except Exception as exc:
            logger.exception("OSV scan failed unexpectedly")
            scan = _empty_scan("error", f"OSV scan failed unexpectedly: {exc}")

    risk = calculate_risk_score(
        scan.vulnerabilities if scan.status != "not_run" else [],
        scripts.findings,
        package.anomalies,
        config=risk_config,
        scan_status=scan.status,
    )

    finished_at = datetime.now(timezone.utc)
    report = generate_report(
        package,
        scripts,
        scan,
        risk,
        started_at=started_at,
        finished_at=finished_at,
        include_dev=include_dev_dependencies,
        osv_base_url="https://api.osv.dev",
        osv_timeout_seconds=osv_timeout_seconds,
        osv_retries=osv_retries,
        risk_config=risk_config,
    )
    return report


def _empty_scan(status: str, message: str):
    from .static_analysis.dependency_checker import DependencyScan

    return DependencyScan(
        status=status,
        skipped=(),
        excluded=(),
        errors=(message,) if status in {"error", "not_run"} else (),
        warnings=(message,) if status not in {"error", "not_run"} else (),
        osv_base_url="https://api.osv.dev",
    )