"""FastAPI app factory.

Spec ref: Architecture §3.2.
"""

from __future__ import annotations

import logging
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1.acknowledgements import router as acknowledgements_router
from app.api.v1.comments import router as comments_router
from app.api.v1.health import router as health_router
from app.api.v1.me import router as me_router
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.core.security import startup_security_checks

logger = logging.getLogger(__name__)


_STATUS_CODES = {
    400: "BAD_REQUEST",
    401: "UNAUTHORIZED",
    403: "FORBIDDEN",
    404: "NOT_FOUND",
    409: "CONFLICT",
    422: "UNPROCESSABLE",
    501: "NOT_IMPLEMENTED",
}


def _code_from_status(status: int) -> str:
    return _STATUS_CODES.get(status, "ERROR")


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    configure_logging(settings.log_level)
    startup_security_checks(settings)
    logger.info(
        "app booting",
        extra={"request_id": "startup"},
    )
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="LINE Image Upload", version="0.1.0", lifespan=lifespan)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins_list,
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def request_id_middleware(request: Request, call_next):
        rid = request.headers.get("X-Request-ID") or uuid.uuid4().hex
        request.state.request_id = rid
        response = await call_next(request)
        response.headers["X-Request-ID"] = rid
        return response

    @app.exception_handler(HTTPException)
    async def http_exception_handler(_: Request, exc: HTTPException):
        message = exc.detail if isinstance(exc.detail, str) else "error"
        details = {} if isinstance(exc.detail, str) else (exc.detail or {})
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": {
                    "code": _code_from_status(exc.status_code),
                    "message": message,
                    "details": details,
                }
            },
        )

    app.include_router(health_router)
    app.include_router(acknowledgements_router, prefix="/api/v1")
    app.include_router(me_router, prefix="/api/v1")
    app.include_router(comments_router, prefix="/api/v1")
    return app


app = create_app()
