import logging
import tempfile

from fastapi import APIRouter, Request, Response
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from ..core.config import VERSION
from ..schemas.response import Health

router = APIRouter()


@router.get("/health")
@router.get("/api/v1/health")
@router.get("/api/v1/health/ready")
def health(request: Request, response: Response) -> Health:
    state = request.app.state
    database = storage = False
    try:
        with state.db() as db:
            db.execute(text("SELECT 1 FROM packages LIMIT 1"))
        database = True
    except SQLAlchemyError:
        logging.getLogger(__name__).error("Database probe failed")
    try:
        for path in (state.config.upload_dir, state.config.report_dir):
            with tempfile.TemporaryFile(dir=path) as f:
                f.write(b"x")
        storage = True
    except OSError:
        logging.getLogger(__name__).error("Storage probe failed")
    modes = state.workers.modes
    ok = database and storage and "unavailable" not in modes.values()
    if not ok and request.url.path.endswith("/ready"):
        response.status_code = 503
    return Health(
        status="ok" if ok else "degraded",
        version=VERSION,
        database=database,
        storage=storage,
        **modes,
    )
