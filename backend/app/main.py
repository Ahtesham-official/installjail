import hashlib
import logging
import secrets
import sys
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .core.config import VERSION, Settings
from .core.exceptions import error, register
from .core.logging import configure
from .database.database import connect, uid
from .routes import analysis, health, reports, sandbox, upload
from .services.orchestration_service import Workers

logger = logging.getLogger(__name__)

sys.path.append(str(Path(__file__).resolve().parents[2]))


def create_app(c=None):
    c = c or Settings()
    token = c.api_token.get_secret_value()
    telemetry = c.telemetry_token.get_secret_value()
    workers = {}
    for secret in c.worker_tokens:
        value = secret.get_secret_value()
        if not value.strip() or value in (token, telemetry) or value in workers:
            raise ValueError(
                "Worker tokens must be nonempty, unique and separate from API and telemetry tokens"
            )
        workers[value] = hashlib.sha256(value.encode()).hexdigest()
    origins = c.allowed_origins
    if c.app_host not in ("127.0.0.1", "localhost", "::1") and not token:
        raise ValueError("API_TOKEN required for remote access")

    @asynccontextmanager
    async def lifespan(app):
        configure(c)
        for path in (c.upload_dir, c.report_dir):
            path.mkdir(parents=True, exist_ok=True)
        s = app.state
        s.config = c
        s.db = connect(c.database_url)
        s.workers = Workers(c, s.db)
        logger.info("started")
        try:
            yield
        finally:
            s.workers.close()
            s.db.kw["bind"].dispose()
            logger.info("stopped")

    app = FastAPI(title=c.app_name, version=VERSION, lifespan=lifespan)
    register(app)

    @app.middleware("http")
    async def guard(request: Request, call_next):
        request.state.id = uid()
        path = request.url.path
        required = token
        if (
            not token
            and request.client
            and request.client.host not in ("127.0.0.1", "::1", "testclient")
        ):
            return error(request, 403, "Loopback only")
        sandbox_path = path.rstrip("/")
        claim = sandbox_path == "/api/v1/sandbox/jobs/next"
        auth = request.headers.get("authorization", "").encode()
        request.state.worker = None
        if claim or sandbox_path in (
            "/api/v1/sandbox/results",
            "/api/v1/sandbox/events",
        ):
            for secret, identity in workers.items():
                if secrets.compare_digest(auth, ("Bearer " + secret).encode()):
                    request.state.worker = identity
            if request.state.worker:
                required = ""
            elif claim or not telemetry:
                if workers or claim:
                    return error(request, 401, "Worker authentication required")
                return error(request, 403, "Telemetry disabled")
            else:
                required = telemetry
        elif path in ("/health", "/api/v1/health", "/api/v1/health/ready"):
            required = ""
        if required and not secrets.compare_digest(
            auth,
            ("Bearer " + required).encode(),
        ):
            return error(request, 401, "Unauthorized")
        if request.headers.get("origin") and request.headers["origin"] not in origins:
            return error(request, 403, "Origin denied")
        if request.method == "POST":
            length = request.headers.get("content-length", "")
            if not length.isascii() or not length.isdigit() or len(length) > 16:
                return error(request, 411, "Content-Length required")
            if int(length) > c.max_upload_size_mb * 1048576 + 65536:
                return error(request, 413, "Request too large")
        try:
            response = await call_next(request)
        except Exception:
            logger.exception("request failed %s", request.state.id)
            return error(request, 500, "Internal error")
        response.headers["X-Request-ID"] = request.state.id
        if claim or path.startswith("/api/v1/jobs/"):
            response.headers["Cache-Control"] = "no-store"
        logger.info("%s %s %s", request.state.id, request.method, response.status_code)
        return response

    if not token:
        app.add_middleware(
            TrustedHostMiddleware,
            allowed_hosts=["localhost", "127.0.0.1", "testserver"],
        )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_methods=["GET", "POST"],
        allow_headers=["Authorization", "Content-Type"],
        expose_headers=["X-Request-ID", "X-Duplicate"],
    )
    app.include_router(health.router)
    for module in (upload, analysis, reports, sandbox):
        app.include_router(module.router, prefix="/api/v1")
    return app


app = create_app()
if __name__ == "__main__":
    import uvicorn

    settings = Settings()
    uvicorn.run(app, host=settings.app_host, port=settings.app_port, workers=1)
