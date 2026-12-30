from time import time

from fastapi import HTTPException
from sqlalchemy import select, text, update
from sqlalchemy.orm import joinedload

from ..database.database import now, uid
from ..database.repository import add
from ..models.analysis import Job, WorkerTask
from ..models.package import Package
from ..models.report import Telemetry
from ..schemas.common import Risk
from ..schemas.worker import Analyze, WorkerExecution
from . import report_service, sandbox_service


def enqueue(db, spec: Analyze):
    # Existing uploads have non-null, unique storage and digest columns. Registry
    # requests have no file. Use a disjoint internal key, never a synthetic digest.
    reference = "npm:" + uid()
    package = add(
        db,
        Package(
            original_filename=f"{spec.package_name}@{spec.version}",
            package_type="npm",
            storage=reference,
            file_size=0,
            sha256=reference,
        ),
    )
    job = add(
        db,
        Job(
            package_id=package.package_id,
            integration_modes={"risk_engine": "unavailable", "sandbox": "worker"},
        ),
    )
    add(db, WorkerTask(analysis_id=job.analysis_id, **spec.model_dump()))
    return {"job_id": job.analysis_id, "status": job.status}


def expire(db, config, timestamp):
    expired = select(WorkerTask.analysis_id).where(WorkerTask.expires_at <= timestamp)
    running = update(Job).where(Job.status == "RUNNING")
    exhausted = expired.where(WorkerTask.attempts >= config.worker_max_attempts)
    db.execute(
        running.where(Job.analysis_id.in_(exhausted)).values(
            status="FAILED",
            completed_at=now(),
            error="Worker lease expired. Attempt limit reached.",
        )
    )
    db.execute(
        running.where(Job.analysis_id.in_(expired)).values(
            status="QUEUED", progress=0, started_at=None, error=None
        )
    )
    db.execute(
        update(WorkerTask)
        .where(WorkerTask.expires_at <= timestamp)
        .values(owner=None, expires_at=None)
    )


def claim(db, config, owner):
    # Acquire SQLite's writer reservation *before* choosing a row. This also
    # serializes reassignments against cancellation and result publication.
    db.execute(text("BEGIN IMMEDIATE"))
    timestamp = time()
    expire(db, config, timestamp)
    task = db.scalar(
        select(WorkerTask)
        .join(Job)
        .where(Job.status == "QUEUED")
        .order_by(Job.created_at, Job.analysis_id)
        .limit(1)
    )
    if task is None:
        return None
    job = task.job
    job.status, job.progress, job.started_at = "RUNNING", 10, now()
    # The executor echoes only job_id. Rotate it on every retry so even a
    # delayed callback from the same credential cannot finish a newer lease.
    task.assignment_id = uid() if task.attempts else job.analysis_id
    task.attempts += 1
    task.owner = owner
    task.expires_at = timestamp + config.worker_lease_seconds
    return {
        "job_id": task.assignment_id,
        "package_name": task.package_name,
        "version": task.version,
    }


def poll(db, config, key):
    deadline = db.scalar(
        select(WorkerTask.expires_at).where(WorkerTask.analysis_id == str(key))
    )
    if deadline is not None and deadline <= time():
        expire(db, config, time())
    job = db.get(Job, str(key), options=[joinedload(Job.report)])
    if job is None:
        raise HTTPException(404, "Job not found")
    return {
        "job_id": job.analysis_id,
        "status": job.status,
        "progress": job.progress,
        "error": job.error,
        "report": job.report.report_json if job.report else None,
    }


def submit(db, config, owner, run: WorkerExecution):
    db.execute(text("BEGIN IMMEDIATE"))
    task = db.scalar(select(WorkerTask).where(WorkerTask.assignment_id == run.job_id))
    if task is None:
        if db.get(Job, run.job_id):
            raise HTTPException(409, "No current assignment for this job")
        raise HTTPException(404, "Assignment not found")
    job = task.job
    if job.status != "RUNNING" or task.expires_at is None or task.expires_at <= time():
        raise HTTPException(409, "Assignment expired or already closed")
    if task.owner != owner:
        raise HTTPException(403, "Assignment belongs to a different worker")

    payload = run.model_dump(
        mode="json", exclude={"error", "package_path", "azure_vm_id", "azure_region"}
    )
    payload["had_error"] = run.error is not None
    receipt = add(db, Telemetry(kind="worker_results", payload=payload))
    task.receipt_id = receipt.id
    task.expires_at = None
    task.owner = None

    sandbox = sandbox_service.behavior(run, "worker")
    sandbox.duration = (run.completed_at - run.started_at).total_seconds()
    sandbox.findings.extend(p.model_dump(mode="json") for p in run.suspicious_patterns)
    if run.error is not None:
        sandbox.warnings.append(
            "The executor reported an error. Check the worker logs."
        )
    elif run.exit_code and not run.timed_out:
        sandbox.warnings.append(f"Install command exited with code {run.exit_code}.")
    if (
        not any(event.event_type == "command_execution" for event in run.events)
        and sandbox.status == "success"
    ):
        sandbox.status = "partial"
        sandbox.warnings.append("No command execution event received")
    risk = Risk(
        status="unavailable",
        integration_mode="unavailable",
        warnings=[
            "Worker did not supply a package manifest. Static analysis unavailable."
        ],
    )
    report = report_service.build(
        job, risk, sandbox, sandbox.duration, package_hash=run.package_hash
    )
    # Only backend-authored messages go into the client-visible error field.
    error = ". ".join(sandbox.warnings) or risk.warnings[0]
    if not report_service.save(db, config.report_dir, report, error=error):
        raise HTTPException(409, "Assignment closed")
    return {"receipt_id": receipt.id}
