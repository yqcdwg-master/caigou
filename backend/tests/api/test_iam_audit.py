"""安全审计接入测试：动作拒绝、范围覆盖、详情越权、禁用用户与审计失败。"""

from __future__ import annotations

import logging
import uuid
from collections.abc import Callable
from typing import Any

from fastapi.testclient import TestClient

from caigou.api.auth import get_auth_provider, get_security_audit_sink
from caigou.main import app
from caigou.platform.iam.auth import AuthProviderUnavailableError
from caigou.platform.iam.security_audit import (
    ACTION_ACTION_DENIED,
    ACTION_SCOPE_DENIED,
    ACTION_USER_DISABLED,
    REASON_CLIENT_SCOPE_OVERRIDE,
    REASON_MISSING_PERMISSION,
    REASON_OUT_OF_SCOPE,
    REASON_USER_DISABLED,
    SECURITY_AUDIT_WRITE_FAILED,
)


def _headers(token: str, trace_id: str = "trace-audit") -> dict[str, str]:
    return {"Authorization": f"Bearer {token}", "X-Trace-Id": trace_id}


def _assert_problem(response: Any, *, status_code: int, code: str) -> dict[str, Any]:
    assert response.status_code == status_code
    assert response.headers["content-type"].startswith("application/problem+json")
    body = response.json()
    assert body["code"] == code
    assert body["traceId"] == response.headers["X-Trace-Id"]
    return body


def test_missing_permission_writes_action_denied_audit(
    api_client: TestClient,
    make_token: Callable[..., str],
    audit_sink: Any,
    user_ids: dict[str, uuid.UUID],
) -> None:
    response = api_client.get(
        "/api/v1/iam/users",
        headers=_headers(make_token("dev-applicant"), trace_id="trace-action"),
    )

    _assert_problem(response, status_code=403, code="ACCESS_DENIED")

    assert len(audit_sink.events) == 1
    event = audit_sink.events[0]
    assert event.action == ACTION_ACTION_DENIED
    assert event.reason == REASON_MISSING_PERMISSION
    assert event.actor_id == user_ids["applicant"]
    assert event.aggregate_type == "IAM_USER"
    assert event.aggregate_id == user_ids["applicant"]
    assert event.trace_id == "trace-action"
    assert event.path == "/api/v1/iam/users"
    # before/after 不得携带任何敏感信息。
    assert event.before_json is None
    assert event.after_json is None


def test_client_scope_override_writes_scope_audit(
    api_client: TestClient,
    make_token: Callable[..., str],
    audit_sink: Any,
    user_ids: dict[str, uuid.UUID],
) -> None:
    response = api_client.get(
        "/api/v1/iam/users",
        headers=_headers(make_token("dev-admin"), trace_id="trace-override"),
        params={"orgId": str(uuid.uuid4())},
    )

    _assert_problem(response, status_code=403, code="DATA_SCOPE_DENIED")

    assert len(audit_sink.events) == 1
    event = audit_sink.events[0]
    assert event.action == ACTION_SCOPE_DENIED
    assert event.reason == REASON_CLIENT_SCOPE_OVERRIDE
    assert event.actor_id == user_ids["admin"]
    assert event.aggregate_id == user_ids["admin"]
    assert event.trace_id == "trace-override"
    assert event.after_json == {"params": ["orgId"]}


def test_detail_out_of_scope_writes_scope_audit(
    api_client: TestClient,
    make_token: Callable[..., str],
    audit_sink: Any,
    user_ids: dict[str, uuid.UUID],
) -> None:
    response = api_client.get(
        f"/api/v1/iam/users/{user_ids['applicant2']}",
        headers=_headers(make_token("dev-admin"), trace_id="trace-detail"),
    )

    _assert_problem(response, status_code=404, code="RESOURCE_NOT_FOUND")

    assert len(audit_sink.events) == 1
    event = audit_sink.events[0]
    assert event.action == ACTION_SCOPE_DENIED
    assert event.reason == REASON_OUT_OF_SCOPE
    assert event.actor_id == user_ids["admin"]
    assert event.aggregate_id == user_ids["applicant2"]
    assert event.trace_id == "trace-detail"


