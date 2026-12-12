"""基础数据乐观锁真实 PostgreSQL 并发回归测试。

两个独立数据库会话同时以同一 ``expected_version`` 编辑/启停同一资源，
在 ``READ COMMITTED`` 下必须只有一个成功；失败方返回 409 语义的
``VersionConflictError``，且不写业务审计、不产生部分更新。
"""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import Callable, Coroutine
from typing import Any
from uuid import UUID

import asyncpg
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from caigou.platform.base.models import Category
from caigou.platform.base.repository import BaseRepository
from caigou.platform.base.service import (
    BaseService,
    ResourceNotFoundError,
    VersionConflictError,
)
from caigou.platform.iam.principal import Principal
from caigou.platform.iam.security_audit import AuditEvent


pytestmark = pytest.mark.integration

ACTOR_ID = UUID("00000000-0000-0000-0000-0000000000d1")
OTHER_ORG_ID = UUID("00000000-0000-0000-0000-0000000000d2")


def _principal(org_id: UUID) -> Principal:
    return Principal(
        user_id=ACTOR_ID,
        subject="dev-base-manager",
        display_name="基础数据管理员",
        email="base@example.com",
        status="ACTIVE",
        org_ids=frozenset({org_id}),
        dept_ids=frozenset(),
        roles=frozenset({"ADMIN"}),
        permissions=frozenset({"base_data:read", "base_data:manage"}),
        scope_types=frozenset({"ORG"}),
    )


def _dsn(database_url: str) -> str:
    return database_url.replace("postgresql+asyncpg://", "postgresql://", 1)


async def _seed_category(database_url: str) -> tuple[UUID, UUID]:
    org_id = uuid.uuid4()
    category_id = uuid.uuid4()
    connection = await asyncpg.connect(_dsn(database_url))
    try:
        await connection.execute(
            "INSERT INTO iam.organization (id, code, name) VALUES ($1, $2, $3)",
            org_id,
            f"ORG-{org_id.hex[:8].upper()}",
            "并发组织",
        )
        await connection.execute(
            """
            INSERT INTO base.category
                (id, org_id, code, name, goods_or_service, status, version)
            VALUES ($1, $2, $3, $4, 'GOODS', 'ACTIVE', 1)
            """,
            category_id,
            org_id,
            f"CAT-{category_id.hex[:8].upper()}",
            "初始名称",
        )
    finally:
        await connection.close()
    return org_id, category_id


async def _wait_for_blocked_writers(
    database_url: str, minimum: int, wait_seconds: float = 10.0
) -> None:
    """等待至少 ``minimum`` 个事务因行锁阻塞，确保两个写请求已在途。"""

    connection = await asyncpg.connect(_dsn(database_url))
    try:
        loop = asyncio.get_running_loop()
        deadline = loop.time() + wait_seconds
        while True:
            waiting = int(
                await connection.fetchval(
                    "SELECT count(*) FROM pg_locks WHERE NOT granted"
                )
                or 0
            )
            if waiting >= minimum:
                return
            if loop.time() >= deadline:
                raise AssertionError(
                    f"等待并发写入阻塞超时（当前等待事务锁 {waiting} 个）"
                )
            await asyncio.sleep(0.02)
    finally:
        await connection.close()


async def _attempt_update(
    factory: async_sessionmaker[AsyncSession],
    principal: Principal,
    category_id: UUID,
    name: str,
) -> Any:
    async with factory() as session:
        service = BaseService(
            session, BaseRepository(session), trace_id="trace-concurrency"
        )
        try:
            return await service.update_base_data(
                principal, "categories", category_id, {"name": name}, 1
            )
        except VersionConflictError as exc:
            return exc


async def _attempt_status(
    factory: async_sessionmaker[AsyncSession],
    principal: Principal,
    category_id: UUID,
    action: str,
) -> Any:
    async with factory() as session:
        service = BaseService(
            session, BaseRepository(session), trace_id="trace-concurrency"
        )
        try:
            return await service.change_base_data_status(
                principal, "categories", category_id, action, 1
            )
        except VersionConflictError as exc:
            return exc


Attempt = Callable[[async_sessionmaker[AsyncSession]], Coroutine[Any, Any, Any]]


