"""基础数据 API：组织范围、编码唯一、If-Match 与启停动作。"""

from __future__ import annotations

import uuid
from collections.abc import Callable
from typing import Any
from uuid import UUID

import httpx
import pytest

from caigou.platform.iam.principal import Principal


pytestmark = pytest.mark.integration

ADMIN_ID = UUID("00000000-0000-0000-0000-0000000000e1")


def _principal(
    *permissions: str,
    org_ids: frozenset[UUID] | None = None,
    scope_types: frozenset[str] = frozenset({"ORG"}),
) -> Principal:
    return Principal(
        user_id=ADMIN_ID,
        subject="dev-admin",
        display_name="管理员",
        email="admin@example.com",
        status="ACTIVE",
        org_ids=org_ids if org_ids is not None else frozenset(),
        dept_ids=frozenset(),
        roles=frozenset({"ADMIN"}),
        permissions=frozenset(permissions),
        scope_types=scope_types,
    )


def _assert_problem(response: httpx.Response, *, status: int, code: str) -> Any:
    assert response.status_code == status
    assert response.headers["content-type"].startswith("application/problem+json")
    body = response.json()
    assert body["code"] == code
    return body


async def test_category_crud_and_duplicate_code(
    base_api_client: httpx.AsyncClient,
    as_principal: Callable[[Principal], None],
    hq_id: UUID,
) -> None:
    as_principal(_principal("base_data:read", "base_data:manage", org_ids=frozenset({hq_id})))

    created = await base_api_client.post(
        "/api/v1/base-data/categories",
        json={
            "orgId": str(hq_id),
            "code": "IT-HARDWARE",
            "name": "IT 硬件",
            "goodsOrService": "GOODS",
        },
    )
    assert created.status_code == 201
    assert created.headers["ETag"] == '"1"'
    body = created.json()
    assert body["orgId"] == str(hq_id)
    assert body["orgCode"] == "ORG-HQ"
    assert body["status"] == "ACTIVE"
    assert body["version"] == 1
    assert created.headers["Location"].endswith(body["id"])

    duplicate = await base_api_client.post(
        "/api/v1/base-data/categories",
        json={
            "orgId": str(hq_id),
            "code": "IT-HARDWARE",
            "name": "重复",
            "goodsOrService": "GOODS",
        },
    )
    problem = _assert_problem(duplicate, status=409, code="DUPLICATE_CODE")
    assert problem["details"]["code"] == "IT-HARDWARE"

    listing = await base_api_client.get("/api/v1/base-data/categories")
    assert listing.status_code == 200
    assert listing.json()["page"]["totalElements"] == 1
    assert listing.json()["data"][0]["goodsOrService"] == "GOODS"

    detail = await base_api_client.get(
        f"/api/v1/base-data/categories/{body['id']}"
    )
    assert detail.status_code == 200
    assert detail.headers["ETag"] == '"1"'


async def test_update_requires_if_match_and_version(
    base_api_client: httpx.AsyncClient,
    as_principal: Callable[[Principal], None],
    hq_id: UUID,
) -> None:
    as_principal(_principal("base_data:read", "base_data:manage", org_ids=frozenset({hq_id})))
    created = (
        await base_api_client.post(
            "/api/v1/base-data/categories",
            json={
                "orgId": str(hq_id),
                "code": "IT-HARDWARE",
                "name": "IT 硬件",
                "goodsOrService": "GOODS",
            },
        )
    ).json()
    url = f"/api/v1/base-data/categories/{created['id']}"

    missing = await base_api_client.put(url, json={"name": "新名称"})
    _assert_problem(missing, status=428, code="PRECONDITION_REQUIRED")

    conflict = await base_api_client.put(
        url, json={"name": "新名称"}, headers={"If-Match": '"9"'}
    )
    problem = _assert_problem(conflict, status=409, code="VERSION_CONFLICT")
    assert problem["details"]["currentVersion"] == 1

    updated = await base_api_client.put(
        url,
        json={"name": "新名称", "goodsOrService": "SERVICE"},
        headers={"If-Match": '"1"'},
    )
    assert updated.status_code == 200
    assert updated.headers["ETag"] == '"2"'
    assert updated.json()["name"] == "新名称"
    assert updated.json()["goodsOrService"] == "SERVICE"


async def test_activate_deactivate_and_status_listing(
    base_api_client: httpx.AsyncClient,
    as_principal: Callable[[Principal], None],
    hq_id: UUID,
) -> None:
    as_principal(_principal("base_data:read", "base_data:manage", org_ids=frozenset({hq_id})))
    created = (
        await base_api_client.post(
            "/api/v1/base-data/uoms",
            json={"code": "PCS", "name": "个", "precision": 0},
        )
    ).json()
    url = f"/api/v1/base-data/uoms/{created['id']}/actions/deactivate"

    deactivated = await base_api_client.post(url, headers={"If-Match": '"1"'})
    assert deactivated.status_code == 200
    assert deactivated.json()["status"] == "INACTIVE"
    assert deactivated.headers["ETag"] == '"2"'

    active_only = (
        await base_api_client.get("/api/v1/base-data/uoms")
    ).json()
    assert active_only["data"] == []

    all_items = (
        await base_api_client.get(
            "/api/v1/base-data/uoms", params={"status": "ALL"}
        )
    ).json()
    assert len(all_items["data"]) == 1

    # 幂等：已是目标状态仍版本 +1。
    again = await base_api_client.post(url, headers={"If-Match": '"2"'})
    assert again.status_code == 200
    assert again.json()["version"] == 3


