from uuid import UUID

from fastapi import APIRouter, Request, Response, UploadFile

from ..database.repository import Database, get, page
from ..models.package import Package
from ..schemas.common import Limit, Offset
from ..schemas.response import PackageInfo, Page
from ..services.upload_service import upload

router = APIRouter()


@router.post("/packages/upload", status_code=201, response_model=PackageInfo)
def receive(request: Request, file: UploadFile, response: Response):
    state = request.app.state
    item, duplicate = upload(file, state.config, state.db)
    if duplicate:
        response.status_code = 200
        response.headers["X-Duplicate"] = "true"
    return item


@router.get("/packages", response_model=Page[PackageInfo])
def packages(db: Database, limit: Limit = 20, offset: Offset = 0):
    return page(db, Package, offset, limit)


@router.get("/packages/{package_id}", response_model=PackageInfo)
def package(package_id: UUID, db: Database):
    return get(db, Package, package_id)
