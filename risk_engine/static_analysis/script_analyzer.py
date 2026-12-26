"""Static analysis of npm lifecycle scripts.

This module never runs npm scripts, shell commands, or package code. It only
reads script strings from package.json and applies regex rules.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping

from ..config import DEFAULT_SCRIPT_MAX_LENGTH
from ..static_analysis.package_analyzer import CORE_LIFECYCLE_SCRIPTS, PackageAnalysis
from ..detection.suspicious_patterns import ScriptFinding, detect_script_findings


@dataclass(frozen=True)
class ScriptInfo:
    name: str
    is_core_lifecycle: bool
    length: int
    finding_count: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "is_core_lifecycle": self.is_core_lifecycle,
            "length": self.length,
            "finding_count": self.finding_count,
        }


@dataclass
class ScriptAnalysis:
    scripts: tuple[ScriptInfo, ...] = ()
    findings: tuple[ScriptFinding, ...] = ()
    status: str = "no_scripts"
    warnings: tuple[str, ...] = ()
    errors: tuple[str, ...] = ()
    analyzed_length: int = 0
    truncated_scripts: tuple[str, ...] = ()

    @property
    def has_findings(self) -> bool:
        return bool(self.findings)

    @property
    def core_findings(self) -> tuple[ScriptFinding, ...]:
        return tuple(item for item in self.findings if item.is_core_lifecycle)

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "scripts_analyzed": [item.to_dict() for item in self.scripts],
            "script_count": len(self.scripts),
            "findings": [item.to_dict() for item in self.findings],
            "finding_count": len(self.findings),
            "core_finding_count": len(self.core_findings),
            "findings_by_severity": _count_severities(self.findings),
            "warnings": list(self.warnings),
            "errors": list(self.errors),
            "static_analysis_only": True,
            "scripts_executed": False,
            "analyzed_length": self.analyzed_length,
            "truncated_scripts": list(self.truncated_scripts),
        }


def _count_severities(findings: Iterable[ScriptFinding]) -> dict[str, int]:
    counts = {"CRITICAL": 0, "HIGH": 0, "MODERATE": 0, "LOW": 0, "UNKNOWN": 0}
    for finding in findings:
        counts[finding.severity] = counts.get(finding.severity, 0) + 1
    return counts


def analyze_script_text(
    script_name: str,
    script: str,
    *,
    is_core_lifecycle: bool = False,
    max_length: int = DEFAULT_SCRIPT_MAX_LENGTH,
) -> tuple[list[ScriptFinding], bool]:
    """Run static rules over one script body.

    Returns findings and whether the input was truncated. The script is never
    executed or evaluated.
    """

    if not isinstance(script, str):
        raise TypeError("script must be a string")
    truncated = len(script) > max_length
    analyzed = script[:max_length] if truncated else script
    findings = detect_script_findings(
        script_name,
        analyzed,
        is_core_lifecycle=is_core_lifecycle,
    )
    return findings, truncated


def analyze_scripts(
    manifest: Mapping[str, Any] | PackageAnalysis,
    *,
    max_length: int = DEFAULT_SCRIPT_MAX_LENGTH,
    include_additional_scripts: bool = True,
) -> ScriptAnalysis:
    """Analyze all npm scripts in a manifest, with lifecycle emphasis.

    Core lifecycle scripts are preinstall, install, postinstall, and prepare.
    Additional npm lifecycle hooks are analyzed as well by default because they
    can run during pack/publish or other install flows.
    """

    warnings: list[str] = []
    errors: list[str] = []
    truncated_scripts: list[str] = []

    if isinstance(manifest, PackageAnalysis):
        scripts: dict[str, Any] = dict(manifest.scripts)
        if manifest.errors:
            errors.extend(manifest.errors)
    elif isinstance(manifest, Mapping):
        scripts = manifest.get("scripts", {})
        if not isinstance(scripts, dict):
            return ScriptAnalysis(
                status="failed",
                errors=("The 'scripts' field is not an object.",),
            )
    else:
        return ScriptAnalysis(
            status="failed",
            errors=("Unsupported manifest type for script analysis.",),
        )

    if not scripts:
        return ScriptAnalysis(status="no_scripts", warnings=tuple(warnings))

    analyzed_scripts: list[ScriptInfo] = []
    findings: list[ScriptFinding] = []
    for raw_name, raw_script in scripts.items():
        name = str(raw_name)
        is_core = name in CORE_LIFECYCLE_SCRIPTS
        if not is_core and not include_additional_scripts:
            continue
        if not isinstance(raw_script, str):
            warnings.append(f"Script '{name}' is not a string and was skipped.")
            continue
        if not raw_script.strip():
            analyzed_scripts.append(
                ScriptInfo(name=name, is_core_lifecycle=is_core, length=0, finding_count=0)
            )
            continue
        script_findings, truncated = analyze_script_text(
            name,
            raw_script,
            is_core_lifecycle=is_core,
            max_length=max_length,
        )
        if truncated:
            truncated_scripts.append(name)
            warnings.append(
                f"Script '{name}' exceeds the analysis limit and was truncated; review it manually."
            )
        findings.extend(script_findings)
        analyzed_scripts.append(
            ScriptInfo(
                name=name,
                is_core_lifecycle=is_core,
                length=len(raw_script),
                finding_count=len(script_findings),
            )
        )

    findings.sort(
        key=lambda item: (
            -({"CRITICAL": 5, "HIGH": 4, "MODERATE": 3, "LOW": 2, "UNKNOWN": 1}.get(item.severity, 0)),
            -item.priority,
            item.rule_id,
            item.line,
        )
    )

    status = "partial" if warnings or errors else "success"
    if not analyzed_scripts:
        status = "no_scripts"

    return ScriptAnalysis(
        scripts=tuple(analyzed_scripts),
        findings=tuple(findings),
        status=status,
        warnings=tuple(warnings),
        errors=tuple(errors),
        analyzed_length=sum(item.length for item in analyzed_scripts),
        truncated_scripts=tuple(truncated_scripts),
    )