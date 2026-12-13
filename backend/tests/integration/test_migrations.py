import asyncio
import os
import re
import subprocess
import sys
from pathlib import Path

import asyncpg
import pytest
from sqlalchemy.engine import make_url


BACKEND_ROOT = Path(__file__).resolve().parents[2]
TEST_DATABASE_URL = os.environ.get("CAIGOU_TEST_DATABASE_URL", "")
EXPECTED_REVISION = "20261213_0005"
FOUNDATION_SCHEMAS = {"iam", "audit", "ops", "base", "doc"}
FOUNDATION_TABLES = {
    ("iam", "organization"),
    ("iam", "department"),
    ("iam", "app_user"),
    ("iam", "role"),
    ("iam", "user_role"),
    ("iam", "role_permission"),
    ("audit", "audit_event"),
    ("ops", "idempotency_key"),
    ("ops", "outbox_event"),
    ("base", "currency"),
    ("base", "uom"),
    ("base", "category"),
    ("base", "delivery_location"),
    ("base", "supplier"),
    ("base", "supplier_contact"),
    ("base", "fx_rate_reference"),
    ("doc", "attachment"),
    ("doc", "file_scan"),
    ("doc", "attachment_link"),
}

pytestmark = pytest.mark.integration


def _test_database_url() -> str:
    if not TEST_DATABASE_URL:
        pytest.skip("未设置 CAIGOU_TEST_DATABASE_URL，跳过真实数据库迁移测试。")
    if not _database_name(TEST_DATABASE_URL).endswith("_test"):
        raise RuntimeError("测试数据库名称必须以 _test 结尾，避免误清空开发库。")
    return TEST_DATABASE_URL


def _dsn(database_url: str) -> str:
    return database_url.replace("postgresql+asyncpg://", "postgresql://", 1)


def _database_name(database_url: str) -> str:
    name = make_url(database_url).database or ""
    if not re.fullmatch(r"[A-Za-z0-9_]+", name):
        raise RuntimeError(f"测试数据库名称不合法: {name!r}")
    return name


def _admin_dsn(database_url: str) -> str:
    url = make_url(database_url).set(database="postgres")
    return _dsn(url.render_as_string(hide_password=False))


async def _ensure_database(database_url: str) -> None:
    name = _database_name(database_url)
    connection = await asyncpg.connect(_admin_dsn(database_url))
    try:
        exists = await connection.fetchval(
            "SELECT 1 FROM pg_database WHERE datname = $1", name
        )
        if not exists:
            await connection.execute(f'CREATE DATABASE "{name}"')
    finally:
        await connection.close()


async def _reset_database(database_url: str) -> None:
    connection = await asyncpg.connect(_dsn(database_url))
    try:
        for schema in sorted(FOUNDATION_SCHEMAS):
            await connection.execute(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE')
        await connection.execute("DROP TABLE IF EXISTS alembic_version")
    finally:
        await connection.close()


async def _database_state(
    database_url: str,
) -> tuple[str | None, set[tuple[str, str]], set[str]]:
    connection = await asyncpg.connect(_dsn(database_url))
    try:
        revision = await connection.fetchval(
            """
            SELECT version_num
            FROM alembic_version
            LIMIT 1
            """
        )
        table_rows = await connection.fetch(
            """
            SELECT table_schema, table_name
            FROM information_schema.tables
            WHERE table_schema = ANY($1::text[])
              AND table_type = 'BASE TABLE'
            """,
            sorted(FOUNDATION_SCHEMAS),
        )
        schema_rows = await connection.fetch(
            """
            SELECT schema_name
            FROM information_schema.schemata
            WHERE schema_name = ANY($1::text[])
            """,
            sorted(FOUNDATION_SCHEMAS),
        )
    finally:
        await connection.close()

    tables = {(row["table_schema"], row["table_name"]) for row in table_rows}
    schemas = {row["schema_name"] for row in schema_rows}
    return revision, tables, schemas


def _run_alembic(*args: str, database_url: str) -> subprocess.CompletedProcess[str]:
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
            f"stdout:\n{result.stdout}\n"
            f"stderr:\n{result.stderr}"
        )
    return result


def test_upgrade_downgrade_upgrade_on_empty_database() -> None:
    database_url = _test_database_url()
    asyncio.run(_ensure_database(database_url))
    asyncio.run(_reset_database(database_url))

    _run_alembic("upgrade", "head", database_url=database_url)
    revision, tables, schemas = asyncio.run(_database_state(database_url))
    assert revision == EXPECTED_REVISION
    assert schemas == FOUNDATION_SCHEMAS
    assert tables == FOUNDATION_TABLES

    _run_alembic("downgrade", "base", database_url=database_url)
    revision, tables, schemas = asyncio.run(_database_state(database_url))
    assert revision is None
    assert schemas == set()
    assert tables == set()

    _run_alembic("upgrade", "head", database_url=database_url)
    revision, tables, schemas = asyncio.run(_database_state(database_url))
    assert revision == EXPECTED_REVISION
    assert schemas == FOUNDATION_SCHEMAS
    assert tables == FOUNDATION_TABLES
