"""SPEC-05-01 幂等依赖 API 测试。

使用独立测试应用挂载一个受控探针路由，避免向生产路由添加测试端点。
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any
from uuid import UUID

import httpx
import pytest
from fastapi import Depends, FastAPI
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from caigou.api.auth import get_current_principal
from caigou.api.errors import ApiError, register_exception_handlers
from caigou.api.idempotency import IdempotencyContext, get_idempotency_context
from caigou.db.session import get_session
from caigou.platform.iam.principal import Principal
from caigou.platform.ops.idempotency.models import IdempotencyRecord
from caigou.platform.ops.idempotency.repository import IdempotencyRepository


pytestmark = pytest.mark.integration

ACTOR_ID = UUID("00000000-0000-0000-0000-0000000000e1")


def _principal() -> Principal:
    return Principal(
        user_id=ACTOR_ID,
        subject="dev-idempotency",
        display_name="幂等测试用户",
        email="idem@example.com",
        status="ACTIVE",
        org_ids=frozenset(),
        dept_ids=frozenset(),
        roles=frozenset({"BUYER"}),
        permissions=frozenset(),
        scope_types=frozenset({"SELF"}),
    )


def _unauthorized() -> Principal:
    raise ApiError(
        status_code=401,
        code="TOKEN_INVALID",
        title="令牌无效",
        detail="请重新登录。",
    )


probe_app = FastAPI()
register_exception_handlers(probe_app)


@probe_app.post("/api/v1/probe")
async def probe(
    context: Annotated[IdempotencyContext, Depends(get_idempotency_context)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, object]:
    record, created = await IdempotencyRepository(session).reserve(
        actor_id=context.actor_id,
        operation=context.operation,
        idempotency_key=context.key,
        request_hash=context.request_hash,
        expires_at=datetime.now(UTC) + timedelta(hours=24),
    )
    await session.commit()
    return {
        "created": created,
        "recordId": str(record.id),
        "status": record.status,
        "operation": context.operation,
        "requestHash": context.request_hash,
    }


@pytest.fixture
async def probe_client(
    migrated_database: str,
) -> AsyncIterator[tuple[httpx.AsyncClient, async_sessionmaker[AsyncSession]]]:
    engine = create_async_engine(migrated_database)
    factory = async_sessionmaker(engine, expire_on_commit=False)

    async def override_session() -> AsyncIterator[AsyncSession]:
        async with factory() as session:
            yield session

    probe_app.dependency_overrides[get_session] = override_session
    transport = httpx.ASGITransport(app=probe_app)
    try:
        async with httpx.AsyncClient(
            transport=transport, base_url="http://test"
        ) as client:
            yield client, factory
    finally:
        probe_app.dependency_overrides.pop(get_session, None)
        probe_app.dependency_overrides.pop(get_current_principal, None)
        await engine.dispose()


async def _count(factory: async_sessionmaker[AsyncSession]) -> int:
    async with factory() as session:
        statement = select(func.count()).select_from(IdempotencyRecord)
        return int((await session.execute(statement)).scalar_one())


async def test_missing_key_returns_400(
    probe_client: tuple[httpx.AsyncClient, async_sessionmaker[AsyncSession]],
) -> None:
    client, factory = probe_client
    probe_app.dependency_overrides[get_current_principal] = _principal

    response = await client.post("/api/v1/probe")

    assert response.status_code == 400
    assert response.json()["code"] == "VALIDATION_FAILED"
    assert await _count(factory) == 0


async def test_invalid_key_returns_400(
    probe_client: tuple[httpx.AsyncClient, async_sessionmaker[AsyncSession]],
) -> None:
    client, factory = probe_client
    probe_app.dependency_overrides[get_current_principal] = _principal

    response = await client.post(
        "/api/v1/probe", headers={"Idempotency-Key": "bad key"}
    )

    assert response.status_code == 400
    assert response.json()["code"] == "VALIDATION_FAILED"
    assert await _count(factory) == 0


async def test_valid_key_reserves_once(
    probe_client: tuple[httpx.AsyncClient, async_sessionmaker[AsyncSession]],
) -> None:
    client, factory = probe_client
    probe_app.dependency_overrides[get_current_principal] = _principal
    headers = {"Idempotency-Key": "probe-key-0001"}

    first = await client.post("/api/v1/probe", headers=headers, json={"value": 1})
    second = await client.post("/api/v1/probe", headers=headers, json={"value": 1})

    assert first.status_code == 200
    assert first.json()["created"] is True
    assert first.json()["status"] == "IN_PROGRESS"
    assert first.json()["operation"] == "POST /api/v1/probe"
    assert second.status_code == 200
    assert second.json()["created"] is False
    assert second.json()["recordId"] == first.json()["recordId"]
    assert await _count(factory) == 1


async def test_unauthenticated_request_creates_no_record(
    probe_client: tuple[httpx.AsyncClient, async_sessionmaker[AsyncSession]],
) -> None:
    client, factory = probe_client
    probe_app.dependency_overrides[get_current_principal] = _unauthorized

    response = await client.post(
        "/api/v1/probe", headers={"Idempotency-Key": "probe-key-0002"}
    )

    assert response.status_code == 401
    assert await _count(factory) == 0


def test_probe_app_has_no_extra_routes() -> None:
    paths: Any = probe_app.openapi()["paths"]
    assert set(paths) == {"/api/v1/probe"}
