"""Configurable risk scoring with category caps, deduplication, and breakdowns."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterable, Mapping

from ..config import RISK_LEVEL_LABELS, RISK_LEVELS, SEVERITY_RANK

SEVERITIES = ("CRITICAL", "HIGH", "MODERATE", "LOW", "UNKNOWN")

DEFAULT_VULNERABILITY_WEIGHTS = {
    "CRITICAL": 40.0,
    "HIGH": 22.0,
    "MODERATE": 14.0,
    "LOW": 6.0,
    "UNKNOWN": 5.0,
}
DEFAULT_SCRIPT_WEIGHTS = {
    "CRITICAL": 45.0,
    "HIGH": 25.0,
    "MODERATE": 12.0,
    "LOW": 4.0,
    "UNKNOWN": 3.0,
}
DEFAULT_ANOMALY_WEIGHTS = {
    "CRITICAL": 40.0,
    "HIGH": 25.0,
    "MODERATE": 12.0,
    "LOW": 4.0,
    "UNKNOWN": 3.0,
}


@dataclass(frozen=True)
class RiskScoringConfig:
    vulnerability_weights: Mapping[str, float] = field(
        default_factory=lambda: dict(DEFAULT_VULNERABILITY_WEIGHTS)
    )
    script_weights: Mapping[str, float] = field(
        default_factory=lambda: dict(DEFAULT_SCRIPT_WEIGHTS)
    )
    anomaly_weights: Mapping[str, float] = field(
        default_factory=lambda: dict(DEFAULT_ANOMALY_WEIGHTS)
    )
    vulnerability_cap: float = 60.0
    script_cap: float = 70.0
    anomaly_cap: float = 25.0
    scan_error_penalty: float = 25.0
    scan_partial_penalty: float = 10.0
    non_core_script_weight: float = 0.75
    critical_floor: float = 85.0
    minimum_score: float = 0.0
    maximum_score: float = 100.0

    def weight_for(self, weights: Mapping[str, float], severity: str) -> float:
        key = str(severity or "UNKNOWN").upper()
        if key not in weights:
            key = "UNKNOWN"
        try:
            return float(weights.get(key, weights.get("UNKNOWN", 0.0)))
        except (TypeError, ValueError):
            return 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "vulnerability_weights": dict(self.vulnerability_weights),
            "script_weights": dict(self.script_weights),
            "anomaly_weights": dict(self.anomaly_weights),
            "vulnerability_cap": self.vulnerability_cap,
            "script_cap": self.script_cap,
            "anomaly_cap": self.anomaly_cap,
            "scan_error_penalty": self.scan_error_penalty,
            "scan_partial_penalty": self.scan_partial_penalty,
            "non_core_script_weight": self.non_core_script_weight,
            "critical_floor": self.critical_floor,
            "minimum_score": self.minimum_score,
            "maximum_score": self.maximum_score,
        }


def risk_level_for_score(score: float | None) -> str:
    if score is None:
        return "unknown"
    if score <= 20:
        return "low"
    if score <= 40:
        return "moderate"
    if score <= 60:
        return "medium"
    if score <= 80:
        return "high"
    return "critical"


def risk_level_label(level: str) -> str:
    return RISK_LEVEL_LABELS.get(level, level.title())


def _mapping(item: Any) -> Mapping[str, Any]:
    if isinstance(item, Mapping):
        return item
    if hasattr(item, "to_dict") and callable(item.to_dict):
        converted = item.to_dict()
        if isinstance(converted, Mapping):
            return converted
    raise TypeError("Expected a mapping or an object with to_dict()")


def _severity(item: Mapping[str, Any]) -> str:
    severity = item.get("severity", "UNKNOWN")
    text = str(severity or "UNKNOWN").upper()
    return text if text in SEVERITIES else "UNKNOWN"


def _dedupe_vulnerabilities(
    vulnerabilities: Iterable[Any],
) -> tuple[list[dict[str, Any]], int]:
    unique: dict[str, dict[str, Any]] = {}
    duplicates = 0
    for item in vulnerabilities:
        vuln = dict(_mapping(item))
        vulnerability_id = str(vuln.get("id") or "")
        if not vulnerability_id:
            continue
        existing = unique.get(vulnerability_id)
        if existing is None:
            unique[vulnerability_id] = vuln
            continue
        duplicates += 1
        if SEVERITY_RANK.get(_severity(vuln), 0) > SEVERITY_RANK.get(_severity(existing), 0):
            merged = dict(vuln)
            merged.setdefault("affected_packages", existing.get("affected_packages", []))
            unique[vulnerability_id] = merged
        else:
            merged = dict(existing)
            merged.setdefault("affected_packages", vuln.get("affected_packages", []))
            unique[vulnerability_id] = merged
    return list(unique.values()), duplicates


def _dedupe_anomalies(anomalies: Iterable[Any]) -> tuple[list[dict[str, Any]], int]:
    unique: dict[str, dict[str, Any]] = {}
    duplicates = 0
    for item in anomalies:
        anomaly = dict(_mapping(item))
        code = str(anomaly.get("code") or anomaly.get("id") or "")
        if not code:
            continue
        existing = unique.get(code)
        if existing is None:
            unique[code] = anomaly
            continue
        duplicates += 1
        if SEVERITY_RANK.get(_severity(anomaly), 0) > SEVERITY_RANK.get(_severity(existing), 0):
            unique[code] = anomaly
    return list(unique.values()), duplicates


def _suppress_script_finding(lower: Mapping[str, Any], kept: Mapping[str, Any]) -> bool:
    if lower.get("script") != kept.get("script") or lower.get("line") != kept.get("line"):
        return False
    if lower.get("rule_id") == kept.get("rule_id"):
        return False
    if lower.get("severity") == "CRITICAL" or kept.get("severity") == "CRITICAL":
        return lower.get("severity") != "CRITICAL" and kept.get("severity") != "CRITICAL"
    lower_priority = int(lower.get("priority", 0))
    kept_priority = int(kept.get("priority", 0))
    if lower_priority >= kept_priority:
        return False
    if lower.get("category") == kept.get("category"):
        return False
    generic = {"environment_access", "network_access", "obfuscation"}
    if lower.get("category") not in generic:
        return False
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
    return kept.get("category") in high_impact or kept.get("category") == "obfuscation"


def _dedupe_script_findings(
    findings: Iterable[Any],
) -> tuple[list[dict[str, Any]], int, int]:
    unique: dict[tuple[str, str, int, int], dict[str, Any]] = {}
    duplicates = 0
    ordered: list[dict[str, Any]] = []
    for item in findings:
        finding = dict(_mapping(item))
        key = (
            str(finding.get("script", "")),
            str(finding.get("rule_id", "")),
            int(finding.get("line", 0)),
            int(finding.get("column", 0)),
        )
        if key in unique:
            duplicates += 1
            continue
        unique[key] = finding
        ordered.append(finding)

    ordered.sort(
        key=lambda item: (
            -SEVERITY_RANK.get(_severity(item), 0),
            -int(item.get("priority", 0)),
            str(item.get("rule_id", "")),
            int(item.get("line", 0)),
        )
    )
    kept: list[dict[str, Any]] = []
    suppressed = 0
    for finding in ordered:
        if any(_suppress_script_finding(finding, existing) for existing in kept):
            suppressed += 1
            continue
        kept.append(finding)
    return kept, duplicates, suppressed


def _category_points(
    items: Iterable[Mapping[str, Any]],
    weights: Mapping[str, float],
    config: RiskScoringConfig,
) -> tuple[float, list[dict[str, Any]], int]:
    total = 0.0
    contributions: list[dict[str, Any]] = []
    unknown_weight = config.weight_for(weights, "UNKNOWN")
    for item in items:
        severity = _severity(item)
        points = config.weight_for(weights, severity)
        if points == 0.0 and severity != "UNKNOWN":
            points = unknown_weight
        contributions.append((item, severity, points))
        total += points
    return total, [
        {
            "item": item,
            "severity": severity,
            "points": points,
        }
        for item, severity, points in contributions
    ], len(contributions)


def _format_packages(vulnerabilities: Iterable[Mapping[str, Any]]) -> str:
    names: set[str] = set()
    for vuln in vulnerabilities:
        for package in vuln.get("affected_packages") or []:
            if isinstance(package, Mapping) and package.get("name"):
                names.add(str(package["name"]))
    if not names:
        return "the scanned dependencies"
    if len(names) == 1:
        return next(iter(names))
    return f"{len(names)} packages"


def _recommendation(level: str, scan_status: str) -> str:
    base = {
        "critical": "Do not install this package. Remove it, rotate any exposed credentials, and review the host for tampering.",
        "high": "Avoid installation until the findings are reviewed and remediated or the package is replaced.",
        "medium": "Install with caution, review the findings, and pin/verify dependencies before deployment.",
        "moderate": "Review the flagged items before production use; verify the unresolved scan results.",
        "low": "No significant risk was detected. Continue normal dependency verification.",
        "unknown": "Unable to determine risk because the package manifest or a required check failed.",
    }.get(level, "Review the findings before installation.")
    if scan_status == "error":
        base += " The OSV scan failed or timed out, so vulnerabilities are unverified; run the scan with network access or review manually."
    elif scan_status == "partial":
        base += " The OSV scan was partial; skipped or unverified dependencies require manual review."
    return base


def calculate_risk_score(
    vulnerabilities: Iterable[Any] = (),
    script_findings: Iterable[Any] = (),
    anomalies: Iterable[Any] = (),
    *,
    config: RiskScoringConfig | None = None,
    scan_status: str = "ok",
) -> dict[str, Any]:
    """Calculate a 0-100 risk score and a full breakdown.

    Vulnerabilities are deduplicated by ID, script findings by
    script/rule/line/column with overlap suppression, and anomalies by code.
    Category totals are capped to prevent one class of findings from dominating
    by repetition alone. Critical findings apply a configurable floor so a
    single remote-code-execution finding is not reported as merely medium.
    """

    scoring_config = config or RiskScoringConfig()
    vulns, vuln_duplicates = _dedupe_vulnerabilities(vulnerabilities)
    findings, finding_duplicates, finding_suppressed = _dedupe_script_findings(script_findings)
    anomaly_items, anomaly_duplicates = _dedupe_anomalies(anomalies)

    vulnerability_raw, vulnerability_contributions, vuln_count = _category_points(
        vulns, scoring_config.vulnerability_weights, scoring_config
    )
    script_raw, script_contributions, script_count = _category_points(
        findings, scoring_config.script_weights, scoring_config
    )
    anomaly_raw, anomaly_contributions, anomaly_count = _category_points(
        anomaly_items, scoring_config.anomaly_weights, scoring_config
    )

    # Non-core npm lifecycle hooks receive a configurable discount.
    discounted_script_contributions: list[dict[str, Any]] = []
    script_total = 0.0
    for contribution in script_contributions:
        item = contribution["item"]
        factor = 1.0 if item.get("is_core_lifecycle", False) else scoring_config.non_core_script_weight
        points = round(float(contribution["points"]) * factor, 4)
        contribution = dict(contribution)
        contribution["points"] = points
        contribution["weight_factor"] = factor
        discounted_script_contributions.append(contribution)
        script_total += points

    vulnerability_total = min(vulnerability_raw, scoring_config.vulnerability_cap)
    script_total = min(script_total, scoring_config.script_cap)
    anomaly_total = min(anomaly_raw, scoring_config.anomaly_cap)

    scan_penalty = 0.0
    if scan_status == "error":
        scan_penalty = scoring_config.scan_error_penalty
    elif scan_status == "partial":
        scan_penalty = scoring_config.scan_partial_penalty

    raw_score = (
        vulnerability_raw
        + script_raw
        + anomaly_raw
        + scan_penalty
    )
    critical_indicator = any(
        _severity(item) == "CRITICAL"
        for item in (*vulns, *findings, *anomaly_items)
    )
    floor_applied = False
    final_score = raw_score
    if critical_indicator and scoring_config.critical_floor > 0:
        if final_score < scoring_config.critical_floor:
            final_score = scoring_config.critical_floor
            floor_applied = True

    final_score = max(scoring_config.minimum_score, min(final_score, scoring_config.maximum_score))
    final_score = round(final_score + 1e-9, 2)
    if float(final_score).is_integer():
        final_score = int(final_score)
    level = risk_level_for_score(final_score)

    capped = (
        vulnerability_raw > scoring_config.vulnerability_cap
        or script_total > scoring_config.script_cap
        or anomaly_raw > scoring_config.anomaly_cap
    )
    reasons: list[str] = []
    if vulns:
        highest = max(vulns, key=lambda item: SEVERITY_RANK.get(_severity(item), 0))
        reasons.append(
            f"{len(vulns)} unique vulnerabilit{'y' if len(vulns) == 1 else 'ies'} "
            f"(highest: {highest.get('id')} {_severity(highest)}) in {_format_packages(vulns)}."
        )
    if findings:
        reasons.append(
            f"{len(findings)} deduplicated script finding(s) across "
            f"{len({item.get('script') for item in findings})} script(s)."
        )
    if anomaly_items:
        reasons.append(f"{len(anomaly_items)} package/analysis anomaly/anomalies were recorded.")
    if scan_penalty:
        reasons.append(
            f"OSV scan status '{scan_status}' adds {scan_penalty:g} unverified-scan points."
        )
    if capped:
        reasons.append(
            "Category caps were applied; repeated findings cannot exceed the configured per-category limits."
        )
    if floor_applied:
        reasons.append(
            f"A critical finding applies the configured {scoring_config.critical_floor:g}-point critical floor."
        )
    if not reasons:
        reasons.append("No vulnerabilities, script findings, or anomalies were reported.")

    contributions: list[dict[str, Any]] = []
    for contribution in vulnerability_contributions:
        item = contribution["item"]
        contributions.append(
            {
                "category": "vulnerability",
                "id": item.get("id"),
                "severity": contribution["severity"],
                "points": round(float(contribution["points"]), 4),
                "reason": (
                    f"{_severity(item)} vulnerability {item.get('id')} affects "
                    f"{_format_packages([item])}."
                ),
                "fixed_versions": item.get("fixed_versions") or [],
                "details_available": item.get("details_available", True),
            }
        )
    for contribution in discounted_script_contributions:
        item = contribution["item"]
        contributions.append(
            {
                "category": "script_finding",
                "id": item.get("rule_id"),
                "script": item.get("script"),
                "line": item.get("line"),
                "severity": contribution["severity"],
                "points": round(float(contribution["points"]), 4),
                "weight_factor": contribution.get("weight_factor", 1.0),
                "reason": (
                    f"{_severity(item)} {item.get('rule_name') or item.get('rule_id')} in "
                    f"'{item.get('script')}' at line {item.get('line')}."
                ),
            }
        )
    for contribution in anomaly_contributions:
        item = contribution["item"]
        contributions.append(
            {
                "category": "anomaly",
                "id": item.get("code"),
                "severity": contribution["severity"],
                "points": round(float(contribution["points"]), 4),
                "reason": f"{_severity(item)} anomaly {item.get('code')}: {item.get('message', '')}".strip(),
            }
        )

    malicious_indicators = [
        item
        for item in findings
        if _severity(item) == "CRITICAL"
        or (
            item.get("category") in {
                "code_execution",
                "download_execution",
                "data_exfiltration",
                "credential_access",
                "persistence",
                "system_execution",
                "destructive_operation",
                "binary_execution",
            }
            and _severity(item) == "HIGH"
            and float(item.get("confidence", 0.0)) >= 0.9
        )
    ]

    breakdown = {
        "score": final_score,
        "level": level,
        "level_label": risk_level_label(level),
        "raw_score": round(raw_score + 1e-9, 2),
        "capped_score": round(
            min(vulnerability_total, scoring_config.vulnerability_cap)
            + min(script_total, scoring_config.script_cap)
            + min(anomaly_total, scoring_config.anomaly_cap)
            + scan_penalty,
            2,
        ),
        "category_totals": {
            "vulnerabilities": round(vulnerability_total, 4),
            "script_findings": round(script_total, 4),
            "anomalies": round(anomaly_total, 4),
            "scan_unverified": round(scan_penalty, 4),
        },
        "category_raw_totals": {
            "vulnerabilities": round(vulnerability_raw, 4),
            "script_findings": round(script_raw, 4),
            "anomalies": round(anomaly_raw, 4),
        },
        "caps": {
            "vulnerabilities": scoring_config.vulnerability_cap,
            "script_findings": scoring_config.script_cap,
            "anomalies": scoring_config.anomaly_cap,
        },
        "cap_applied": capped,
        "critical_floor": scoring_config.critical_floor if critical_indicator else 0,
        "floor_applied": floor_applied,
        "scan_status": scan_status,
        "scan_unverified_penalty": scan_penalty,
        "contributions": contributions,
        "deduped": {
            "vulnerabilities": vuln_count,
            "script_findings": script_count,
            "anomalies": anomaly_count,
            "vulnerability_duplicates_removed": vuln_duplicates,
            "script_duplicates_removed": finding_duplicates,
            "script_findings_suppressed": finding_suppressed,
            "anomaly_duplicates_removed": anomaly_duplicates,
        },
        "malicious_indicators": [
            {
                "rule_id": item.get("rule_id"),
                "rule_name": item.get("rule_name"),
                "script": item.get("script"),
                "line": item.get("line"),
                "severity": _severity(item),
                "category": item.get("category"),
            }
            for item in malicious_indicators
        ],
        "reasons": reasons,
        "recommendation": _recommendation(level, scan_status),
        "config": scoring_config.to_dict(),
    }
    return breakdown


def calculate_risk_score_from_report(
    report: Mapping[str, Any],
    *,
    config: RiskScoringConfig | None = None,
) -> dict[str, Any]:
    """Recalculate a score from an existing report (useful for re-scoring)."""

    vulnerabilities = (report.get("vulnerabilities") or {}).get("vulnerabilities") or []
    findings = (report.get("suspicious_scripts") or {}).get("findings") or []
    anomalies = (report.get("package") or {}).get("anomalies") or []
    scan_status = (report.get("vulnerabilities") or {}).get("scan_status") or "ok"
    return calculate_risk_score(
        vulnerabilities,
        findings,
        anomalies,
        config=config,
        scan_status=scan_status,
    )