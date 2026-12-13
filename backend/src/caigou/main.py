from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from caigou.api.errors import register_exception_handlers
from caigou.api.middleware import TraceIdMiddleware
from caigou.api.router import api_router
from caigou.core.config import get_settings
from caigou.core.logging import configure_logging
from caigou.db.session import dispose_engine
from caigou.platform.audit import permissions as _audit_permissions  # noqa: F401
from caigou.platform.base import permissions as _base_permissions  # noqa: F401
from caigou.platform.doc import permissions as _doc_permissions  # noqa: F401
from caigou.platform.doc.scan import StructuralFileScanner, UnavailableFileScanner
from caigou.platform.doc.storage import create_object_storage
from caigou.platform.iam.auth import create_auth_provider


settings = get_settings()
configure_logging(settings.log_level)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    # 配置守卫在启动阶段执行；非法认证/附件配置必须让应用启动失败。
    settings.validate_attachment_settings()
    settings.validate_audit_settings()
    app.state.auth_provider = create_auth_provider(settings)
    app.state.object_storage = create_object_storage(
        environment=settings.environment,
        endpoint_url=settings.s3_endpoint_url,
        bucket=settings.s3_bucket,
        region=settings.s3_region,
        access_key_id=settings.s3_access_key_id,
        secret_access_key=settings.s3_secret_access_key,
        max_upload_bytes=settings.attachment_max_upload_bytes,
    )
    app.state.file_scanner = (
        UnavailableFileScanner()
        if settings.file_scanner == "external"
        else StructuralFileScanner()
    )
    yield
    await dispose_engine()


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        docs_url="/api/v1/docs",
        redoc_url="/api/v1/redoc",
        openapi_url="/api/v1/openapi.json",
        lifespan=lifespan,
    )
    app.add_middleware(TraceIdMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=[
            "Authorization",
            "Content-Type",
            "Idempotency-Key",
            "If-Match",
            "X-Trace-Id",
        ],
        expose_headers=["ETag", "X-Trace-Id"],
    )
    register_exception_handlers(app)
    app.include_router(api_router, prefix="/api/v1")
    return app


app = create_app()
