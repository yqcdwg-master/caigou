from __future__ import annotations

import uuid
from collections.abc import Callable
from typing import Any
from uuid import UUID

from fastapi.testclient import TestClient

from caigou.api.auth import get_current_principal
from caigou.main import app
from caigou.platform.iam.principal import Principal


def _headers(token: str, trace_id: str = "trace-iam") -> dict[str, str]:
    return {"Authorization": f"Bearer {token}", "X-Trace-Id": trace_id}


def _emails(body: dict[str, Any]) -> set[str]:
    return {item["email"] for item in body["data"]}


def _assert_problem(response, *, status_code: int, code: str) -> dict[str, Any]:
    assert response.status_code == status_code
    assert response.headers["content-type"].startswith("application/problem+json")
    body = response.json()
    assert body["code"] == code
    assert body["status"] == status_code
    assert body["traceId"]
    assert body["traceId"] == response.headers["X-Trace-Id"]
    return body


ADMIN_EMAILS = {
    "admin@example.com",
    "applicant@example.com",
    "disabled@example.com",
    "deptbuyer@example.com",
    "orgbuyer@example.com",
    "selfreader@example.com",
    "fin@example.com",
}
DEPT_EMAILS = {
    "applicant@example.com",
    "disabled@example.com",
    "deptbuyer@example.com",
    "selfreader@example.com",
}


def test_org_scope_list_returns_only_org_members(
    api_client: TestClient, make_token: Callable[..., str]
) -> None:
    response = api_client.get(
        "/api/v1/iam/users", headers=_headers(make_token("dev-admin"))
    )

    assert response.status_code == 200
    body = response.json()
    assert _emails(body) == ADMIN_EMAILS
    assert body["page"] == {
        "number": 0,
        "size": 20,
        "totalElements": len(ADMIN_EMAILS),
        "totalPages": 1,
    }
    for item in body["data"]:
        assert set(item) == {
            "id",
            "displayName",
            "email",
            "status",
            "roles",
            "orgIds",
            "deptIds",
        }


def test_list_summary_aggregates_affiliations_from_enabled_grants(
    api_client: TestClient,
    make_token: Callable[..., str],
    hq_id: UUID,
    it_id: UUID,
) -> None:
    response = api_client.get(
        "/api/v1/iam/users", headers=_headers(make_token("dev-admin"))
    )

    assert response.status_code == 200
    by_email = {item["email"]: item for item in response.json()["data"]}

    applicant = by_email["applicant@example.com"]
    assert applicant["roles"] == ["APPLICANT"]
    assert applicant["orgIds"] == [str(hq_id)]
    assert applicant["deptIds"] == [str(it_id)]

    dept_buyer = by_email["deptbuyer@example.com"]
    assert dept_buyer["orgIds"] == [str(hq_id)]
    assert dept_buyer["deptIds"] == [str(it_id)]


def test_dept_scope_list_returns_only_same_department(
    api_client: TestClient, make_token: Callable[..., str]
) -> None:
    response = api_client.get(
        "/api/v1/iam/users", headers=_headers(make_token("dev-dept-buyer"))
    )

    assert response.status_code == 200
    body = response.json()
    assert _emails(body) == DEPT_EMAILS
    assert body["page"]["totalElements"] == len(DEPT_EMAILS)


def test_self_scope_list_returns_only_self(
    api_client: TestClient,
    make_token: Callable[..., str],
    user_ids: dict[str, UUID],
) -> None:
    response = api_client.get(
        "/api/v1/iam/users", headers=_headers(make_token("dev-self-reader"))
    )

    assert response.status_code == 200
    body = response.json()
    assert [item["id"] for item in body["data"]] == [str(user_ids["self_reader"])]
    assert body["page"]["totalElements"] == 1


def test_all_audit_scope_returns_every_user(
    api_client: TestClient, make_token: Callable[..., str]
) -> None:
    response = api_client.get(
        "/api/v1/iam/users", headers=_headers(make_token("dev-auditor"))
    )

    assert response.status_code == 200
    body = response.json()
    assert body["page"]["totalElements"] == 10
    assert "applicant2@example.com" in _emails(body)
    assert "org2buyer@example.com" in _emails(body)


