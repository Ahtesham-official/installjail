from ..database.database import now, uid
from ..database.repository import add, transition
from ..models.report import Report
from ..schemas.response import PackageInfo, Unified


def build(job, risk, sandbox, duration, *, package_hash=None):
    parts = [risk, sandbox]
    status = (
        "COMPLETED"
        if all(p.status == "success" for p in parts)
        else "PARTIAL"
        if any(p.status in ("success", "partial") for p in parts)
        else "FAILED"
    )
    return Unified(
        report_id=uid(),
        analysis_id=job.analysis_id,
        package_id=job.package_id,
        package_metadata=PackageInfo.model_validate(job.package),
        sha256=package_hash or job.package.sha256,
        analysis_status=status,
        risk_engine_results=risk,
        sandbox_results=sandbox,
        overall_assessment="INCONCLUSIVE",
        findings=risk.findings + sandbox.findings,
        recommendations=risk.recommendations + sandbox.recommendations,
        warnings=risk.warnings + sandbox.warnings,
        integration_modes=job.integration_modes,
        is_mock="mock" in job.integration_modes.values(),
        created_at=now(),
        analysis_duration=duration,
    )


def publish(factory, directory, r):
    try:
        with factory.begin() as db:
            save(db, directory, r)
    except Exception:
        (directory / (r.report_id + ".json")).unlink(missing_ok=True)
        raise


def save(db, directory, r, *, error=None):
    """Store a report inside the caller's transaction, conditional on a live job."""
    target = directory / (r.report_id + ".json")
    temp = target.with_suffix(".tmp")
    try:
        if error is None and r.analysis_status != "COMPLETED":
            error = f"risk={r.risk_engine_results.status}, sandbox={r.sandbox_results.status}"
        if not transition(
            db,
            r.analysis_id,
            ["RUNNING"],
            status=r.analysis_status,
            progress=100,
            completed_at=r.created_at,
            error=error,
        ):
            return False
        data = r.model_dump(mode="json")
        add(
            db,
            Report(
                report_json=data,
                **{
                    k: data[k]
                    for k in (
                        "report_id",
                        "analysis_id",
                        "package_id",
                        "risk_engine_results",
                        "sandbox_results",
                        "overall_assessment",
                        "created_at",
                    )
                },
            ),
        )
        temp.write_text(r.model_dump_json(), encoding="utf8")
        temp.replace(target)
        return True
    finally:
        temp.unlink(missing_ok=True)
