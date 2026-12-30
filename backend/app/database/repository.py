from typing import Annotated

from fastapi import Depends, HTTPException, Request
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from ..models.analysis import Job, WorkerTask
from ..models.package import Package
from ..models.report import Report
from .database import now


def database(request: Request):
    with request.app.state.db.begin() as db:
        yield db


Database = Annotated[Session, Depends(database, scope="function")]


def get(db, model, key):
    item = db.get(model, str(key))
    if item is None:
        raise HTTPException(404, model.__name__ + " not found")
    return item


def add(db, item):
    db.add(item)
    db.flush()
    return item


def remove(db, model, key):
    db.delete(get(db, model, key))


def page(db, model, offset, limit):
    order = Package.uploaded_at if model is Package else model.created_at
    rows = db.scalars(
        select(model)
        .order_by(order.desc(), *model.__table__.primary_key)
        .offset(offset)
        .limit(limit)
    )
    return {
        "total": db.scalar(select(func.count()).select_from(model)),
        "offset": offset,
        "limit": limit,
        "items": [r.report_json if model is Report else r for r in rows],
    }


def transition(db, key, states, *, direct_only=False, **values):
    statement = update(Job).where(Job.analysis_id == key, Job.status.in_(states))
    if direct_only:
        statement = statement.where(
            Job.analysis_id.not_in(select(WorkerTask.analysis_id))
        )
    return db.execute(statement.values(**values)).rowcount


def recover(db):
    db.execute(
        update(Job)
        .where(Job.status.in_(["RUNNING", "QUEUED"]))
        .where(Job.analysis_id.not_in(select(WorkerTask.analysis_id)))
        .values(status="FAILED", error="Worker interrupted", completed_at=now())
    )


def result(db, key):
    job = get(db, Job, key)
    if not job.report:
        raise HTTPException(409, "Report unavailable for " + job.status)
    return job.report.report_json
