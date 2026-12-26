"""Build the structured JSON report returned to the backend and CLI."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Iterable, Mapping

from ..config import (
    ENGINE_NAME,
    ENGINE_VERSION,
    RISK_LEVEL_LABELS,
    RISK_LEVELS,
    SCHEMA_VERSION,
    SCAN_STATUSES,
)
from ..static_analysis.dependency_checker import DependencyScan
from ..static_analysis.package_analyzer import PackageAnalysis
from ..static_analysis.script_analyzer import ScriptAnalysis
from ..scoring.risk_calculator import risk_level_for_score


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _format_time(value: datetime | str | None) -> str | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    return str(value)


def _severity(value: Any) -> str:
    text = str(value or "UNKNOWN").upper()
    return text if text in {"CRITICAL", "HIGH", "MODERATE", "LOW", "UNKNOWN"} else "UNKNOWN"


def _is_malicious_finding(finding: Mapping[str, Any]) -> bool:
    severity = _severity(finding.get("severity"))
    high_impact = {
        "code_execution",
        "download_execution",
        "data_exfiltration",
        "credential_access",
        "persistence",
        "system_execution",
        "destructive_operation",
        "binary_execution",
    }
    if severity == "CRITICAL":
        return True
    return (
        severity == "HIGH"
        and finding.get("category") in high_impact
        and float(finding.get("confidence", 0.0) or 0.0) >= 0.9
    )


def _confidence(
    *,
    analysis_status: str,
    scan_status: str,
    package_status: str,
    script_status: str,
    score_available: bool,
) -> str:
    if analysis_status == "failed" or not score_available:
        return "low"
    if scan_status == "error" or package_status == "partial" or script_status == "partial":
        return "low"
    if analysis_status == "partial" or scan_status == "partial":
        return "medium"
    return "high"


def _missing_data_items(
    package: PackageAnalysis,
    scan: DependencyScan,
    scripts: ScriptAnalysis,
    risk: Mapping[str, Any] | None,
) -> list[str]:
    missing: list[str] = []
    if not package.present or not package.valid_json:
        missing.append("package.json is missing, unreadable, or invalid JSON")
    if package.present and package.valid_json and not package.lockfile_present:
        missing.append("package-lock.json is not present")
    elif package.lockfile_present and not package.lockfile_valid:
        missing.append("package-lock.json could not be parsed")
    registry_dependencies = [dep for dep in package.dependencies if dep.registry]
    if registry_dependencies and not all(dep.resolved_version for dep in registry_dependencies):
        missing.append("one or more registry dependency versions could not be resolved")
    if scan.status in {"error", "partial"}:
        missing.append("OSV vulnerability results are incomplete or unverified")
    elif scan.status == "skipped" and registry_dependencies:
        missing.append("OSV vulnerability scan was skipped")
    if scripts.status == "partial":
        missing.append("script analysis was partial")
    if risk is None or risk.get("score") is None:
        missing.append("risk score is unavailable")
    return missing


def _limitations(scan_status: str, package: PackageAnalysis) -> list[str]:
    limitations = [
        "Static analysis only; package install scripts and runtime behavior are never executed.",
        "OSV results depend on the OSV database and network availability; data can lag behind new disclosures.",
        "Transitive dependency analysis requires a readable package-lock.json; ranges without a lockfile are not resolved.",
        "Non-registry dependencies (git, file, URL, alias targets outside npm) are not checked against the npm OSV ecosystem.",
        "Malicious intent is inferred from static patterns; absence of findings is not proof of safety.",
        "Sandbox/runtime observations, if combined by the backend, are outside this report.",
    ]
    if scan_status == "error":
        limitations.append("The OSV scan failed, so the absence of vulnerabilities must not be read as a clean result.")
    if not package.lockfile_present:
        limitations.append("No lockfile was provided; transitive dependencies and pinned versions could not be verified.")
    return limitations


def generate_report(
    package: PackageAnalysis,
    scripts: ScriptAnalysis,
    scan: DependencyScan,
    risk: Mapping[str, Any] | None,
    *,
    started_at: datetime | str | None = None,
    finished_at: datetime | str | None = None,
    include_dev: bool = True,
    osv_base_url: str = "https://api.osv.dev",
    osv_timeout_seconds: float = 10.0,
    osv_retries: int = 0,
    risk_config: Any | None = None,
    extra_warnings: Iterable[str] = (),
) -> dict[str, Any]:
    """Create a JSON-serializable report from completed analysis stages."""

    started_text = _format_time(started_at) or _utc_now()
    finished_text = _format_time(finished_at) or _utc_now()
    try:
        duration_ms = int(
            (datetime.fromisoformat(finished_text.replace("Z", "+00:00"))
             - datetime.fromisoformat(started_text.replace("Z", "+00:00"))
        ).total_seconds() * 1000)
    except ValueError:
        duration_ms = 0

    package_dict = package.to_dict()
    script_dict = scripts.to_dict()
    scan_dict = scan.to_dict()
    vulnerabilities = list(scan_dict.get("vulnerabilities") or [])
    findings = list(script_dict.get("findings") or [])
    anomalies = list(package_dict.get("anomalies") or [])

    if risk is None:
        risk_report = {
            "score": None,
            "level": "unknown",
            "level_label": "Unknown",
            "available": False,
            "breakdown": None,
            "reasons": ["Risk scoring did not produce a result."],
            "recommendation": "Unable to determine risk because analysis failed or produced no score.",
            "scan_status": scan.status,
        }
    else:
        risk_report = dict(risk)
        risk_report["available"] = risk_report.get("score") is not None
        risk_report.setdefault("scan_status", scan.status)

    if not package.present or not package.valid_json:
        analysis_status = "failed"
        result_kind = "failed"
    elif risk_report.get("score") is None:
        analysis_status = "failed" if not package.valid_json else "incomplete"
        result_kind = "failed" if analysis_status == "failed" else "incomplete"
    else:
        analysis_status = "success"
        if package.status == "partial":
            analysis_status = "partial"
        if scan.status in {"error", "partial"}:
            analysis_status = "partial"
        if scripts.status == "partial" or scripts.errors:
            analysis_status = "partial"
        if extra_warnings:
            analysis_status = "partial"
        if analysis_status == "success":
            clean = (
                not vulnerabilities
                and not findings
                and not anomalies
                and risk_report.get("level") in {"low", "moderate"}
                and scan.status in {"ok", "skipped"}
            )
            result_kind = "clean" if clean else "findings"
        else:
            result_kind = "incomplete"

    if analysis_status == "failed" and risk_report.get("score") is not None:
        analysis_status = "incomplete"

    checks = {
        "manifest": {
            "status": "failed"
            if not package.present or not package.valid_json
            else package.status,
            "present": package.present,
            "valid_json": package.valid_json,
        },
        "scripts": {
            "status": scripts.status,
            "script_count": script_dict.get("script_count", 0),
            "finding_count": script_dict.get("finding_count", 0),
        },
        "vulnerability_scan": {
            "status": scan.status,
            "dependencies_checked": scan.dependencies_checked,
            "vulnerability_count": len(vulnerabilities),
        },
        "risk": {
            "status": "success" if risk_report.get("score") is not None else "failed",
            "score": risk_report.get("score"),
            "level": risk_report.get("level"),
        },
    }

    warnings = list(package.warnings) + list(scripts.warnings) + list(scan.warnings) + list(extra_warnings)
    errors = list(package.errors) + list(scripts.errors) + list(scan.errors)
    # De-duplicate while preserving order.
    warnings = list(dict.fromkeys(str(item) for item in warnings))
    errors = list(dict.fromkeys(str(item) for item in errors))

    dependencies = package_dict.get("dependencies") or []
    unresolved = [
        dep
        for dep in dependencies
        if dep.get("registry") and not dep.get("resolved_version")
    ]
    non_registry = [dep for dep in dependencies if not dep.get("registry", True)]

    indicators_by_category: dict[str, list[dict[str, Any]]] = {}
    for finding in findings:
        indicators_by_category.setdefault(str(finding.get("category", "other")), []).append(finding)
    malicious = [finding for finding in findings if _is_malicious_finding(finding)]

    risk_level = risk_report.get("level")
    if risk_level not in RISK_LEVELS:
        risk_level = "unknown"
    score = risk_report.get("score")

    report: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "report_type": "package_security_analysis",
        "generated_at": finished_text,
        "tool": {
            "name": ENGINE_NAME,
            "version": ENGINE_VERSION,
            "engine": "static-analysis",
            "analysis_mode": "static-only",
        },
        "package": package_dict,
        "analysis": {
            "status": analysis_status,
            "result_kind": result_kind,
            "started_at": started_text,
            "finished_at": finished_text,
            "duration_ms": duration_ms,
            "checks": checks,
            "warnings": warnings,
            "errors": errors,
            "limitations": _limitations(scan.status, package),
        },
        "dependencies": {
            "direct": list(package_dict.get("direct_dependencies") or []),
            "transitive": list(package_dict.get("transitive_dependencies") or []),
            "all": dependencies,
            "counts": package_dict.get("counts", {}),
            "unresolved": unresolved,
            "non_registry": non_registry,
        },
        "vulnerabilities": {
            "scan_status": scan.status,
            "status": scan.status,
            "vulnerabilities": vulnerabilities,
            "count": len(vulnerabilities),
            "counts_by_severity": scan_dict.get("counts_by_severity", {}),
            "skipped": scan_dict.get("skipped", []),
            "excluded": scan_dict.get("excluded", []),
            "details_unavailable": scan_dict.get("details_unavailable", []),
            "errors": scan_dict.get("errors", []),
            "warnings": scan_dict.get("warnings", []),
            "scanned_at": scan_dict.get("scanned_at"),
        },
        "suspicious_scripts": {
            "status": scripts.status,
            "scripts_analyzed": script_dict.get("scripts_analyzed", []),
            "script_count": script_dict.get("script_count", 0),
            "findings": findings,
            "count": len(findings),
            "core_finding_count": script_dict.get("core_finding_count", 0),
            "findings_by_severity": script_dict.get("findings_by_severity", {}),
            "warnings": script_dict.get("warnings", []),
            "errors": script_dict.get("errors", []),
            "static_analysis_only": True,
            "scripts_executed": False,
        },
        "security_indicators": {
            "known_malicious_indicators": len(malicious),
            "by_category": {
                category: len(items)
                for category, items in sorted(indicators_by_category.items())
            },
            "malicious": malicious,
            "code_execution": indicators_by_category.get("code_execution", []),
            "download_execution": indicators_by_category.get("download_execution", []),
            "data_exfiltration": indicators_by_category.get("data_exfiltration", []),
            "credential_access": indicators_by_category.get("credential_access", []),
            "persistence": indicators_by_category.get("persistence", []),
            "system_execution": indicators_by_category.get("system_execution", []),
            "filesystem_modification": indicators_by_category.get("filesystem_modification", []),
            "destructive_operation": indicators_by_category.get("destructive_operation", []),
            "binary_execution": indicators_by_category.get("binary_execution", []),
            "obfuscation": indicators_by_category.get("obfuscation", []),
            "network_access": indicators_by_category.get("network_access", []),
            "environment_access": indicators_by_category.get("environment_access", []),
        },
        "risk": risk_report,
        "recommendation": risk_report.get("recommendation")
        or "Review the report before installation.",
        "data_completeness": {
            "manifest": bool(package.present and package.valid_json),
            "lockfile": bool(package.lockfile_present and package.lockfile_valid),
            "dependencies_resolved": all(
                dep.get("resolved_version")
                for dep in dependencies
                if dep.get("registry")
            )
            if any(dep.get("registry") for dep in dependencies)
            else True,
            "vulnerability_scan": scan.status in {"ok", "skipped"},
            "script_analysis": scripts.status in {"success", "no_scripts"},
            "score_available": score is not None,
            "confidence": _confidence(
                analysis_status=analysis_status,
                scan_status=scan.status,
                package_status=package.status,
                script_status=scripts.status,
                score_available=score is not None,
            ),
            "missing_data": _missing_data_items(package, scan, scripts, risk_report),
        },
        "metadata": {
            "engine": {
                "name": ENGINE_NAME,
                "version": ENGINE_VERSION,
                "schema_version": SCHEMA_VERSION,
            },
            "options": {
                "include_dev_dependencies": include_dev,
                "osv_base_url": osv_base_url,
                "osv_timeout_seconds": osv_timeout_seconds,
                "osv_retries": osv_retries,
            },
            "scoring_config": (risk_config.to_dict() if risk_config is not None and hasattr(risk_config, "to_dict") else None),
            "risk_level_labels": {level: RISK_LEVEL_LABELS.get(level, level) for level in RISK_LEVELS},
            "scan_statuses": {status: status for status in SCAN_STATUSES},
            "generated_by": "InstallJail risk_engine",
        },
    }
    return report


def report_to_json(report: Mapping[str, Any], *, indent: int | None = 2) -> str:
    import json

    return json.dumps(report, indent=indent, sort_keys=False, default=str)