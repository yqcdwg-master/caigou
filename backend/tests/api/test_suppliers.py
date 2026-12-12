"""供应商查询/导入 API：真实 PostgreSQL + 内存身份。"""

from __future__ import annotations

import uuid
from collections.abc import Callable
from typing import Any
from uuid import UUID

import httpx
import pytest

from caigou.platform.iam.principal import Principal


pytestmark = pytest.mark.integration

USER_ID = UUID("00000000-0000-0000-0000-0000000000f1")


def _principal(*permissions: str) -> Principal:
    return Principal(
        user_id=USER_ID,
        subject="dev-buyer",
        display_name="采购员",
        email="buyer@example.com",
        status="ACTIVE",
        org_ids=frozenset(),
        dept_ids=frozenset(),
        roles=frozenset({"BUYER"}),
        permissions=frozenset(permissions),
        scope_types=frozenset({"ORG"}),
    )


def _import_body(
    *,
    external_id: str = "EXT-0001",
    status: str = "ACTIVE",
    synced_at: str = "2026-12-12T10:30:00+08:00",
    name: str = "示例供应商",
) -> dict[str, Any]:
    return {
        "syncedAt": synced_at,
        "suppliers": [
            {
                "externalId": external_id,
                "code": f"SUP-{external_id}",
                "name": name,
                "status": status,
                "unifiedCreditCode": "91310000EXAMPLE0001",
                "contacts": [
                    {
                        "name": "张三",
                        "email": "zhang@example.com",
                        "phone": "13800000000",
                        "isPrimary": True,
                    }
                ],
            }
        ],
    }


def _assert_problem(response: httpx.Response, *, status: int, code: str) -> Any:
    assert response.status_code == status
    assert response.headers["content-type"].startswith("application/problem+json")
    body = response.json()
    assert body["code"] == code
    return body


async def test_import_first_time_and_detail(
    base_api_client: httpx.AsyncClient,
    as_principal: Callable[[Principal], None],
) -> None:
    as_principal(_principal("supplier:read", "supplier:import"))

    imported = await base_api_client.post(
        "/api/v1/suppliers/import", json=_import_body()
    )
    assert imported.status_code == 200
    body = imported.json()
    assert body["imported"] == 1
    assert body["updated"] == 0
    assert body["skippedStale"] == 0
    assert body["batchId"]

    listed = await base_api_client.get("/api/v1/suppliers")
    assert listed.status_code == 200
    data = listed.json()["data"]
    assert len(data) == 1
    assert data[0]["externalId"] == "EXT-0001"
    assert data[0]["status"] == "ACTIVE"
    assert data[0]["syncedAt"]

    detail = await base_api_client.get(f"/api/v1/suppliers/{data[0]['id']}")
    assert detail.status_code == 200
    assert detail.headers["ETag"] == '"1"'
    detail_body = detail.json()
    assert detail_body["contacts"] == [
        {
            "id": detail_body["contacts"][0]["id"],
            "name": "张三",
            "email": "zhang@example.com",
            "phone": "13800000000",
            "isPrimary": True,
        }
    ]


async def test_import_repeat_is_idempotent(
    base_api_client: httpx.AsyncClient,
    as_principal: Callable[[Principal], None],
) -> None:
    as_principal(_principal("supplier:read", "supplier:import"))

    first = await base_api_client.post(
        "/api/v1/suppliers/import", json=_import_body()
    )
    assert first.json()["imported"] == 1

    second = await base_api_client.post(
        "/api/v1/suppliers/import",
        json=_import_body(synced_at="2026-12-13T10:30:00+08:00", name="更新名称"),
    )
    assert second.status_code == 200
    assert second.json()["imported"] == 0
    assert second.json()["updated"] == 1

    listing = (await base_api_client.get("/api/v1/suppliers")).json()
    assert listing["page"]["totalElements"] == 1
    assert listing["data"][0]["name"] == "更新名称"
    detail = await base_api_client.get(
        f"/api/v1/suppliers/{listing['data'][0]['id']}"
    )
    assert len(detail.json()["contacts"]) == 1


