from uuid import UUID

from fastapi import APIRouter, Request

from ..database.repository import Database, get, page, result
from ..models.analysis import Job
from ..schemas.common import Limit, Offset
from ..schemas.request import Create
from ..schemas.response import Accepted, JobInfo, JobStatus, Page, Unified
from ..schemas.worker import Analyze
from ..services import worker_service
from ..services.analysis_service import cancel, create

router = APIRouter()


@router.post("/analyze", status_code=202, response_model=Accepted)
def enqueue(body: Analyze, db: Database):
    return worker_service.enqueue(db, body)


@router.get("/jobs/{job_id}", response_model=JobStatus)
def poll(job_id: UUID, request: Request, db: Database):
    return worker_service.poll(db, request.app.state.config, job_id)


@router.post("/analysis", status_code=202, response_model=JobInfo)
def start(body: Create, request: Request):
    return create(request.app.state.workers, body.package_id)


@router.get("/analysis", response_model=Page[JobInfo])
def history(db: Database, limit: Limit = 20, offset: Offset = 0):
    return page(db, Job, offset, limit)


@router.get("/analysis/{analysis_id}", response_model=JobInfo)
@router.get("/analysis/{analysis_id}/status", response_model=JobInfo)
def status(analysis_id: UUID, db: Database):
    return get(db, Job, analysis_id)


@router.post("/analysis/{analysis_id}/cancel", response_model=JobInfo)
def stop(analysis_id: UUID, db: Database):
    return cancel(db, analysis_id)


@router.get("/analysis/{analysis_id}/report", response_model=Unified)
def report(analysis_id: UUID, db: Database):
    return result(db, analysis_id)
