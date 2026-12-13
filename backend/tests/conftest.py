"""测试级认证环境与共享数据库夹具。

认证相关环境变量只用于单元/API 测试，不是任何共享或生产环境的凭据。
数据库夹具在未设置 ``CAIGOU_TEST_DATABASE_URL`` 时自动跳过，避免误连开发库。
"""

from __future__ import annotations

import asyncio
import os
import re
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import asyncpg
import pytest
from sqlalchemy.engine import make_url


os.environ.setdefault("CAIGOU_AUTH_PROVIDER", "local")
os.environ.setdefault(
    "CAIGOU_LOCAL_JWT_SECRET", "unit-test-local-jwt-key-0123456789abcdef"
)
os.environ.setdefault("CAIGOU_AUTH_CLOCK_SKEW_SECONDS", "0")


BACKEND_ROOT = Path(__file__).resolve().parents[1]
TEST_DATABASE_URL = os.environ.get("CAIGOU_TEST_DATABASE_URL", "")
FOUNDATION_SCHEMAS = ("audit", "base", "doc", "iam", "ops")

CompletedProcess = subprocess.CompletedProcess[str]


def _database_name(database_url: str) -> str:
    name = make_url(database_url).database or ""
    if not re.fullmatch(r"[A-Za-z0-9_]+", name):
        raise RuntimeError(f"测试数据库名称不合法: {name!r}")
    return name


def _test_database_url() -> str:
    if not TEST_DATABASE_URL:
        pytest.skip("未设置 CAIGOU_TEST_DATABASE_URL，跳过真实数据库测试。")
    if not _database_name(TEST_DATABASE_URL).endswith("_test"):
        raise RuntimeError("测试数据库名称必须以 _test 结尾，避免误清空开发库。")
    return TEST_DATABASE_URL


def _dsn(database_url: str) -> str:
    return database_url.replace("postgresql+asyncpg://", "postgresql://", 1)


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
        for schema in FOUNDATION_SCHEMAS:
            await connection.execute(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE')
        await connection.execute("DROP TABLE IF EXISTS alembic_version")
    finally:
        await connection.close()


def _run_alembic(*args: str, database_url: str) -> CompletedProcess:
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


def _run_cli(module: str, database_url: str, environment: str) -> CompletedProcess:
    env = {
        **os.environ,
        "CAIGOU_DATABASE_URL": database_url,
        "CAIGOU_ENVIRONMENT": environment,
        # 确保子进程导入当前工作树的 src，而不是编辑安装指向的其他路径。
        "PYTHONPATH": str(BACKEND_ROOT / "src"),
    }
    return subprocess.run(
        [sys.executable, "-m", module],
        cwd=BACKEND_ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


async def _fetch_all(database_url: str, sql: str, *args: Any) -> list[asyncpg.Record]:
    connection = await asyncpg.connect(_dsn(database_url))
    try:
        return await connection.fetch(sql, *args)
    finally:
        await connection.close()


async def _fetch_one(database_url: str, sql: str, *args: Any) -> asyncpg.Record:
    connection = await asyncpg.connect(_dsn(database_url))
    try:
        return await connection.fetchrow(sql, *args)
    finally:
        await connection.close()


async def _execute(database_url: str, sql: str, *args: Any) -> str:
    connection = await asyncpg.connect(_dsn(database_url))
    try:
        return await connection.execute(sql, *args)
    finally:
        await connection.close()


@pytest.fixture(scope="session")
def database_url() -> str:
    return _test_database_url()


@pytest.fixture
def migrated_database(database_url: str) -> str:
    asyncio.run(_ensure_database(database_url))
    asyncio.run(_reset_database(database_url))
    _run_alembic("upgrade", "head", database_url=database_url)
    return database_url


@pytest.fixture
def bootstrapped_database(migrated_database: str) -> str:
    result = _run_cli("caigou.cli.bootstrap_iam", migrated_database, "test")
    assert result.returncode == 0, result.stderr
    return migrated_database


@pytest.fixture
def seeded_database(bootstrapped_database: str) -> str:
    result = _run_cli("caigou.cli.seed_dev", bootstrapped_database, "local")
    assert result.returncode == 0, result.stderr
    return bootstrapped_database


@pytest.fixture
def run_cli() -> Callable[[str, str, str], CompletedProcess]:
    return _run_cli


@pytest.fixture
def fetch_all() -> Callable[..., list[asyncpg.Record]]:
    def _call(database_url: str, sql: str, *args: Any) -> list[asyncpg.Record]:
        return asyncio.run(_fetch_all(database_url, sql, *args))

    return _call


@pytest.fixture
def fetch_one() -> Callable[..., asyncpg.Record]:
    def _call(database_url: str, sql: str, *args: Any) -> asyncpg.Record:
        return asyncio.run(_fetch_one(database_url, sql, *args))

    return _call


@pytest.fixture
def execute_sql() -> Callable[..., str]:
    def _call(database_url: str, sql: str, *args: Any) -> str:
        return asyncio.run(_execute(database_url, sql, *args))

    return _call
