import json
import logging
import os
from contextlib import asynccontextmanager
from threading import Event, Thread

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text, update
from sqlalchemy.exc import SQLAlchemyError
from starlette.concurrency import run_in_threadpool

from .config import settings
from .db import SessionLocal
from .models import Job, utcnow
from .routes import accounts, collaboration, data, experiments, models, operations
from .operations import scheduled_operations
from .services import seed_demo
from .retention import scheduled_cleanup
from .maintenance import router as maintenance_router

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_):
    if not settings().broker_url:
        with SessionLocal.begin() as db:
            db.execute(update(Job).where(Job.status.in_(["queued", "running"])).values(
                status="failed", finished_at=utcnow(),
                error="The service restarted before this job finished. Retry to submit it again."
            ))
    if settings().seed_demo:
        if settings().demo_bundle:
            from .demo_bundle import install_demo_bundle

            await run_in_threadpool(install_demo_bundle, settings().demo_bundle)
        else:
            await run_in_threadpool(seed_demo)
    stop = Event()
    monitoring = Thread(target=scheduled_operations, args=(stop,), daemon=True, name="monitoring")
    monitoring.start()
    cleanup = None
    if settings().automatic_retention:
        cleanup = Thread(target=scheduled_cleanup, args=(stop, settings().retention_interval_seconds),
                         daemon=True, name="retention")
        cleanup.start()
    try:
        yield
    finally:
        stop.set()
        await run_in_threadpool(monitoring.join, 10)
        if cleanup is not None:
            await run_in_threadpool(cleanup.join, 10)


class BodyLimit:
    def __init__(self, app, limit):
        self.app, self.limit = app, limit

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] not in {"POST", "PUT", "PATCH"}:
            return await self.app(scope, receive, send)
        headers = dict(scope["headers"])
        length = headers.get(b"content-length", b"")
        if length.isdigit() and int(length) > self.limit:
            return await JSONResponse({"detail": "Request body exceeds the configured limit."}, 413)(scope, receive, send)
        count = 0

        async def limited_receive():
            nonlocal count
            message = await receive()
            count += len(message.get("body", b""))
            if count > self.limit:
                raise HTTPException(413, "Request body exceeds the configured limit.")
            return message

        await self.app(scope, limited_receive, send)


app = FastAPI(title="ModelForge AI", version="0.1.0", lifespan=lifespan,
              docs_url="/api/docs", openapi_url="/api/openapi.json", redoc_url="/api/redoc")
app.include_router(maintenance_router, prefix="/api")
app.add_middleware(BodyLimit, limit=settings().max_upload_mb * 1024 * 1024 + 65536)
app.add_middleware(CORSMiddleware, allow_origins=[origin.strip() for origin in settings().cors_origins.split(",")],
                   allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
                   allow_headers=["Authorization", "Content-Type", "X-API-Key"])


@app.middleware("http")
async def protect_response(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Content-Security-Policy"] = "frame-ancestors 'none'; base-uri 'self'; object-src 'none'"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(RequestValidationError)
async def validation_error(_request: Request, error: RequestValidationError):
    issues = [{"loc": item["loc"], "type": item["type"], "msg": item["msg"]} for item in error.errors()]
    return JSONResponse({"detail": issues}, 422)


@app.exception_handler(SQLAlchemyError)
async def database_error(request: Request, error: SQLAlchemyError):
    route = request.scope.get("route")
    logger.error("%s", json.dumps({"event": "database.request_failed", "route": getattr(route, "path", None),
                                   "error_type": type(error).__name__}))
    return JSONResponse({"detail": "The datastore could not complete the request."}, 503)


@app.get("/api/health")
def health():
    with SessionLocal() as db:
        db.execute(text("SELECT 1"))
    return {"status": "operational", "database": "connected", "profile": settings().profile}


@app.get("/api/runtime")
def runtime():
    return {"revision": os.getenv("RENDER_GIT_COMMIT", "local"), "profile": settings().profile,
            "isolated_training": settings().isolate_training, "max_rows": settings().max_rows,
            "upload_mb": settings().max_upload_mb, "max_total_storage_mb": settings().max_total_storage_mb,
            "lightgbm": "disabled pending upstream security fix", "monitoring_channel": "in-app"}


for routes in (accounts, data, experiments, models, collaboration, operations):
    app.include_router(routes.router, prefix="/api")
