"""base schema 唯一键、CHECK 与部分唯一索引约束。"""

from __future__ import annotations

import hashlib
import uuid
from collections.abc import Callable
from typing import Any

import asyncpg
import pytest


pytestmark = pytest.mark.integration


def _insert_supplier(execute_sql: Callable[..., str], url: str, external_id: str) -> Any:
    supplier_id = uuid.uuid4()
    execute_sql(
        url,
        """
        INSERT INTO base.supplier
            (id, external_id, code, name, status, synced_at)
        VALUES ($1, $2, $3, $4, 'ACTIVE', now())
        """,
        supplier_id,
        external_id,
        f"SUP-{external_id}",
        "示例供应商",
    )
    return supplier_id


def test_supplier_unique_external_id_and_status_check(
    migrated_database: str,
    execute_sql: Callable[..., str],
) -> None:
    url = migrated_database
    _insert_supplier(execute_sql, url, "EXT-1")

    with pytest.raises(asyncpg.exceptions.UniqueViolationError):
        _insert_supplier(execute_sql, url, "EXT-1")

    with pytest.raises(asyncpg.exceptions.CheckViolationError):
        execute_sql(
            url,
            """
            INSERT INTO base.supplier
                (id, external_id, code, name, status, synced_at)
            VALUES ($1, 'EXT-2', 'SUP-2', '非法', 'LOCKED', now())
            """,
            uuid.uuid4(),
        )

    with pytest.raises(asyncpg.exceptions.CheckViolationError):
        execute_sql(
            url,
            """
            INSERT INTO base.supplier
                (id, external_id, code, name, status, synced_at)
            VALUES ($1, '   ', 'SUP-3', '空白', 'ACTIVE', now())
            """,
            uuid.uuid4(),
        )


def test_contact_match_unique_and_primary_partial_index(
    migrated_database: str,
    execute_sql: Callable[..., str],
) -> None:
    url = migrated_database
    supplier_id = _insert_supplier(execute_sql, url, "EXT-1")

    execute_sql(
        url,
        """
        INSERT INTO base.supplier_contact
            (id, supplier_id, name, match_key, is_primary)
        VALUES ($1, $2, '张三', 'EMAIL:a@example.com', false)
        """,
        uuid.uuid4(),
        supplier_id,
    )

    with pytest.raises(asyncpg.exceptions.UniqueViolationError):
        execute_sql(
            url,
            """
            INSERT INTO base.supplier_contact
                (id, supplier_id, name, match_key)
            VALUES ($1, $2, '张三', 'EMAIL:a@example.com')
            """,
            uuid.uuid4(),
            supplier_id,
        )

    execute_sql(
        url,
        """
        INSERT INTO base.supplier_contact
            (id, supplier_id, name, match_key, is_primary)
        VALUES ($1, $2, '李四', 'EMAIL:b@example.com', true)
        """,
        uuid.uuid4(),
        supplier_id,
    )
    with pytest.raises(asyncpg.exceptions.UniqueViolationError):
        execute_sql(
            url,
            """
            INSERT INTO base.supplier_contact
                (id, supplier_id, name, match_key, is_primary)
            VALUES ($1, $2, '王五', 'EMAIL:c@example.com', true)
            """,
            uuid.uuid4(),
            supplier_id,
        )


def test_category_unique_per_org_and_currency_iso_check(
    migrated_database: str,
    execute_sql: Callable[..., str],
) -> None:
    url = migrated_database
    org_id = uuid.uuid4()
    execute_sql(
        url,
        "INSERT INTO iam.organization (id, code, name) VALUES ($1, 'ORG-X', '组织 X')",
        org_id,
    )
    execute_sql(
        url,
        """
        INSERT INTO base.category
            (id, org_id, code, name, goods_or_service)
        VALUES ($1, $2, 'IT', 'IT', 'GOODS')
        """,
        uuid.uuid4(),
        org_id,
    )
    with pytest.raises(asyncpg.exceptions.UniqueViolationError):
        execute_sql(
            url,
            """
            INSERT INTO base.category
                (id, org_id, code, name, goods_or_service)
            VALUES ($1, $2, 'IT', '重复', 'GOODS')
            """,
            uuid.uuid4(),
            org_id,
        )
    with pytest.raises(asyncpg.exceptions.CheckViolationError):
        execute_sql(
            url,
            """
            INSERT INTO base.category
                (id, org_id, code, name, goods_or_service)
            VALUES ($1, $2, 'OTHER', '非法', 'OTHER')
            """,
            uuid.uuid4(),
            org_id,
        )

    execute_sql(
        url,
        "INSERT INTO base.currency (id, code, name, minor_unit) VALUES ($1, 'CNY', '人民币', 2)",
        uuid.uuid4(),
    )
    with pytest.raises(asyncpg.exceptions.CheckViolationError):
        execute_sql(
            url,
            "INSERT INTO base.currency (id, code, name, minor_unit) "
            "VALUES ($1, 'cny', '人民币', 2)",
            uuid.uuid4(),
        )
    with pytest.raises(asyncpg.exceptions.CheckViolationError):
        execute_sql(
            url,
            "INSERT INTO base.currency (id, code, name, minor_unit) VALUES ($1, 'USD', '美元', 5)",
            uuid.uuid4(),
        )


def test_fx_rate_checks_and_unique_key(
    migrated_database: str,
    execute_sql: Callable[..., str],
) -> None:
    url = migrated_database
    for code, name in (("CNY", "人民币"), ("USD", "美元")):
        execute_sql(
            url,
            "INSERT INTO base.currency (id, code, name, minor_unit) VALUES ($1, $2, $3, 2)",
            uuid.uuid4(),
            code,
            name,
        )

    digest = hashlib.sha256("来源".encode()).hexdigest()
    execute_sql(
        url,
        """
        INSERT INTO base.fx_rate_reference
            (id, base_currency, quote_currency, rate, rate_date, source, source_digest)
        VALUES ($1, 'CNY', 'USD', 7.1, '2026-12-10', '来源', $2)
        """,
        uuid.uuid4(),
        digest,
    )
    with pytest.raises(asyncpg.exceptions.UniqueViolationError):
        execute_sql(
            url,
            """
            INSERT INTO base.fx_rate_reference
                (id, base_currency, quote_currency, rate, rate_date, source, source_digest)
            VALUES ($1, 'CNY', 'USD', 7.2, '2026-12-10', '来源', $2)
            """,
            uuid.uuid4(),
            digest,
        )
    with pytest.raises(asyncpg.exceptions.CheckViolationError):
        execute_sql(
            url,
            """
            INSERT INTO base.fx_rate_reference
                (id, base_currency, quote_currency, rate, rate_date, source, source_digest)
            VALUES ($1, 'CNY', 'USD', 0, '2026-12-11', '零', $2)
            """,
            uuid.uuid4(),
            hashlib.sha256(b"zero").hexdigest(),
        )
    with pytest.raises(asyncpg.exceptions.CheckViolationError):
        execute_sql(
            url,
            """
            INSERT INTO base.fx_rate_reference
                (id, base_currency, quote_currency, rate, rate_date, source, source_digest)
            VALUES ($1, 'CNY', 'CNY', 1, '2026-12-11', '同币种', $2)
            """,
            uuid.uuid4(),
            hashlib.sha256(b"same").hexdigest(),
        )
