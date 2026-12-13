"""SPEC-03 迁移往返：head → 0002 → head，base schema 正确建立/删除。"""

from __future__ import annotations

import asyncio
import os
import subprocess
import sys
from pathlib import Path

import asyncpg
import pytest


pytestmark = pytest.mark.integration

BACKEND_ROOT = Path(__file__).resolve().parents[2]
BASE_TABLES = {
    "currency",
    "uom",
    "category",
    "delivery_location",
    "supplier",
    "supplier_contact",
    "fx_rate_reference",
}


def _dsn(database_url: str) -> str:
    return database_url.replace("postgresql+asyncpg://", "postgresql://", 1)


def _run_alembic(*args: str, database_url: str) -> None:
    environment = {
        **os.environ,
        "CAIGOU_DATABASE_URL": database_url,
        "CAIGOU_ENVIRONMENT": "test",
    }
    result = subprocess.run(
        [sys.executable, "-m", "alembic", *args],
        cwd=BACKEND_ROOT,
        env=environment,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        pytest.fail(
            f"alembic {' '.join(args)} 执行失败\n"
            f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}"
        )


async def _state(database_url: str) -> tuple[str | None, set[str]]:
    connection = await asyncpg.connect(_dsn(database_url))
    try:
        revision = await connection.fetchval(
            "SELECT version_num FROM alembic_version LIMIT 1"
        )
        rows = await connection.fetch(
            """
            SELECT table_name
            FROM information_schema.tables
            WHERE table_schema = 'base' AND table_type = 'BASE TABLE'
            """
        )
    finally:
        await connection.close()
    return revision, {row["table_name"] for row in rows}


def test_downgrade_to_0002_then_upgrade_again(migrated_database: str) -> None:
    revision, tables = asyncio.run(_state(migrated_database))
    assert revision == "20261213_0005"
    assert tables == BASE_TABLES

    _run_alembic(
        "downgrade", "20261212_0002", database_url=migrated_database
    )
    revision, tables = asyncio.run(_state(migrated_database))
    assert revision == "20261212_0002"
    assert tables == set()

    _run_alembic("upgrade", "head", database_url=migrated_database)
    revision, tables = asyncio.run(_state(migrated_database))
    assert revision == "20261213_0005"
    assert tables == BASE_TABLES