def test_empty_scope_with_read_permission_returns_empty_list(
    api_client: TestClient, user_ids: dict[str, UUID]
) -> None:
    principal = Principal(
        user_id=user_ids["admin"],
        subject="dev-empty",
        display_name="空范围",
        email="empty@example.com",
        status="ACTIVE",
        org_ids=frozenset(),
        dept_ids=frozenset(),
        roles=frozenset(),
        permissions=frozenset({"iam_user:read"}),
        scope_types=frozenset(),
    )
    app.dependency_overrides[get_current_principal] = lambda: principal
    try:
        response = api_client.get("/api/v1/iam/users")
    finally:
        app.dependency_overrides.pop(get_current_principal, None)

    assert response.status_code == 200
    body = response.json()
    assert body["data"] == []
    assert body["page"]["totalElements"] == 0


def test_org_id_query_param_is_rejected(
    api_client: TestClient, make_token: Callable[..., str]
) -> None:
    response = api_client.get(
        "/api/v1/iam/users",
        headers=_headers(make_token("dev-admin")),
        params={"orgId": str(uuid.uuid4())},
    )

    body = _assert_problem(response, status_code=403, code="DATA_SCOPE_DENIED")
    assert "data" not in body


def test_empty_org_id_query_param_is_still_rejected(
    api_client: TestClient, make_token: Callable[..., str]
) -> None:
    response = api_client.get(
        "/api/v1/iam/users",
        headers=_headers(make_token("dev-admin")),
        params={"orgId": ""},
    )

    _assert_problem(response, status_code=403, code="DATA_SCOPE_DENIED")


def test_dept_id_query_param_is_rejected(
    api_client: TestClient, make_token: Callable[..., str]
) -> None:
    response = api_client.get(
        "/api/v1/iam/users",
        headers=_headers(make_token("dev-admin")),
        params={"deptId": str(uuid.uuid4())},
    )

    body = _assert_problem(response, status_code=403, code="DATA_SCOPE_DENIED")
    assert "data" not in body


def test_list_requires_iam_user_read(
    api_client: TestClient, make_token: Callable[..., str]
) -> None:
    response = api_client.get(
        "/api/v1/iam/users", headers=_headers(make_token("dev-applicant"))
    )

    _assert_problem(response, status_code=403, code="ACCESS_DENIED")


def test_pagination_limits_and_reports_totals(
    api_client: TestClient, make_token: Callable[..., str]
) -> None:
    response = api_client.get(
        "/api/v1/iam/users",
        headers=_headers(make_token("dev-admin")),
        params={"page": 0, "size": 2},
    )

    assert response.status_code == 200
    body = response.json()
    assert len(body["data"]) == 2
    assert body["page"] == {
        "number": 0,
        "size": 2,
        "totalElements": len(ADMIN_EMAILS),
        "totalPages": 4,
    }


def test_status_filter(
    api_client: TestClient, make_token: Callable[..., str]
) -> None:
    headers = _headers(make_token("dev-admin"))

    disabled = api_client.get(
        "/api/v1/iam/users", headers=headers, params={"status": "DISABLED"}
    ).json()
    assert _emails(disabled) == {"disabled@example.com"}

    active = api_client.get(
        "/api/v1/iam/users", headers=headers, params={"status": "ACTIVE"}
    ).json()
    assert _emails(active) == ADMIN_EMAILS - {"disabled@example.com"}


def test_q_filter_is_case_insensitive_contains(
    api_client: TestClient, make_token: Callable[..., str]
) -> None:
    response = api_client.get(
        "/api/v1/iam/users",
        headers=_headers(make_token("dev-admin")),
        params={"q": "BUYER"},
    )

    assert response.status_code == 200
    body = response.json()
    assert _emails(body) == {
        "deptbuyer@example.com",
        "orgbuyer@example.com",
    }
    assert body["page"]["totalElements"] == len(body["data"]) == 2


def test_sort_whitelist_applies(
    api_client: TestClient, make_token: Callable[..., str]
) -> None:
    response = api_client.get(
        "/api/v1/iam/users",
        headers=_headers(make_token("dev-admin")),
        params={"sort": "email,desc"},
    )

    assert response.status_code == 200
    emails = [item["email"] for item in response.json()["data"]]
    assert emails == sorted(emails, reverse=True)