def test_detail_missing_object_does_not_write_audit(
    api_client: TestClient,
    make_token: Callable[..., str],
    audit_sink: Any,
) -> None:
    response = api_client.get(
        f"/api/v1/iam/users/{uuid.uuid4()}",
        headers=_headers(make_token("dev-admin")),
    )

    _assert_problem(response, status_code=404, code="RESOURCE_NOT_FOUND")
    assert audit_sink.events == []


def test_disabled_user_is_denied_immediately_and_audited(
    api_client: TestClient,
    make_token: Callable[..., str],
    repository: Any,
    audit_sink: Any,
    user_ids: dict[str, uuid.UUID],
) -> None:
    # 同一令牌在用户启用时可用；停用后无需重新签发即被拒绝。
    token = make_token("dev-applicant")
    active = api_client.get("/api/v1/me", headers=_headers(token))
    assert active.status_code == 200

    repository.set_user_status("dev-applicant", "DISABLED")
    response = api_client.get(
        "/api/v1/me", headers=_headers(token, trace_id="trace-disabled")
    )

    _assert_problem(response, status_code=403, code="USER_DISABLED")
    assert len(audit_sink.events) == 1
    event = audit_sink.events[0]
    assert event.action == ACTION_USER_DISABLED
    assert event.reason == REASON_USER_DISABLED
    assert event.actor_id == user_ids["applicant"]
    assert event.aggregate_id == user_ids["applicant"]
    assert event.trace_id == "trace-disabled"


def test_audit_write_failure_keeps_original_error_response(
    api_client: TestClient,
    make_token: Callable[..., str],
    failing_audit_sink: Any,
    caplog: Any,
) -> None:
    app.dependency_overrides[get_security_audit_sink] = lambda: failing_audit_sink
    try:
        with caplog.at_level(logging.ERROR, logger="caigou.security"):
            response = api_client.get(
                "/api/v1/iam/users", headers=_headers(make_token("dev-applicant"))
            )
    finally:
        app.dependency_overrides.pop(get_security_audit_sink, None)

    # 审计失败不得改变拒绝结果。
    _assert_problem(response, status_code=403, code="ACCESS_DENIED")

    failed = [
        record
        for record in caplog.records
        if getattr(record, "event", None) == SECURITY_AUDIT_WRITE_FAILED
    ]
    assert failed
    assert failed[0].action == ACTION_ACTION_DENIED


class UnavailableProvider:
    name = "oidc"

    async def verify(self, token: str) -> None:
        raise AuthProviderUnavailableError("JWKS_UNAVAILABLE", provider="oidc")


def test_jwks_unavailable_returns_503_without_audit(
    api_client: TestClient,
    make_token: Callable[..., str],
    audit_sink: Any,
    caplog: Any,
) -> None:
    app.dependency_overrides[get_auth_provider] = lambda: UnavailableProvider()
    try:
        with caplog.at_level(logging.WARNING, logger="caigou.security"):
            response = api_client.get(
                "/api/v1/me", headers=_headers(make_token("dev-admin"))
            )
    finally:
        app.dependency_overrides.pop(get_auth_provider, None)

    _assert_problem(response, status_code=503, code="AUTH_PROVIDER_UNAVAILABLE")
    assert audit_sink.events == []
    assert any(
        getattr(record, "reason", None) == "JWKS_UNAVAILABLE"
        for record in caplog.records
    )


def test_token_rejection_logs_never_contain_secrets(
    api_client: TestClient,
    make_token: Callable[..., str],
    audit_sink: Any,
    caplog: Any,
) -> None:
    # 错误 audience 会在验签后拒绝；附加 password/secret claims 验证不落日志。
    token = make_token(
        "dev-admin",
        audience="another-api",
        extra_claims={"password": "hunter2", "secret": "top-secret-claim"},
    )

    with caplog.at_level(logging.DEBUG, logger="caigou.security"):
        response = api_client.get("/api/v1/me", headers=_headers(token))

    _assert_problem(response, status_code=401, code="TOKEN_INVALID")
    assert audit_sink.events == []

    for record in caplog.records:
        blob = repr(record.__dict__)
        assert token not in blob
        assert "hunter2" not in blob
        assert "top-secret-claim" not in blob
        assert "claims" not in record.__dict__
        assert "Authorization" not in blob
