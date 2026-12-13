"""审计查询与导出 API 测试。"""

from __future__ import annotations

import csv
import io
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

import httpx
import pytest

from caigou.core.config import get_settings
from caigou.platform.iam.principal import Principal
from caigou.platform.iam.security_audit import AuditEvent


pytestmark = pytest.mark.integration

AUDITOR_ID = UUID("00000000-0000-0000-0000-0000000000a1")
OTHER_ID = UUID("00000000-0000-0000-0000-0000000000a2")
AGG_ID = UUID("00000000-0000-0000-0000-0000000000b1")
OTHER_AGG_ID = UUID("00000000-0000-0000-0000-0000000000b2")

T1 = datetime(2026, 12, 13, 10, 0, tzinfo=UTC)
T2 = datetime(2026, 12, 13, 10, 1, tzinfo=UTC)
T3 = datetime(2026, 12, 13, 10, 1, tzinfo=UTC)
T4 = datetime(2026, 12, 13, 10, 2, tzinfo=UTC)

EVENT_IDS = [
    UUID("00000000-0000-0000-0000-0000000000c1"),
    UUID("00000000-0000-0000-0000-0000000000c2"),
    UUID("00000000-0000-0000-0000-0000000000c3"),
    UUID("00000000-0000-0000-0000-0000000000c4"),
]


def _principal(*permissions: str, user_id: UUID = AUDITOR_ID) -> Principal:
    return Principal(
        user_id=user_id,
        subject="dev-auditor",
        display_name="审计用户",
        email="auditor@example.com",
        status="ACTIVE",
        org_ids=frozenset(),
        dept_ids=frozenset(),
        roles=frozenset({"AUDITOR"}),
        permissions=frozenset(permissions),
        scope_types=frozenset({"ALL_AUDIT"}),
    )


def _rows() -> list[AuditEvent]:
    return [
        AuditEvent(
            id=EVENT_IDS[0],
            trace_id="trace-1",
            actor_id=AUDITOR_ID,
            action="attachment.upload_completed",
            aggregate_type="ATTACHMENT",
            aggregate_id=AGG_ID,
            before_json=None,
            after_json={"uploadStatus": "CLEAN"},
            reason=None,
            ip_address="127.0.0.1",
            occurred_at=T1,
        ),
        AuditEvent(
            id=EVENT_IDS[1],
            trace_id="trace-2",
            actor_id=OTHER_ID,
            action="attachment.linked",
            aggregate_type="ATTACHMENT",
            aggregate_id=AGG_ID,
            before_json=None,
            after_json={"fileRole": "SPECIFICATION"},
            reason=None,
            ip_address="127.0.0.2",
            occurred_at=T2,
        ),
        AuditEvent(
            id=EVENT_IDS[2],
            trace_id="trace-3",
            actor_id=AUDITOR_ID,
            action="attachment.revoked",
            aggregate_type="ATTACHMENT",
            aggregate_id=OTHER_AGG_ID,
            before_json={"uploadStatus": "CLEAN"},
            after_json={"uploadStatus": "REVOKED"},
            reason="误传",
            ip_address="127.0.0.1",
            occurred_at=T3,
        ),
        AuditEvent(
            id=EVENT_IDS[3],
            trace_id="trace-4",
            actor_id=AUDITOR_ID,
            action="audit.exported",
            aggregate_type="AUDIT",
            aggregate_id=OTHER_AGG_ID,
            before_json=None,
            after_json={"rowCount": 3},
            reason=None,
            ip_address="127.0.0.1",
            occurred_at=T4,
        ),
    ]


async def _seed(base_session_factory: Any) -> None:
    async with base_session_factory() as session:
        async with session.begin():
            session.add_all(_rows())


def _assert_problem(response: httpx.Response, *, status: int, code: str) -> Any:
    assert response.status_code == status, response.text
    assert response.headers["content-type"].startswith("application/problem+json")
    body = response.json()
    assert body["code"] == code
    return body


