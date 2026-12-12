from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from caigou.api.errors import ApiError
from caigou.core.config import get_settings
from caigou.db.session import get_session


router = APIRouter(tags=["health"])
settings = get_settings()


@router.get("/health/live")
async def liveness() -> dict[str, str]:
    return {
        "status": "ok",
        "service": settings.app_name,
        "version": settings.app_version,
    }


@router.get("/health/ready")
async def readiness(
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, str]:
    try:
        result = await session.execute(text("SELECT version_num FROM alembic_version LIMIT 1"))
        revision = result.scalar_one_or_none()
    except SQLAlchemyError as exc:
        raise ApiError(
            status_code=503,
            code="NOT_READY",
            title="服务尚未就绪",
            detail="数据库不可用或迁移尚未执行。",
        ) from exc

    if revision is None:
        raise ApiError(
            status_code=503,
            code="NOT_READY",
            title="服务尚未就绪",
            detail="数据库迁移版本不存在。",
        )

    return {"status": "ok", "revision": revision}

