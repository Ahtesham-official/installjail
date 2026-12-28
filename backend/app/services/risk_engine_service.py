from pathlib import Path

from ..core.config import Mode, Settings
from ..core.security import inspect_package
from ..schemas.common import Risk


def mode(c: Settings) -> Mode:
    if c.risk_engine_mode == "real":
        try:
            from risk_engine import analyze_package_json
        except ImportError:
            return "unavailable"
        if not callable(analyze_package_json):
            return "unavailable"
    return c.risk_engine_mode


def analyze(path: Path, fmt: str, c: Settings) -> Risk:
    if c.risk_engine_mode == "mock":
        return Risk(
            status="success",
            integration_mode="mock",
            warnings=["Mock risk engine. No scan performed."],
        )
    from risk_engine import analyze_package_json

    text, _ = inspect_package(path, fmt, c)
    if not text:
        raise ValueError("npm manifest required")
    data = analyze_package_json(text, osv_enabled=False)
    analysis = data["analysis"]
    score = data["risk"]
    status = analysis["status"]
    return Risk(
        status="partial" if status == "incomplete" else status,
        integration_mode="real",
        risk_score=score["score"],
        classification=score["level"],
        findings=data["suspicious_scripts"]["findings"],
        warnings=analysis["warnings"] + analysis["errors"] + analysis["limitations"],
        recommendations=[data["recommendation"]],
        evidence={
            "risk": score,
            "analysis": analysis,
            "completeness": data["data_completeness"],
        },
    )
