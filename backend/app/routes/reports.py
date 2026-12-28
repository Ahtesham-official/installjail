from uuid import UUID

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from ..database.repository import Database, get, page
from ..models.report import Report
from ..schemas.common import Limit, Offset
from ..schemas.response import Page, Unified

router = APIRouter()


@router.get("/reports", response_model=Page[Unified])
def history(db: Database, limit: Limit = 20, offset: Offset = 0):
    return page(db, Report, offset, limit)


@router.get("/reports/{report_id}", response_model=Unified)
def fetch(report_id: UUID, db: Database):
    return get(db, Report, report_id).report_json


@router.get("/reports/{report_id}/download", response_model=Unified)
def download(report_id: UUID, db: Database):
    return JSONResponse(
        fetch(report_id, db),
        headers={"Content-Disposition": f'attachment; filename="{report_id}.json"'},
    )
