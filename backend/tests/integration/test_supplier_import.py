"""供应商导入真实 PostgreSQL 集成测试：持久化、幂等、回滚与并发。"""

from __future__ import annotations

import asyncio
from typing import Any
from uuid import UUID

import asyncpg
import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from caigou.platform.base.models import Supplier, SupplierContact
from caigou.platform.base.repository import BaseRepository
from caigou.platform.base.service import BaseService
from caigou.platform.iam.principal import Principal
from caigou.platform.iam.security_audit import AuditEvent


pytestmark = pytest.mark.integration

BUYER_ID = UUID("00000000-0000-0000-0000-0000000000f3")


def _principal() -> Principal:
    return Principal(
        user_id=BUYER_ID,
        subject="dev-buyer",
        display_name="采购员",
        email="buyer@example.com",
        status="ACTIVE",
        org_ids=frozenset(),
        dept_ids=frozenset(),
        roles=frozenset({"BUYER"}),
        permissions=frozenset({"supplier:read", "supplier:import"}),
        scope_types=frozenset({"ORG"}),
    )


def _body(
    *,
    external_id: str = "EXT-0001",
    name: str = "示例供应商",
    synced_at: str = "2026-12-12T10:30:00+08:00",
    contacts: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    if contacts is None:
        contacts = [
            {
                "name": "张三",
                "email": "zhang@example.com",
                "isPrimary": True,
            }
        ]
    return {
        "syncedAt": synced_at,
        "suppliers": [
            {
                "externalId": external_id,
                "code": f"SUP-{external_id}",
                "name": name,
                "status": "ACTIVE",
                "contacts": contacts,
            }
        ],
    }


async def _counts(session: AsyncSession) -> tuple[int, int]:
    suppliers = int(
        await session.scalar(select(func.count()).select_from(Supplier)) or 0
    )
    contacts = int(
        await session.scalar(select(func.count()).select_from(SupplierContact)) or 0
    )
    return suppliers, contacts


async def _import(
    factory: async_sessionmaker[AsyncSession], body: dict[str, Any]
) -> Any:
    async with factory() as session:
        service = BaseService(session, BaseRepository(session), trace_id="trace-test")
        return await service.import_suppliers(_principal(), body)


async def test_first_import_persists_supplier_and_contacts(
    migrated_database: str,
) -> None:
    engine = create_async_engine(migrated_database)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        result = await _import(factory, _body())
        assert result.imported == 1
        assert result.updated == 0

        async with factory() as session:
            supplier = await session.scalar(
                select(Supplier).where(Supplier.external_id == "EXT-0001")
            )
            assert supplier is not None
            assert supplier.status == "ACTIVE"
            contacts = (
                await session.execute(
                    select(SupplierContact).where(
                        SupplierContact.supplier_id == supplier.id
                    )
                )
            ).scalars().all()
            assert len(contacts) == 1
            assert contacts[0].is_primary is True
            assert contacts[0].is_current is True
            actions = set(
                (await session.execute(select(AuditEvent.action))).scalars().all()
            )
            assert {"SUPPLIER_CREATED", "SUPPLIER_IMPORTED"} <= actions
    finally:
        await engine.dispose()


async def test_repeat_import_keeps_single_supplier(
    migrated_database: str,
) -> None:
    engine = create_async_engine(migrated_database)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        await _import(factory, _body())
        result = await _import(
            factory,
            _body(name="更新名称", synced_at="2026-12-13T10:30:00+08:00"),
        )
        assert result.imported == 0
        assert result.updated == 1

        async with factory() as session:
            assert await _counts(session) == (1, 1)
            supplier = await session.scalar(select(Supplier))
            assert supplier is not None
            assert supplier.name == "更新名称"
            assert supplier.version == 2
    finally:
        await engine.dispose()


async def test_structural_error_writes_nothing(
    migrated_database: str,
) -> None:
    engine = create_async_engine(migrated_database)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        bad = {
            "syncedAt": "2026-12-12T10:30:00+08:00",
            "suppliers": [
                {
                    "externalId": "EXT-OK",
                    "code": "SUP-OK",
                    "name": "合法",
                    "status": "ACTIVE",
                },
                {
                    "externalId": "",
                    "code": "SUP-BAD",
                    "name": "非法",
                    "status": "ACTIVE",
                },
            ],
        }
        from caigou.platform.base.importing import ImportValidationError

        with pytest.raises(ImportValidationError):
            await _import(factory, bad)

        async with factory() as session:
            assert await _counts(session) == (0, 0)
    finally:
        await engine.dispose()


async def test_contact_current_flag_on_removal_and_return(
    migrated_database: str,
) -> None:
    engine = create_async_engine(migrated_database)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        await _import(
            factory,
            _body(
                contacts=[
                    {"name": "张三", "email": "a@example.com", "isPrimary": True},
                    {"name": "李四", "email": "b@example.com"},
                ]
            ),
        )
        await _import(
            factory,
            _body(
                synced_at="2026-12-13T10:30:00+08:00",
                contacts=[
                    {"name": "李四", "email": "b@example.com", "isPrimary": True}
                ],
            ),
        )
        async with factory() as session:
            supplier = await session.scalar(select(Supplier))
            assert supplier is not None
            contacts = {
                row.name: row
                for row in (
                    await session.execute(
                        select(SupplierContact).where(
                            SupplierContact.supplier_id == supplier.id
                        )
                    )
                )
                .scalars()
                .all()
            }
            assert contacts["张三"].is_current is False
            assert contacts["李四"].is_current is True
            assert contacts["李四"].is_primary is True

        await _import(
            factory,
            _body(
                synced_at="2026-12-14T10:30:00+08:00",
                contacts=[
                    {"name": "张三", "email": "a@example.com", "isPrimary": True}
                ],
            ),
        )
        async with factory() as session:
            supplier = await session.scalar(select(Supplier))
            assert supplier is not None
            rows = (
                await session.execute(
                    select(SupplierContact).where(
                        SupplierContact.supplier_id == supplier.id
                    )
                )
            ).scalars().all()
            assert len(rows) == 2
            current = [row for row in rows if row.is_current]
            assert [row.name for row in current] == ["张三"]
            assert current[0].is_primary is True
    finally:
        await engine.dispose()


async def test_concurrent_import_same_external_id(
    migrated_database: str,
) -> None:
    engine = create_async_engine(migrated_database)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        results = await asyncio.gather(
            _import(factory, _body(name="并发 A")),
            _import(factory, _body(name="并发 B")),
        )
        assert sum(result.imported for result in results) == 1
        assert sum(result.updated for result in results) == 1

        async with factory() as session:
            assert await _counts(session) == (1, 1)
            suppliers = (await session.execute(select(Supplier))).scalars().all()
            assert len(suppliers) == 1
            contact_rows = (
                await session.execute(select(SupplierContact))
            ).scalars().all()
            assert len(contact_rows) == 1
    finally:
        await engine.dispose()


async def test_stale_snapshot_skipped_in_database(
    migrated_database: str,
) -> None:
    engine = create_async_engine(migrated_database)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        await _import(
            factory, _body(name="新", synced_at="2026-12-13T10:30:00+08:00")
        )
        result = await _import(
            factory, _body(name="旧", synced_at="2026-12-01T10:30:00+08:00")
        )
        assert result.skipped_stale == 1
        dsn = migrated_database.replace(
            "postgresql+asyncpg://", "postgresql://", 1
        )
        connection = await asyncpg.connect(dsn)
        try:
            rows = await connection.fetch(
                "SELECT name, synced_at FROM base.supplier"
            )
        finally:
            await connection.close()
        assert [row["name"] for row in rows] == ["新"]
    finally:
        await engine.dispose()


async def test_import_reuses_transaction_opened_by_authentication(
    migrated_database: str,
) -> None:
    """认证依赖会先在同一会话执行查询并开启事务，导入必须复用而不是报错。"""

    engine = create_async_engine(migrated_database)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            await session.scalar(select(func.count()).select_from(Supplier))
            assert session.in_transaction() is True
            service = BaseService(
                session, BaseRepository(session), trace_id="trace-test"
            )
            result = await service.import_suppliers(_principal(), _body())
            assert result.imported == 1

        async with factory() as session:
            assert await _counts(session) == (1, 1)
    finally:
        await engine.dispose()
