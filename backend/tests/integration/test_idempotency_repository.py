"""SPEC-05-01 幂等仓储真实 PostgreSQL 测试。"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from caigou.platform.ops.idempotency.repository import IdempotencyRepository


pytestmark = pytest.mark.integration


async def test_reserve_creates_then_returns_existing(migrated_database: str) -> None:
    engine = create_async_engine(migrated_database)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    actor_id = uuid.uuid4()
    expires_at = datetime.now(UTC) + timedelta(hours=24)
    try:
        async with factory() as session:
            repository = IdempotencyRepository(session)
            record, created = await repository.reserve(
                actor_id=actor_id,
                operation="POST /api/v1/probe",
                idempotency_key="key-0001",
                request_hash="a" * 64,
                expires_at=expires_at,
            )
            await session.commit()
            assert created is True
            assert record.status == "IN_PROGRESS"
            assert record.actor_id == actor_id

        async with factory() as session:
            repository = IdempotencyRepository(session)
            again, created_again = await repository.reserve(
                actor_id=actor_id,
                operation="POST /api/v1/probe",
                idempotency_key="key-0001",
                request_hash="a" * 64,
                expires_at=expires_at,
            )
            await session.commit()
            assert created_again is False
            assert again.id == record.id
    finally:
        await engine.dispose()


async def test_same_key_isolated_by_actor(migrated_database: str) -> None:
    engine = create_async_engine(migrated_database)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    expires_at = datetime.now(UTC) + timedelta(hours=24)
    try:
        async with factory() as session:
            repository = IdempotencyRepository(session)
            first, created_first = await repository.reserve(
                actor_id=uuid.uuid4(),
                operation="POST /api/v1/probe",
                idempotency_key="shared-key",
                request_hash="b" * 64,
                expires_at=expires_at,
            )
            second, created_second = await repository.reserve(
                actor_id=uuid.uuid4(),
                operation="POST /api/v1/probe",
                idempotency_key="shared-key",
                request_hash="b" * 64,
                expires_at=expires_at,
            )
            await session.commit()
            assert created_first is True
            assert created_second is True
            assert first.id != second.id
    finally:
        await engine.dispose()


async def test_same_key_isolated_by_operation(migrated_database: str) -> None:
    engine = create_async_engine(migrated_database)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    actor_id = uuid.uuid4()
    expires_at = datetime.now(UTC) + timedelta(hours=24)
    try:
        async with factory() as session:
            repository = IdempotencyRepository(session)
            first, created_first = await repository.reserve(
                actor_id=actor_id,
                operation="POST /api/v1/probe",
                idempotency_key="same-key",
                request_hash="c" * 64,
                expires_at=expires_at,
            )
            second, created_second = await repository.reserve(
                actor_id=actor_id,
                operation="POST /api/v1/other",
                idempotency_key="same-key",
                request_hash="c" * 64,
                expires_at=expires_at,
            )
            await session.commit()
            assert created_first is True
            assert created_second is True
            assert first.id != second.id
    finally:
        await engine.dispose()


async def test_get_returns_none_for_unknown_scope(migrated_database: str) -> None:
    engine = create_async_engine(migrated_database)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            repository = IdempotencyRepository(session)
            missing = await repository.get(
                actor_id=uuid.uuid4(),
                operation="POST /api/v1/probe",
                idempotency_key="missing-key",
            )
            assert missing is None
    finally:
        await engine.dispose()