async def test_filter_and_order(
    base_api_client: httpx.AsyncClient,
    base_session_factory: Any,
    as_principal: Callable[[Principal], None],
) -> None:
    await _seed(base_session_factory)
    as_principal(_principal("audit:read", "audit:export"))

    response = await base_api_client.get(
        "/api/v1/audit-events",
        params={"aggregateType": "ATTACHMENT"},
    )
    assert response.status_code == 200
    data = response.json()["data"]
    assert [item["action"] for item in data] == [
        "attachment.revoked",
        "attachment.linked",
        "attachment.upload_completed",
    ]
    assert data[0]["reason"] == "误传"

    by_action = await base_api_client.get(
        "/api/v1/audit-events", params={"action": "attachment.linked"}
    )
    assert [item["traceId"] for item in by_action.json()["data"]] == ["trace-2"]

    by_actor = await base_api_client.get(
        "/api/v1/audit-events", params={"actorId": str(OTHER_ID)}
    )
    assert [item["traceId"] for item in by_actor.json()["data"]] == ["trace-2"]

    by_time = await base_api_client.get(
        "/api/v1/audit-events",
        params={
            "occurredFrom": "2026-12-13T10:01:00Z",
            "occurredTo": "2026-12-13T10:02:00Z",
        },
    )
    assert [item["traceId"] for item in by_time.json()["data"]] == [
        "trace-4",
        "trace-3",
        "trace-2",
    ]


async def test_cursor_pagination_stable(
    base_api_client: httpx.AsyncClient,
    base_session_factory: Any,
    as_principal: Callable[[Principal], None],
) -> None:
    await _seed(base_session_factory)
    as_principal(_principal("audit:read", "audit:export"))

    first = await base_api_client.get(
        "/api/v1/audit-events", params={"limit": 2}
    )
    assert first.status_code == 200
    first_body = first.json()
    assert len(first_body["data"]) == 2
    assert first_body["page"]["nextCursor"]

    second = await base_api_client.get(
        "/api/v1/audit-events",
        params={"limit": 2, "cursor": first_body["page"]["nextCursor"]},
    )
    second_body = second.json()
    assert len(second_body["data"]) == 2
    assert second_body["page"]["nextCursor"] is None

    ids = [item["id"] for item in first_body["data"] + second_body["data"]]
    assert len(ids) == len(set(ids)) == 4
    assert [item["occurredAt"] for item in first_body["data"] + second_body["data"]] == [
        item["occurredAt"]
        for item in sorted(
            first_body["data"] + second_body["data"],
            key=lambda item: item["occurredAt"],
            reverse=True,
        )
    ]


async def test_invalid_cursor(
    base_api_client: httpx.AsyncClient,
    as_principal: Callable[[Principal], None],
) -> None:
    as_principal(_principal("audit:read", "audit:export"))
    response = await base_api_client.get(
        "/api/v1/audit-events", params={"cursor": "not-a-cursor"}
    )
    _assert_problem(response, status=422, code="INVALID_CURSOR")


async def test_permission_denied(
    base_api_client: httpx.AsyncClient,
    as_principal: Callable[[Principal], None],
) -> None:
    as_principal(_principal())
    query = await base_api_client.get("/api/v1/audit-events")
    _assert_problem(query, status=403, code="ACCESS_DENIED")
    export = await base_api_client.get("/api/v1/audit-events/export")
    _assert_problem(export, status=403, code="ACCESS_DENIED")


async def test_export_csv_and_audit_trail(
    base_api_client: httpx.AsyncClient,
    base_session_factory: Any,
    as_principal: Callable[[Principal], None],
    audit_sink: Any,
) -> None:
    await _seed(base_session_factory)
    as_principal(_principal("audit:read", "audit:export"))

    response = await base_api_client.get(
        "/api/v1/audit-events/export",
        params={"aggregateType": "ATTACHMENT"},
    )
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert "attachment" in response.headers["content-disposition"]
    parsed = list(csv.reader(io.StringIO(response.text)))
    assert parsed[0][0] == "occurredAt"
    assert len(parsed) == 4
    assert parsed[1][3] == "attachment.revoked"

    exported = [event for event in audit_sink.events if event.action == "audit.exported"]
    assert len(exported) == 1
    assert exported[0].after_json is not None
    assert exported[0].after_json["rowCount"] == 3
    assert exported[0].after_json["filters"]["aggregateType"] == "ATTACHMENT"


async def test_export_too_large(
    base_api_client: httpx.AsyncClient,
    base_session_factory: Any,
    as_principal: Callable[[Principal], None],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await _seed(base_session_factory)
    as_principal(_principal("audit:read", "audit:export"))
    settings = get_settings()
    monkeypatch.setattr(settings, "audit_export_max_rows", 1)

    response = await base_api_client.get("/api/v1/audit-events/export")
    _assert_problem(response, status=422, code="EXPORT_TOO_LARGE")
