from fastapi import HTTPException

from ..database.database import now
from ..database.repository import add, get, transition
from ..models.analysis import Job
from ..models.package import Package


def create(workers, key):
    with workers.db.begin() as db:
        package = get(db, Package, key)
        if package.package_type == "npm":
            raise HTTPException(409, "Registry packages must use /api/v1/analyze")
        job = add(
            db, Job(package_id=package.package_id, integration_modes=workers.modes)
        )
    workers.jobs.submit(workers.run, job.analysis_id)
    return job


def cancel(db, key):
    if not transition(
        db, str(key), ["QUEUED", "RUNNING"], status="CANCELLED", completed_at=now()
    ):
        get(db, Job, key)
        raise HTTPException(409, "Analysis already terminal")
    return get(db, Job, key)
