import logging

from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException

logger = logging.getLogger(__name__)


def error(request, code, message):
    return JSONResponse(
        {"error": {"code": code, "message": message, "request_id": request.state.id}},
        status_code=code,
        headers={"X-Request-ID": request.state.id},
    )


def register(app):
    @app.exception_handler(HTTPException)
    async def http(request, exc):
        return error(request, exc.status_code, exc.detail)

    @app.exception_handler(RequestValidationError)
    async def invalid(request, exc):
        return error(request, 422, "Invalid request parameters or body")

    @app.exception_handler(SQLAlchemyError)
    async def database(request, exc):
        logger.error("database failure %s", request.state.id)
        return error(request, 503, "Database error")
