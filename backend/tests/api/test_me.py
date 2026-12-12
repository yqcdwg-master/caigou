from __future__ import annotations

from collections.abc import Callable
from typing import Any
from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from caigou.api.auth import get_auth_provider
from caigou.main import app
from caigou.platform.iam.auth import AuthProviderUnavailableError
from caigou.platform.iam.providers.local import LocalAuthProvider
from caigou.platform.iam.service import authenticate


def _auth_headers(token: str, trace_id: str = "trace-me") -> dict[str, str]:
    return {"Authorization": f"Bearer {token}", "X-Trace-Id": trace_id}


def _assert_problem(response, *, status_code: int, code: str) -> None:
    assert response.status_code == status_code
    assert response.headers["content-type"].startswith("application/problem+json")
    body = response.json()
    assert body["code"] == code
    assert body["status"] == status_code
    assert body["traceId"]
    assert body["traceId"] == response.headers["X-Trace-Id"]
    # 响应不得回显 JWT 原文（JWT header 的 base64 前缀固定为 eyJ）。
    assert "eyJ" not in response.text


def test_me_returns_user_roles_scopes_and_sorted_actions(
    api_client: TestClient, make_token: Callable[..., str], hq_id: UUID
) -> None:
    response = api_client.get(
        "/api/v1/me",
        headers=_auth_headers(make_token("dev-admin"), trace_id="trace-admin"),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["user"] == {
        "id": "00000000-0000-0000-0000-000000000001",
        "subject": "dev-admin",
        "displayName": "管理员",
        "email": "admin@example.com",
        "status": "ACTIVE",
    }
    assert body["roles"] == [{"code": "ADMIN", "name": "管理员"}]
    assert body["organizations"] == [
        {"id": str(hq_id), "code": "ORG-HQ", "name": "总部"}
    ]
    assert body["departments"] == []
    assert body["scopes"] == [
        {"type": "ORG", "orgId": str(hq_id), "deptId": None}
    ]
    assert body["allowedActions"] == [
        "iam_role:manage",
        "iam_role:read",
        "iam_user:manage",
        "iam_user:read",
    ]
    assert response.headers["X-Trace-Id"] == "trace-admin"


def test_me_self_assignment_does_not_expand_data_scope(
    api_client: TestClient, make_token: Callable[..., str], hq_id: UUID, it_id: UUID
) -> None:
    response = api_client.get(
        "/api/v1/me", headers=_auth_headers(make_token("dev-applicant"))
    )

    assert response.status_code == 200
    body = response.json()
    assert body["scopes"] == [
        {"type": "SELF", "orgId": str(hq_id), "deptId": str(it_id)}
    ]
    # 归属组织/部门可用于展示，但不得成为 ORG/DEPT 数据范围。
    assert body["organizations"] == [
        {"id": str(hq_id), "code": "ORG-HQ", "name": "总部"}
    ]
    assert body["departments"] == [
        {"id": str(it_id), "code": "HQ-IT", "name": "总部 IT 部"}
    ]


@pytest.mark.asyncio
async def test_authenticate_keeps_self_scope_out_of_org_and_dept_ids(
    auth_provider: LocalAuthProvider,
    repository: Any,
    make_token: Callable[..., str],
) -> None:
    principal = await authenticate(
        auth_provider, repository, make_token("dev-applicant")
    )

    assert principal.subject == "dev-applicant"
    assert principal.org_ids == frozenset()
    assert principal.dept_ids == frozenset()
    assert principal.scope_types == frozenset({"SELF"})
    assert principal.roles == frozenset({"APPLICANT"})
    assert principal.permissions == frozenset()


def test_me_without_authorization_returns_unauthenticated(api_client: TestClient) -> None:
    response = api_client.get("/api/v1/me", headers={"X-Trace-Id": "trace-missing"})

    _assert_problem(response, status_code=401, code="UNAUTHENTICATED")
    assert response.headers["X-Trace-Id"] == "trace-missing"


def test_me_with_non_bearer_scheme_returns_unauthenticated(
    api_client: TestClient, make_token: Callable[..., str]
) -> None:
    response = api_client.get(
        "/api/v1/me",
        headers={"Authorization": f"Basic {make_token('dev-admin')}"},
    )

    _assert_problem(response, status_code=401, code="UNAUTHENTICATED")


def test_me_with_malformed_token_returns_token_invalid(api_client: TestClient) -> None:
    response = api_client.get(
        "/api/v1/me", headers={"Authorization": "Bearer not-a-jwt"}
    )

    _assert_problem(response, status_code=401, code="TOKEN_INVALID")


def test_me_with_wrong_audience_returns_token_invalid(
    api_client: TestClient, make_token: Callable[..., str]
) -> None:
    token = make_token("dev-admin", audience="another-api")
    response = api_client.get("/api/v1/me", headers=_auth_headers(token))

    _assert_problem(response, status_code=401, code="TOKEN_INVALID")


def test_me_with_expired_token_returns_token_expired(
    api_client: TestClient, make_token: Callable[..., str]
) -> None:
    token = make_token("dev-admin", expires_in=-60)
    response = api_client.get("/api/v1/me", headers=_auth_headers(token))

    _assert_problem(response, status_code=401, code="TOKEN_EXPIRED")


def test_me_for_disabled_user_returns_user_disabled(
    api_client: TestClient, make_token: Callable[..., str]
) -> None:
    response = api_client.get(
        "/api/v1/me", headers=_auth_headers(make_token("dev-disabled"))
    )

    _assert_problem(response, status_code=403, code="USER_DISABLED")


def test_me_for_unprovisioned_user_returns_user_not_provisioned(
    api_client: TestClient, make_token: Callable[..., str]
) -> None:
    response = api_client.get(
        "/api/v1/me", headers=_auth_headers(make_token("dev-unknown"))
    )

    _assert_problem(response, status_code=403, code="USER_NOT_PROVISIONED")


class UnavailableProvider:
    name = "oidc"

    async def verify(self, token: str) -> None:
        raise AuthProviderUnavailableError("JWKS_UNAVAILABLE", provider="oidc")


def test_me_maps_jwks_unavailable_to_503(
    api_client: TestClient, make_token: Callable[..., str]
) -> None:
    app.dependency_overrides[get_auth_provider] = lambda: UnavailableProvider()

    response = api_client.get("/api/v1/me", headers=_auth_headers(make_token("dev-admin")))

    _assert_problem(response, status_code=503, code="AUTH_PROVIDER_UNAVAILABLE")
