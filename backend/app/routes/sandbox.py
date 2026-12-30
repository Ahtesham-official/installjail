import re
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request, Response

from ..database.repository import Database, add, result
from ..models.report import Telemetry
from ..schemas.common import Behavior
from ..schemas.request import Events, Execution
from ..schemas.worker import Assignment, WorkerExecution
from ..services import worker_service

router = APIRouter()


@router.get(
    "/sandbox/jobs/next",
    response_model=Assignment,
    responses={204: {"description": "Queue empty"}},
)
def next_job(request: Request, db: Database):
    if not request.state.worker:
        raise HTTPException(401, "Worker authentication required")
    assignment = worker_service.claim(
        db, request.app.state.config, request.state.worker
    )
    return assignment or Response(status_code=204)


@router.get("/sandbox/status")
def status(request: Request) -> dict[str, str]:
    return {"integration_mode": request.app.state.workers.modes["sandbox"]}


@router.get("/sandbox/{analysis_id}", response_model=Behavior)
def observations(analysis_id: UUID, db: Database):
    return result(db, analysis_id)["sandbox_results"]


def store(db, body, kind):
    row = add(db, Telemetry(kind=kind, payload=body.model_dump(exclude={"error"})))
    return {"receipt_id": row.id}


class Standalone(Execution):
    job_id: str | None = None


@router.post("/sandbox/results", status_code=201)
def results(
    body: WorkerExecution | Standalone, request: Request, db: Database
) -> dict[str, str]:
    if request.state.worker:
        if not isinstance(body, WorkerExecution):
            raise HTTPException(422, "Invalid worker execution report")
        return worker_service.submit(
            db, request.app.state.config, request.state.worker, body
        )
    # Standalone PackageExecutor runs generate 12 hex characters. Backend
    # assignments are always UUIDs and must never fall back to telemetry.
    if body.job_id is not None and not re.fullmatch(r"[0-9a-f]{12}", body.job_id):
        raise HTTPException(403, "Worker authentication required")
    return store(db, Execution.model_validate(body.model_dump()), "results")


@router.post("/sandbox/events", status_code=201)
def events(body: Events, db: Database) -> dict[str, str]:
    return store(db, body, "events")