async def test_import_stale_snapshot_is_skipped(
    base_api_client: httpx.AsyncClient,
    as_principal: Callable[[Principal], None],
) -> None:
    as_principal(_principal("supplier:read", "supplier:import"))
    await base_api_client.post(
        "/api/v1/suppliers/import",
        json=_import_body(synced_at="2026-12-13T10:30:00+08:00", name="新快照"),
    )

    stale = await base_api_client.post(
        "/api/v1/suppliers/import",
        json=_import_body(synced_at="2026-12-01T10:30:00+08:00", name="旧快照"),
    )
    assert stale.status_code == 200
    assert stale.json()["skippedStale"] == 1
    assert stale.json()["imported"] == 0
    assert stale.json()["updated"] == 0
    assert stale.json()["warnings"]

    listing = (await base_api_client.get("/api/v1/suppliers")).json()
    assert listing["data"][0]["name"] == "新快照"


async def test_import_structural_error_writes_nothing(
    base_api_client: httpx.AsyncClient,
    as_principal: Callable[[Principal], None],
) -> None:
    as_principal(_principal("supplier:read", "supplier:import"))

    body = {
        "syncedAt": "2026-12-12T10:30:00+08:00",
        "suppliers": [
            {
                "externalId": "EXT-0001",
                "code": "SUP-1",
                "name": "合法",
                "status": "ACTIVE",
            },
            {
                "externalId": "",
                "code": "SUP-2",
                "name": "非法",
                "status": "LOCKED",
            },
        ],
    }
    response = await base_api_client.post("/api/v1/suppliers/import", json=body)
    problem = _assert_problem(response, status=422, code="VALIDATION_FAILED")
    assert problem["fieldErrors"]
    assert problem["details"]["invalidRows"]
    assert "整批未写入" in problem["detail"]

    listing = (await base_api_client.get("/api/v1/suppliers")).json()
    assert listing["page"]["totalElements"] == 0


async def test_list_filters_status_and_keyword(
    base_api_client: httpx.AsyncClient,
    as_principal: Callable[[Principal], None],
) -> None:
    as_principal(_principal("supplier:read", "supplier:import"))
    await base_api_client.post(
        "/api/v1/suppliers/import",
        json={
            "syncedAt": "2026-12-12T10:30:00+08:00",
            "suppliers": [
                {
                    "externalId": "EXT-A",
                    "code": "SUP-A",
                    "name": "甲公司",
                    "status": "ACTIVE",
                },
                {
                    "externalId": "EXT-B",
                    "code": "SUP-B",
                    "name": "乙公司",
                    "status": "BLACKLISTED",
                },
            ],
        },
    )

    active = (
        await base_api_client.get("/api/v1/suppliers", params={"status": "ACTIVE"})
    ).json()
    assert [item["externalId"] for item in active["data"]] == ["EXT-A"]

    blacklisted = (
        await base_api_client.get(
            "/api/v1/suppliers", params={"status": "BLACKLISTED"}
        )
    ).json()
    assert [item["externalId"] for item in blacklisted["data"]] == ["EXT-B"]

    keyword = (
        await base_api_client.get("/api/v1/suppliers", params={"keyword": "乙"})
    ).json()
    assert [item["externalId"] for item in keyword["data"]] == ["EXT-B"]


async def test_suppliers_reject_org_params_and_require_permission(
    base_api_client: httpx.AsyncClient,
    as_principal: Callable[[Principal], None],
    audit_sink: Any,
) -> None:
    as_principal(_principal("supplier:read"))
    rejected = await base_api_client.get(
        "/api/v1/suppliers", params={"orgId": str(uuid.uuid4())}
    )
    _assert_problem(rejected, status=403, code="DATA_SCOPE_DENIED")
    assert audit_sink.events[-1].reason == "CLIENT_SCOPE_OVERRIDE"

    as_principal(_principal())
    denied = await base_api_client.get("/api/v1/suppliers")
    _assert_problem(denied, status=403, code="ACCESS_DENIED")
    assert audit_sink.events[-1].reason == "MISSING_PERMISSION"


async def test_missing_supplier_returns_404(
    base_api_client: httpx.AsyncClient,
    as_principal: Callable[[Principal], None],
) -> None:
    as_principal(_principal("supplier:read"))
    response = await base_api_client.get(f"/api/v1/suppliers/{uuid.uuid4()}")
    _assert_problem(response, status=404, code="RESOURCE_NOT_FOUND")


async def test_import_requires_permission(
    base_api_client: httpx.AsyncClient,
    as_principal: Callable[[Principal], None],
) -> None:
    as_principal(_principal("supplier:read"))
    response = await base_api_client.post(
        "/api/v1/suppliers/import", json=_import_body()
    )
    _assert_problem(response, status=403, code="ACCESS_DENIED")