async def test_org_scope_filters_and_override_rejected(
    base_api_client: httpx.AsyncClient,
    as_principal: Callable[[Principal], None],
    hq_id: UUID,
    org2_id: UUID,
    audit_sink: Any,
) -> None:
    # 以 ALL_AUDIT 管理员建立两个组织的数据。
    as_principal(
        _principal(
            "base_data:read",
            "base_data:manage",
            org_ids=frozenset({hq_id, org2_id}),
        )
    )
    for org_id, code in ((hq_id, "HQ-CAT"), (org2_id, "ORG2-CAT")):
        response = await base_api_client.post(
            "/api/v1/base-data/categories",
            json={
                "orgId": str(org_id),
                "code": code,
                "name": code,
                "goodsOrService": "GOODS",
            },
        )
        assert response.status_code == 201

    as_principal(
        _principal(
            "base_data:read",
            "base_data:manage",
            org_ids=frozenset({hq_id}),
        )
    )
    listing = await base_api_client.get("/api/v1/base-data/categories")
    assert [item["code"] for item in listing.json()["data"]] == ["HQ-CAT"]

    denied = await base_api_client.get(
        "/api/v1/base-data/categories", params={"orgId": str(org2_id)}
    )
    _assert_problem(denied, status=403, code="DATA_SCOPE_DENIED")
    assert audit_sink.events[-1].reason == "CLIENT_SCOPE_OVERRIDE"

    forbidden_create = await base_api_client.post(
        "/api/v1/base-data/categories",
        json={
            "orgId": str(org2_id),
            "code": "ORG2-NEW",
            "name": "越权",
            "goodsOrService": "GOODS",
        },
    )
    _assert_problem(forbidden_create, status=403, code="DATA_SCOPE_DENIED")


async def test_cross_org_detail_returns_404_and_audits(
    base_api_client: httpx.AsyncClient,
    as_principal: Callable[[Principal], None],
    hq_id: UUID,
    org2_id: UUID,
    audit_sink: Any,
) -> None:
    as_principal(
        _principal(
            "base_data:read",
            "base_data:manage",
            org_ids=frozenset({hq_id, org2_id}),
        )
    )
    created = (
        await base_api_client.post(
            "/api/v1/base-data/delivery-locations",
            json={
                "orgId": str(org2_id),
                "code": "ORG2-SZ",
                "name": "深圳",
                "address": "南山区",
            },
        )
    ).json()

    as_principal(_principal("base_data:read", org_ids=frozenset({hq_id})))
    response = await base_api_client.get(
        f"/api/v1/base-data/delivery-locations/{created['id']}"
    )
    _assert_problem(response, status=404, code="RESOURCE_NOT_FOUND")
    assert audit_sink.events[-1].reason == "OUT_OF_SCOPE"

    missing = await base_api_client.get(
        f"/api/v1/base-data/delivery-locations/{uuid.uuid4()}"
    )
    _assert_problem(missing, status=404, code="RESOURCE_NOT_FOUND")


async def test_global_types_reject_org_param_and_validate_fields(
    base_api_client: httpx.AsyncClient,
    as_principal: Callable[[Principal], None],
    hq_id: UUID,
) -> None:
    as_principal(_principal("base_data:read", "base_data:manage", org_ids=frozenset({hq_id})))

    rejected = await base_api_client.get(
        "/api/v1/base-data/uoms", params={"orgId": str(hq_id)}
    )
    _assert_problem(rejected, status=422, code="VALIDATION_FAILED")

    bad_currency = await base_api_client.post(
        "/api/v1/base-data/currencies",
        json={"code": "cny", "name": "人民币", "minorUnit": 2},
    )
    _assert_problem(bad_currency, status=422, code="VALIDATION_FAILED")

    bad_precision = await base_api_client.post(
        "/api/v1/base-data/uoms",
        json={"code": "PCS", "name": "个", "precision": 9},
    )
    _assert_problem(bad_precision, status=422, code="VALIDATION_FAILED")

    invalid_sort = await base_api_client.get(
        "/api/v1/base-data/currencies", params={"sort": "password,asc"}
    )
    _assert_problem(invalid_sort, status=422, code="VALIDATION_FAILED")


async def test_manage_permission_is_required(
    base_api_client: httpx.AsyncClient,
    as_principal: Callable[[Principal], None],
    hq_id: UUID,
) -> None:
    as_principal(_principal("base_data:read", org_ids=frozenset({hq_id})))
    response = await base_api_client.post(
        "/api/v1/base-data/uoms",
        json={"code": "PCS", "name": "个", "precision": 0},
    )
    _assert_problem(response, status=403, code="ACCESS_DENIED")

    as_principal(_principal(org_ids=frozenset({hq_id})))
    read = await base_api_client.get("/api/v1/base-data/uoms")
    _assert_problem(read, status=403, code="ACCESS_DENIED")