def test_invalid_sort_field_returns_validation_failed(
    api_client: TestClient, make_token: Callable[..., str]
) -> None:
    response = api_client.get(
        "/api/v1/iam/users",
        headers=_headers(make_token("dev-admin")),
        params={"sort": "password,asc"},
    )

    _assert_problem(response, status_code=422, code="VALIDATION_FAILED")


def test_invalid_sort_direction_returns_validation_failed(
    api_client: TestClient, make_token: Callable[..., str]
) -> None:
    response = api_client.get(
        "/api/v1/iam/users",
        headers=_headers(make_token("dev-admin")),
        params={"sort": "email,sideways"},
    )

    _assert_problem(response, status_code=422, code="VALIDATION_FAILED")


def test_invalid_status_returns_validation_failed(
    api_client: TestClient, make_token: Callable[..., str]
) -> None:
    response = api_client.get(
        "/api/v1/iam/users",
        headers=_headers(make_token("dev-admin")),
        params={"status": "LOCKED"},
    )

    _assert_problem(response, status_code=422, code="VALIDATION_FAILED")


def test_size_out_of_range_returns_validation_failed(
    api_client: TestClient, make_token: Callable[..., str]
) -> None:
    headers = _headers(make_token("dev-admin"))
    for size in (0, 101):
        response = api_client.get(
            "/api/v1/iam/users", headers=headers, params={"size": size}
        )
        _assert_problem(response, status_code=422, code="VALIDATION_FAILED")


def test_negative_page_returns_validation_failed(
    api_client: TestClient, make_token: Callable[..., str]
) -> None:
    response = api_client.get(
        "/api/v1/iam/users",
        headers=_headers(make_token("dev-admin")),
        params={"page": -1},
    )

    _assert_problem(response, status_code=422, code="VALIDATION_FAILED")


def test_detail_returns_user_and_assignments(
    api_client: TestClient,
    make_token: Callable[..., str],
    user_ids: dict[str, UUID],
    hq_id: UUID,
    it_id: UUID,
) -> None:
    response = api_client.get(
        f"/api/v1/iam/users/{user_ids['applicant']}",
        headers=_headers(make_token("dev-admin")),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == str(user_ids["applicant"])
    assert body["subject"] == "dev-applicant"
    assert body["displayName"] == "张申请"
    assert body["email"] == "applicant@example.com"
    assert body["status"] == "ACTIVE"
    assert body["createdAt"]
    assert body["updatedAt"]
    assert body["assignments"] == [
        {
            "roleCode": "APPLICANT",
            "roleName": "申请人",
            "scopeType": "SELF",
            "orgId": str(hq_id),
            "orgCode": "ORG-HQ",
            "deptId": str(it_id),
            "deptCode": "HQ-IT",
            "status": "ACTIVE",
        }
    ]


def test_detail_out_of_scope_is_indistinguishable_from_missing(
    api_client: TestClient,
    make_token: Callable[..., str],
    user_ids: dict[str, UUID],
) -> None:
    headers = _headers(make_token("dev-admin"))

    out_of_scope = api_client.get(
        f"/api/v1/iam/users/{user_ids['applicant2']}", headers=headers
    )
    missing = api_client.get(
        f"/api/v1/iam/users/{uuid.uuid4()}", headers=headers
    )

    out_body = _assert_problem(
        out_of_scope, status_code=404, code="RESOURCE_NOT_FOUND"
    )
    missing_body = _assert_problem(
        missing, status_code=404, code="RESOURCE_NOT_FOUND"
    )
    assert set(out_body) == set(missing_body)


def test_detail_requires_iam_user_read(
    api_client: TestClient,
    make_token: Callable[..., str],
    user_ids: dict[str, UUID],
) -> None:
    response = api_client.get(
        f"/api/v1/iam/users/{user_ids['applicant']}",
        headers=_headers(make_token("dev-applicant")),
    )

    _assert_problem(response, status_code=403, code="ACCESS_DENIED")
