"""手工汇率 API：十进制字符串、唯一键与权限。"""

from __future__ import annotations

import uuid
from collections.abc import Callable
from typing import Any
from uuid import UUID

import httpx
import pytest

from caigou.platform.iam.principal import Principal


pytestmark = pytest.mark.integration

ADMIN_ID = UUID("00000000-0000-0000-0000-0000000000e2")
BUYER_ID = UUID("00000000-0000-0000-0000-0000000000f2")


def _principal(*permissions: str, scope_types: frozenset[str] = frozenset({"ORG"})) -> Principal:
    return Principal(
        user_id=BUYER_ID,
        subject="dev-buyer",
        display_name="采购员",
        email="buyer@example.com",
        status="ACTIVE",
        org_ids=frozenset(),
        dept_ids=frozenset(),
        roles=frozenset({"BUYER"}),
        permissions=frozenset(permissions),
        scope_types=scope_types,
    )


def _rate_body(**overrides: Any) -> dict[str, Any]:
    body: dict[str, Any] = {
        "baseCurrency": "CNY",
        "quoteCurrency": "USD",
        "rate": "7.1234",
        "rateDate": "2026-12-10",
        "source": "中国外汇交易中心 2026-12-10 中间价",
    }
    body.update(overrides)
    return body


def _assert_problem(response: httpx.Response, *, status: int, code: str) -> Any:
    assert response.status_code == status
    assert response.headers["content-type"].startswith("application/problem+json")
    body = response.json()
    assert body["code"] == code
    return body


async def _seed_currencies(
    client: httpx.AsyncClient,
    as_principal: Callable[[Principal], None],
) -> None:
    admin = Principal(
        user_id=ADMIN_ID,
        subject="dev-admin",
        display_name="管理员",
        email="admin@example.com",
        status="ACTIVE",
        org_ids=frozenset(),
        dept_ids=frozenset(),
        roles=frozenset({"ADMIN"}),
        permissions=frozenset({"base_data:read", "base_data:manage"}),
        scope_types=frozenset({"ORG"}),
    )
    as_principal(admin)
    for code, name, minor_unit in (
        ("CNY", "人民币", 2),
        ("USD", "美元", 2),
        ("EUR", "欧元", 2),
    ):
        response = await client.post(
            "/api/v1/base-data/currencies",
            json={"code": code, "name": name, "minorUnit": minor_unit},
        )
        assert response.status_code == 201


async def test_register_and_query_fx_rate(
    base_api_client: httpx.AsyncClient,
    as_principal: Callable[[Principal], None],
) -> None:
    await _seed_currencies(base_api_client, as_principal)
    as_principal(_principal("fx_rate:read", "fx_rate:register"))

    created = await base_api_client.post(
        "/api/v1/fx-rates", json=_rate_body()
    )
    assert created.status_code == 201
    body = created.json()
    assert body["rate"] == "7.1234000000"
    assert body["rateDate"] == "2026-12-10"
    assert body["attachmentId"] is None
    assert body["source"] == "中国外汇交易中心 2026-12-10 中间价"

    detail = await base_api_client.get(f"/api/v1/fx-rates/{body['id']}")
    assert detail.status_code == 200
    assert detail.headers["ETag"] == '"1"'
    assert detail.json()["rate"] == "7.1234000000"

    listing = await base_api_client.get(
        "/api/v1/fx-rates",
        params={"baseCurrency": "CNY", "quoteCurrency": "USD"},
    )
    assert listing.status_code == 200
    assert listing.json()["page"]["totalElements"] == 1


async def test_duplicate_rate_reference_returns_409(
    base_api_client: httpx.AsyncClient,
    as_principal: Callable[[Principal], None],
) -> None:
    await _seed_currencies(base_api_client, as_principal)
    as_principal(_principal("fx_rate:read", "fx_rate:register"))
    first = await base_api_client.post("/api/v1/fx-rates", json=_rate_body())
    assert first.status_code == 201

    duplicate = await base_api_client.post("/api/v1/fx-rates", json=_rate_body())
    problem = _assert_problem(
        duplicate, status=409, code="DUPLICATE_RATE_REFERENCE"
    )
    assert problem["details"]["existingId"] == first.json()["id"]

    another_source = await base_api_client.post(
        "/api/v1/fx-rates", json=_rate_body(source="另一来源")
    )
    assert another_source.status_code == 201


@pytest.mark.parametrize(
    "overrides",
    [
        {"rate": "1e-3"},
        {"rate": "0"},
        {"rate": "-1"},
        {"rate": "1.12345678901"},
        {"rate": 7.1234},
        {"rateDate": "2026/12/10"},
        {"source": ""},
        {"quoteCurrency": "CNY"},
        {"quoteCurrency": "ZZZ"},
    ],
)
async def test_invalid_rate_requests_return_422(
    base_api_client: httpx.AsyncClient,
    as_principal: Callable[[Principal], None],
    overrides: dict[str, Any],
) -> None:
    await _seed_currencies(base_api_client, as_principal)
    as_principal(_principal("fx_rate:read", "fx_rate:register"))
    response = await base_api_client.post(
        "/api/v1/fx-rates", json=_rate_body(**overrides)
    )
    problem = _assert_problem(response, status=422, code="VALIDATION_FAILED")
    assert problem["fieldErrors"]


async def test_attachment_id_is_rejected(
    base_api_client: httpx.AsyncClient,
    as_principal: Callable[[Principal], None],
) -> None:
    await _seed_currencies(base_api_client, as_principal)
    as_principal(_principal("fx_rate:read", "fx_rate:register"))
    response = await base_api_client.post(
        "/api/v1/fx-rates",
        json=_rate_body(attachmentId=str(uuid.uuid4())),
    )
    problem = _assert_problem(response, status=422, code="VALIDATION_FAILED")
    assert problem["fieldErrors"][0]["code"] == "ATTACHMENT_NOT_SUPPORTED"


async def test_fx_rate_permissions(
    base_api_client: httpx.AsyncClient,
    as_principal: Callable[[Principal], None],
) -> None:
    as_principal(_principal())
    read = await base_api_client.get("/api/v1/fx-rates")
    _assert_problem(read, status=403, code="ACCESS_DENIED")

    as_principal(_principal("fx_rate:read"))
    create = await base_api_client.post("/api/v1/fx-rates", json=_rate_body())
    _assert_problem(create, status=403, code="ACCESS_DENIED")

    missing = await base_api_client.get(f"/api/v1/fx-rates/{uuid.uuid4()}")
    _assert_problem(missing, status=404, code="RESOURCE_NOT_FOUND")
