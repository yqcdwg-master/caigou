"""基础数据种子：双跑幂等、生产拒绝与内容查询。"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import asyncpg
import pytest


pytestmark = pytest.mark.integration


def _counts(
    fetch_one: Callable[..., asyncpg.Record], database_url: str
) -> dict[str, int]:
    row = fetch_one(
        database_url,
        """
        SELECT
            (SELECT count(*) FROM base.currency) AS currencies,
            (SELECT count(*) FROM base.uom) AS uoms,
            (SELECT count(*) FROM base.category) AS categories,
            (SELECT count(*) FROM base.delivery_location) AS locations,
            (SELECT count(*) FROM base.supplier) AS suppliers,
            (SELECT count(*) FROM base.supplier_contact) AS contacts
        """,
    )
    return dict(row)


def test_seed_base_data_is_idempotent(
    seeded_database: str,
    run_cli: Callable[[str, str, str], Any],
    fetch_one: Callable[..., asyncpg.Record],
    fetch_all: Callable[..., list[asyncpg.Record]],
) -> None:
    database_url = seeded_database
    first = run_cli("caigou.cli.seed_base_data", database_url, "local")
    assert first.returncode == 0, first.stderr
    assert "currencies_created=3" in first.stdout
    assert "uoms_created=4" in first.stdout
    assert "suppliers_created=3" in first.stdout

    counts = _counts(fetch_one, database_url)
    assert counts == {
        "currencies": 3,
        "uoms": 4,
        "categories": 4,
        "locations": 3,
        "suppliers": 3,
        "contacts": 3,
    }

    second = run_cli("caigou.cli.seed_base_data", database_url, "local")
    assert second.returncode == 0, second.stderr
    for marker in (
        "currencies_created=0",
        "uoms_created=0",
        "categories_created=0",
        "delivery_locations_created=0",
        "suppliers_created=0",
        "contacts_created=0",
    ):
        assert marker in second.stdout
    assert _counts(fetch_one, database_url) == counts
    assert "password" not in second.stdout.lower()
    assert "token" not in second.stdout.lower()

    statuses = {
        row["external_id"]: row["status"]
        for row in fetch_all(
            database_url,
            "SELECT external_id, status FROM base.supplier ORDER BY external_id",
        )
    }
    assert statuses == {
        "EXT-0001": "ACTIVE",
        "EXT-0002": "INACTIVE",
        "EXT-0003": "BLACKLISTED",
    }


def test_seed_base_data_refuses_prod(
    seeded_database: str,
    run_cli: Callable[[str, str, str], Any],
    fetch_one: Callable[..., asyncpg.Record],
) -> None:
    database_url = seeded_database
    run_cli("caigou.cli.seed_base_data", database_url, "local")
    before = _counts(fetch_one, database_url)

    result = run_cli("caigou.cli.seed_base_data", database_url, "prod")

    assert result.returncode != 0
    assert "拒绝" in result.stderr
    assert _counts(fetch_one, database_url) == before


def test_seed_base_data_requires_development_organizations(
    bootstrapped_database: str,
    run_cli: Callable[[str, str, str], Any],
    fetch_one: Callable[..., asyncpg.Record],
) -> None:
    database_url = bootstrapped_database
    result = run_cli("caigou.cli.seed_base_data", database_url, "local")

    assert result.returncode != 0
    assert "seed_dev" in result.stderr
    assert _counts(fetch_one, database_url)["suppliers"] == 0