async def _race(
    database_url: str,
    entity_id: UUID,
    first: Attempt,
    second: Attempt,
) -> tuple[Any, Any]:
    """用第三方连接持锁，强制两个请求在各自读取后再竞争写入。"""

    engine = create_async_engine(database_url)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    blocker = await asyncpg.connect(_dsn(database_url))
    try:
        await blocker.execute("BEGIN")
        await blocker.fetchval(
            "SELECT id FROM base.category WHERE id = $1 FOR UPDATE", entity_id
        )
        task_a = asyncio.create_task(first(factory))
        task_b = asyncio.create_task(second(factory))
        try:
            await _wait_for_blocked_writers(database_url, 2)
        finally:
            await blocker.execute("COMMIT")
        return await asyncio.gather(task_a, task_b)
    finally:
        await blocker.close()
        await engine.dispose()


def _split(results: tuple[Any, Any]) -> tuple[Any, list[VersionConflictError]]:
    successes = [row for row in results if not isinstance(row, VersionConflictError)]
    conflicts = [
        row for row in results if isinstance(row, VersionConflictError)
    ]
    return successes, conflicts


async def test_concurrent_edit_allows_single_winner(
    migrated_database: str,
) -> None:
    org_id, category_id = await _seed_category(migrated_database)
    principal = _principal(org_id)

    results = await _race(
        migrated_database,
        category_id,
        lambda factory: _attempt_update(factory, principal, category_id, "更新A"),
        lambda factory: _attempt_update(factory, principal, category_id, "更新B"),
    )
    successes, conflicts = _split(results)
    assert len(successes) == 1, f"期望一个成功，实际 {results!r}"
    assert len(conflicts) == 1, f"期望一个版本冲突，实际 {results!r}"
    winner = successes[0]
    assert conflicts[0].current.version == 2
    assert conflicts[0].current.name == winner.name

    engine = create_async_engine(migrated_database)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            category = await session.get(Category, category_id)
            assert category is not None
            assert category.version == 2
            assert category.name == winner.name
            actions = (
                (await session.execute(select(AuditEvent.action))).scalars().all()
            )
            assert list(actions).count("BASE_DATA_UPDATED") == 1
    finally:
        await engine.dispose()


async def test_concurrent_status_action_increments_version_once(
    migrated_database: str,
) -> None:
    org_id, category_id = await _seed_category(migrated_database)
    principal = _principal(org_id)

    results = await _race(
        migrated_database,
        category_id,
        lambda factory: _attempt_status(
            factory, principal, category_id, "deactivate"
        ),
        lambda factory: _attempt_status(
            factory, principal, category_id, "deactivate"
        ),
    )
    successes, conflicts = _split(results)
    assert len(successes) == 1, f"期望一个成功，实际 {results!r}"
    assert len(conflicts) == 1, f"期望一个版本冲突，实际 {results!r}"
    assert conflicts[0].current.version == 2
    assert conflicts[0].current.status == "INACTIVE"

    engine = create_async_engine(migrated_database)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            category = await session.get(Category, category_id)
            assert category is not None
            assert category.version == 2
            assert category.status == "INACTIVE"
            actions = (
                (await session.execute(select(AuditEvent.action))).scalars().all()
            )
            assert list(actions).count("BASE_DATA_STATUS_CHANGED") == 1
    finally:
        await engine.dispose()


async def test_out_of_scope_update_still_returns_not_found(
    migrated_database: str,
) -> None:
    org_id, category_id = await _seed_category(migrated_database)
    principal = _principal(OTHER_ORG_ID)

    engine = create_async_engine(migrated_database)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            service = BaseService(
                session, BaseRepository(session), trace_id="trace-scope"
            )
            with pytest.raises(ResourceNotFoundError) as excinfo:
                await service.update_base_data(
                    principal, "categories", category_id, {"name": "越权"}, 1
                )
            assert excinfo.value.out_of_scope is True

        async with factory() as session:
            category = await session.get(Category, category_id)
            assert category is not None
            assert category.version == 1
            assert category.name == "初始名称"
            actions = (
                (await session.execute(select(AuditEvent.action))).scalars().all()
            )
            assert list(actions) == []
    finally:
        await engine.dispose()
