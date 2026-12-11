import json
import logging
from datetime import UTC, datetime
from time import perf_counter
from uuid import uuid4

from database import get_db
from fastapi import Depends, FastAPI, Request, Response
from fastapi.responses import JSONResponse
from prometheus_client import (
    CONTENT_TYPE_LATEST,
    CollectorRegistry,
    Counter,
    Gauge,
    Histogram,
    generate_latest,
)
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

logger = logging.getLogger("duma.requests")
logger.setLevel(logging.INFO)
logger.propagate = False
logger.addHandler(logging.StreamHandler())

registry = CollectorRegistry()
requests = Counter(
    "duma_http_requests_total", "Completed HTTP requests", ["status"], registry=registry
)
errors = Counter("duma_http_errors_total", "HTTP 5xx responses", registry=registry)
duration = Histogram(
    "duma_http_request_duration_seconds", "HTTP response time", registry=registry
)
app_up = Gauge("duma_app_up", "API process is serving requests", registry=registry)
app_up.set(1)
database_ready = Gauge(
    "duma_database_ready", "Database returned SELECT 1", registry=registry
)
attendance = Counter(
    "duma_attendance_created_total", "Saved attendance records", registry=registry
)


def record_attendance():
    attendance.inc()


def probe_database(db: Session) -> bool:
    try:
        db.execute(select(1)).scalar_one()
    except SQLAlchemyError:
        database_ready.set(0)
        return False
    database_ready.set(1)
    return True


def install_observability(app: FastAPI):
    @app.middleware("http")
    async def record_request(request: Request, call_next):
        started = perf_counter()
        request_id = uuid4().hex
        try:
            response = await call_next(request)
        except SQLAlchemyError:
            request.state.failure_code = "database_error"
            response = JSONResponse({"detail": "Database unavailable"}, status_code=503)
        except Exception:
            request.state.failure_code = "internal_error"
            response = JSONResponse({"detail": "Internal error"}, status_code=500)

        response.headers["X-Request-ID"] = request_id
        if request.scope.get("route") is metrics_route:
            return response

        elapsed = perf_counter() - started
        status = response.status_code
        requests.labels(str(status)).inc()
        duration.observe(elapsed)
        if status >= 500:
            errors.inc()

        level = logging.ERROR if status >= 500 else logging.INFO
        route = getattr(request.scope.get("route"), "path", "unmatched")
        event = {
            "time": datetime.now(UTC).isoformat(),
            "level": logging.getLevelName(level),
            "event": "http_request_completed",
            "method": request.method if request.method in {
                "GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"
            } else "OTHER",
            "route": route,
            "result": "error" if status >= 400 else "success",
            "status": status,
            "request_id": request_id,
            "duration_ms": round(elapsed * 1000, 2),
        }
        if failure_code := getattr(request.state, "failure_code", None):
            event["failure_code"] = failure_code
        logger.log(level, json.dumps(event))
        return response

    @app.get("/api/ready", include_in_schema=False)
    def readiness(request: Request, db: Session = Depends(get_db)):
        if not probe_database(db):
            request.state.failure_code = "database_unavailable"
            return JSONResponse(
                {"status": "unavailable", "component": "database"}, status_code=503
            )
        return {"status": "ready", "database": "up"}

    @app.get("/metrics", include_in_schema=False)
    def metrics(db: Session = Depends(get_db)):
        probe_database(db)
        return Response(generate_latest(registry), media_type=CONTENT_TYPE_LATEST)

    metrics_route = app.routes[-1]
