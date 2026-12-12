from __future__ import annotations

import uuid
from collections.abc import Callable
from typing import Any

import asyncpg
import pytest


pytestmark = pytest.mark.integration

EXPECTED_COUNTS = {
    "organizations": 2,
    "departments": 3,
    "users": 11,
    "user_roles": 11,
}

EXPECTED_SCOPE_COUNTS = {
    "SELF": 4,
    "DEPT": 1,
    "ORG": 5,
    "ALL_AUDIT": 1,
}


def _counts(
    fetch_one: Callable[..., asyncpg.Record], database_url: str
) -> dict[str, int]:
    row = fetch_one(
        database_url,
        """
        SELECT
            (SELECT count(*) FROM iam.organization) AS organizations,
            (SELECT count(*) FROM iam.department) AS departments,
            (SELECT count(*) FROM iam.app_user) AS users,
            (SELECT count(*) FROM iam.user_role) AS user_roles
        """,
    )
    return dict(row)


def test_seed_dev_is_idempotent(
    seeded_database: str,
    run_cli: Callable[[str, str, str], Any],
    fetch_one: Callable[..., asyncpg.Record],
) -> None:
    database_url = seeded_database
    first_counts = _counts(fetch_one, database_url)
    assert first_counts == EXPECTED_COUNTS

    second = run_cli("caigou.cli.seed_dev", database_url, "local")

    assert second.returncode == 0, second.stderr
    assert "organizations_created=0" in second.stdout
    assert "departments_created=0" in second.stdout
    assert "users_created=0" in second.stdout
    assert "user_roles_created=0" in second.stdout
    assert _counts(fetch_one, database_url) == first_counts
    assert "password" not in second.stdout.lower()
    assert "token" not in second.stdout.lower()


def test_seed_dev_scope_shapes_and_org_consistency(
    seeded_database: str,
    fetch_all: Callable[..., list[asyncpg.Record]],
) -> None:
    database_url = seeded_database

    scope_counts = {
        row["scope_type"]: row["count"]
        for row in fetch_all(
            database_url,
            """
            SELECT scope_type, count(*) AS count
            FROM iam.user_role
            GROUP BY scope_type
            """,
        )
    }
    assert scope_counts == EXPECTED_SCOPE_COUNTS

    mismatches = fetch_all(
        database_url,
        """
        SELECT ur.id
        FROM iam.user_role ur
        JOIN iam.department d ON d.id = ur.dept_id
        WHERE ur.dept_id IS NOT NULL
          AND ur.org_id IS DISTINCT FROM d.org_id
        """,
    )
    assert mismatches == []

    disabled = fetch_all(
        database_url,
        "SELECT status FROM iam.app_user WHERE subject = 'dev-disabled'",
    )
    assert [row["status"] for row in disabled] == ["DISABLED"]

    organizations = fetch_all(
        database_url, "SELECT code FROM iam.organization ORDER BY code"
    )
    assert [row["code"] for row in organizations] == ["ORG-HQ", "ORG2"]

    departments = fetch_all(
        database_url, "SELECT code FROM iam.department ORDER BY code"
    )
    assert [row["code"] for row in departments] == ["HQ-FIN", "HQ-IT", "ORG2-IT"]


def test_seed_dev_rejects_invalid_scope_shapes(
    seeded_database: str,
    fetch_one: Callable[..., asyncpg.Record],
    execute_sql: Callable[..., str],
) -> None:
    database_url = seeded_database
    user_id = fetch_one(
        database_url, "SELECT id FROM iam.app_user WHERE subject = 'dev-admin'"
    )["id"]
    role_id = fetch_one(
        database_url, "SELECT id FROM iam.role WHERE code = 'ADMIN'"
    )["id"]
    org_id = fetch_one(
        database_url, "SELECT id FROM iam.organization WHERE code = 'ORG-HQ'"
    )["id"]
    dept_id = fetch_one(
        database_url, "SELECT id FROM iam.department WHERE code = 'HQ-IT'"
    )["id"]

    invalid_scopes = [
        ("DEPT", org_id, None),
        ("DEPT", None, dept_id),
        ("ORG", org_id, dept_id),
        ("ALL_AUDIT", org_id, None),
    ]
    for scope_type, scope_org, scope_dept in invalid_scopes:
        with pytest.raises(asyncpg.exceptions.CheckViolationError):
            execute_sql(
                database_url,
                """
                INSERT INTO iam.user_role
                    (id, user_id, role_id, org_id, dept_id, scope_type)
                VALUES ($1, $2, $3, $4, $5, $6)
                """,
                uuid.uuid4(),
                user_id,
                role_id,
                scope_org,
                scope_dept,
                scope_type,
            )


def test_seed_dev_refuses_prod(
    seeded_database: str,
    run_cli: Callable[[str, str, str], Any],
    fetch_one: Callable[..., asyncpg.Record],
) -> None:
    database_url = seeded_database
    before = _counts(fetch_one, database_url)

    result = run_cli("caigou.cli.seed_dev", database_url, "prod")

    assert result.returncode != 0
    assert "拒绝" in result.stderr
    assert _counts(fetch_one, database_url) == before
