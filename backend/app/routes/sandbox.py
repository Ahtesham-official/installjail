from uuid import UUID

from fastapi import APIRouter, Request

from ..database.repository import Database, add, result
from ..models.report import Telemetry
from ..schemas.common import Behavior
from ..schemas.request import Events, Execution

router = APIRouter()


@router.get("/sandbox/status")
def status(request: Request) -> dict[str, str]:
    return {"integration_mode": request.app.state.workers.modes["sandbox"]}


@router.get("/sandbox/{analysis_id}", response_model=Behavior)
def observations(analysis_id: UUID, db: Database):
    return result(db, analysis_id)["sandbox_results"]


def store(db, body, kind):
    row = add(db, Telemetry(kind=kind, payload=body.model_dump(exclude={"error"})))
    return {"receipt_id": row.id}


@router.post("/sandbox/results", status_code=201)
def results(body: Execution, db: Database) -> dict[str, str]:
    return store(db, body, "results")


@router.post("/sandbox/events", status_code=201)
def events(body: Events, db: Database) -> dict[str, str]:
    return store(db, body, "events")
