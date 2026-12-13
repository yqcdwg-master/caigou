from __future__ import annotations

from collections.abc import Callable
from typing import Any

import asyncpg
import pytest


pytestmark = pytest.mark.integration

EXPECTED_ROLES = {
    "ADMIN",
    "APPLICANT",
    "AUDITOR",
    "BUYER",
    "FINANCE_CLERK",
    "INTEGRATION",
    "PURCHASE_MANAGER",
    "RECEIVER",
}

EXPECTED_ROLE_PERMISSIONS = {
    "BUYER": {
        "base_data:read",
        "fx_rate:read",
        "fx_rate:register",
        "supplier:import",
        "supplier:read",
    },
    "PURCHASE_MANAGER": {
        "base_data:read",
        "fx_rate:read",
        "supplier:read",
    },
    "AUDITOR": {
        "base_data:read",
        "fx_rate:read",
        "iam_user:read",
        "supplier:read",
    },
    "ADMIN": {
        "base_data:manage",
        "base_data:read",
        "iam_role:manage",
        "iam_role:read",
        "iam_user:manage",
        "iam_user:read",
    },
    "INTEGRATION": {"supplier:import"},
}


def _counts(
    fetch_one: Callable[..., asyncpg.Record], database_url: str
) -> dict[str, int]:
    row = fetch_one(
        database_url,
        """
        SELECT
            (SELECT count(*) FROM iam.role) AS roles,
            (SELECT count(*) FROM iam.role_permission) AS role_permissions
        """,
    )
    return {"roles": row["roles"], "role_permissions": row["role_permissions"]}


def test_bootstrap_iam_writes_baseline_and_is_idempotent(
    bootstrapped_database: str,
    run_cli: Callable[[str, str, str], Any],
    fetch_one: Callable[..., asyncpg.Record],
    fetch_all: Callable[..., list[asyncpg.Record]],
) -> None:
    database_url = bootstrapped_database
    first_counts = _counts(fetch_one, database_url)

    roles = fetch_all(database_url, "SELECT code FROM iam.role ORDER BY code")
    assert {row["code"] for row in roles} == EXPECTED_ROLES
    assert first_counts == {"roles": 8, "role_permissions": 19}

    rows = fetch_all(
        database_url,
        """
        SELECT r.code AS role_code, rp.permission_code
        FROM iam.role_permission rp
        JOIN iam.role r ON r.id = rp.role_id
        ORDER BY r.code, rp.permission_code
        """,
    )
    actual_permissions: dict[str, set[str]] = {}
    for row in rows:
        actual_permissions.setdefault(row["role_code"], set()).add(
            row["permission_code"]
        )
    assert actual_permissions == EXPECTED_ROLE_PERMISSIONS

    metadata = {
        row["code"]: (row["role_type"], row["default_scope"], row["status"])
        for row in fetch_all(
            database_url,
            "SELECT code, role_type, default_scope, status FROM iam.role",
        )
    }
    assert metadata["ADMIN"] == ("PLATFORM", "ORG", "ACTIVE")
    assert metadata["AUDITOR"] == ("PLATFORM", "ALL_AUDIT", "ACTIVE")
    assert metadata["APPLICANT"] == ("BUSINESS", "SELF", "ACTIVE")
    assert metadata["RECEIVER"] == ("BUSINESS", "ASSIGNED", "ACTIVE")
    assert metadata["INTEGRATION"] == ("INTEGRATION", "NONE", "ACTIVE")

    second = run_cli("caigou.cli.bootstrap_iam", database_url, "test")
    assert second.returncode == 0, second.stderr
    assert "roles_created=0" in second.stdout
    assert "role_permissions_created=0" in second.stdout
    assert _counts(fetch_one, database_url) == first_counts
    assert "password" not in second.stdout.lower()
    assert "token" not in second.stdout.lower()


def test_bootstrap_iam_rejects_unregistered_existing_permission(
    bootstrapped_database: str,
    run_cli: Callable[[str, str, str], Any],
    fetch_one: Callable[..., asyncpg.Record],
    execute_sql: Callable[..., str],
) -> None:
    database_url = bootstrapped_database
    auditor_id = fetch_one(
        database_url, "SELECT id FROM iam.role WHERE code = 'AUDITOR'"
    )["id"]
    execute_sql(
        database_url,
        """
        INSERT INTO iam.role_permission (role_id, permission_code)
        VALUES ($1, $2)
        """,
        auditor_id,
        "ghost:read",
    )

    result = run_cli("caigou.cli.bootstrap_iam", database_url, "test")

    assert result.returncode != 0
    assert "未注册的权限编码" in result.stderr
    assert "ghost:read" in result.stderr


def test_role_permission_code_check_constraint(
    bootstrapped_database: str,
    fetch_one: Callable[..., asyncpg.Record],
    execute_sql: Callable[..., str],
) -> None:
    database_url = bootstrapped_database
    admin_id = fetch_one(
        database_url, "SELECT id FROM iam.role WHERE code = 'ADMIN'"
    )["id"]

    with pytest.raises(asyncpg.exceptions.CheckViolationError):
        execute_sql(
            database_url,
            """
            INSERT INTO iam.role_permission (role_id, permission_code)
            VALUES ($1, $2)
            """,
            admin_id,
            "Bad Code",
        )
