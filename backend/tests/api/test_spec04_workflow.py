"""SPEC-04 附件到审计的完整 API 工作流与权限回归。"""

from __future__ import annotations

import csv
import hashlib
import io
from collections.abc import Callable, Iterator
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import httpx
import pytest

from caigou.api.attachments import get_object_storage
from caigou.main import app
from caigou.platform.doc.storage import InMemoryObjectStorage
from caigou.platform.doc.subjects import register_subject_authorizer
from caigou.platform.iam.principal import Principal
from caigou.platform.iam.security_audit import AuditEvent


pytestmark = pytest.mark.integration

CREATOR_ID = UUID("00000000-0000-0000-0000-0000000000e1")
READER_ID = UUID("00000000-0000-0000-0000-0000000000e2")
OTHER_ID = UUID("00000000-0000-0000-0000-0000000000e3")
AUDITOR_ID = UUID("00000000-0000-0000-0000-0000000000a1")
SUBJECT_ID = UUID("00000000-0000-0000-0000-0000000000f1")
SUBJECT_TYPE = "SPEC04_WORKFLOW"
PDF_DATA = b"%PDF-1.7\n%\xe2\xe3\xcf\xd3\nspec04-workflow-body-marker"

CREATOR_PERMISSIONS = {
    "attachment:create",
    "attachment:read",
    "attachment:link",
    "attachment:download",
}
READER_PERMISSIONS = {"attachment:read", "attachment:download"}


class WorkflowAuthorizer:
    async def can_read(
        self, principal: Principal, subject_type: str, subject_id: UUID
    ) -> bool:
        return principal.user_id in {CREATOR_ID, READER_ID}

    async def can_write(
        self, principal: Principal, subject_type: str, subject_id: UUID
    ) -> bool:
        return principal.user_id == CREATOR_ID

    async def is_immutable(self, subject_type: str, subject_id: UUID) -> bool:
        return False


register_subject_authorizer(SUBJECT_TYPE, WorkflowAuthorizer())


@pytest.fixture
def workflow_storage() -> Iterator[InMemoryObjectStorage]:
    storage = InMemoryObjectStorage()
    app.dependency_overrides[get_object_storage] = lambda: storage
    try:
        yield storage
    finally:
        app.dependency_overrides.pop(get_object_storage, None)


def _principal(
    permissions: set[str] | frozenset[str],
    *,
    user_id: UUID,
    org_ids: frozenset[UUID],
    scopes: frozenset[str] = frozenset({"ORG"}),
) -> Principal:
    return Principal(
        user_id=user_id,
        subject=user_id.hex,
        display_name="SPEC-04 测试用户",
        email=f"{user_id.hex}@example.com",
        status="ACTIVE",
        org_ids=org_ids,
        dept_ids=frozenset(),
        roles=frozenset({"BUYER"}),
        permissions=frozenset(permissions),
        scope_types=scopes,
    )


def _assert_problem(response: httpx.Response, *, status: int, code: str) -> None:
    assert response.status_code == status, response.text
    assert response.headers["content-type"].startswith("application/problem+json")
    assert response.json()["code"] == code


async def _seed_audit_rows(
    base_session_factory: Any,
    events: list[Any],
) -> list[str]:
    actions: list[str] = []
    start = datetime.now(UTC) - timedelta(minutes=len(events) + 1)
    rows: list[AuditEvent] = []
    for index, event in enumerate(events):
        actions.append(str(event.action))
        rows.append(
            AuditEvent(
                id=uuid4(),
                trace_id=str(event.trace_id),
                actor_id=event.actor_id,
                action=str(event.action),
                aggregate_type=str(event.aggregate_type),
                aggregate_id=event.aggregate_id,
                before_json=(
                    dict(event.before_json) if event.before_json is not None else None
                ),
                after_json=(
                    dict(event.after_json) if event.after_json is not None else None
                ),
                reason=event.reason,
                ip_address=event.ip_address,
                occurred_at=start + timedelta(seconds=index),
            )
        )
    async with base_session_factory() as session:
        async with session.begin():
            session.add_all(rows)
    return actions


async def test_full_attachment_lifecycle_permissions_and_audit_export(
    base_api_client: httpx.AsyncClient,
    base_session_factory: Any,
    as_principal: Callable[[Principal], None],
    workflow_storage: InMemoryObjectStorage,
    audit_sink: Any,
    hq_id: UUID,
    org2_id: UUID,
) -> None:
    creator = _principal(
        CREATOR_PERMISSIONS,
        user_id=CREATOR_ID,
        org_ids=frozenset({hq_id}),
    )
    as_principal(creator)
    created = await base_api_client.post(
        "/api/v1/attachments/upload-intents",
        json={
            "fileName": "集成验收.pdf",
            "contentType": "application/pdf",
            "sizeBytes": len(PDF_DATA),
            "sha256": hashlib.sha256(PDF_DATA).hexdigest(),
            "orgId": str(hq_id),
        },
    )
    assert created.status_code == 201, created.text
    created_body = created.json()
    attachment_id = created_body["id"]
    assert created_body["uploadStatus"] == "PENDING"
    assert "objectKey" not in created_body

    object_key = workflow_storage.last_upload_key
    assert object_key is not None
    workflow_storage.put_object(
        object_key=object_key,
        data=PDF_DATA,
        content_type="application/pdf",
    )
    completed = await base_api_client.post(
        f"/api/v1/attachments/{attachment_id}/complete"
    )
    assert completed.status_code == 200, completed.text
    assert completed.json()["uploadStatus"] == "CLEAN"
    assert completed.json()["scanStatus"] == "CLEAN"

    linked = await base_api_client.post(
        f"/api/v1/attachments/{attachment_id}/links",
        json={
            "subjectType": SUBJECT_TYPE,
            "subjectId": str(SUBJECT_ID),
            "fileRole": "SPECIFICATION",
        },
    )
    assert linked.status_code == 201, linked.text

    as_principal(
        _principal(
            READER_PERMISSIONS,
            user_id=READER_ID,
            org_ids=frozenset({hq_id}),
        )
    )
    authorized = await base_api_client.post(
        f"/api/v1/attachments/{attachment_id}/download-url",
        json={"subjectType": SUBJECT_TYPE, "subjectId": str(SUBJECT_ID)},
    )
    assert authorized.status_code == 200, authorized.text
    assert authorized.json()["downloadUrl"].startswith("https://storage.test/download/")
    assert "objectKey" not in authorized.json()

    as_principal(
        _principal(
            {"attachment:revoke"},
            user_id=OTHER_ID,
            org_ids=frozenset({hq_id}),
        )
    )
    revoked = await base_api_client.post(
        f"/api/v1/attachments/{attachment_id}/revoke",
        json={"reason": "集成验收回滚"},
    )
    assert revoked.status_code == 200, revoked.text
    assert revoked.json()["uploadStatus"] == "REVOKED"

    as_principal(creator)
    denied_download = await base_api_client.post(
        f"/api/v1/attachments/{attachment_id}/download-url",
        json={"subjectType": SUBJECT_TYPE, "subjectId": str(SUBJECT_ID)},
    )
    _assert_problem(denied_download, status=409, code="ATTACHMENT_REVOKED")
    denied_bind = await base_api_client.post(
        f"/api/v1/attachments/{attachment_id}/links",
        json={
            "subjectType": SUBJECT_TYPE,
            "subjectId": str(SUBJECT_ID),
            "fileRole": "SECOND_SPECIFICATION",
        },
    )
    _assert_problem(denied_bind, status=409, code="ATTACHMENT_REVOKED")

    as_principal(
        _principal(
            set(),
            user_id=OTHER_ID,
            org_ids=frozenset({hq_id}),
        )
    )
    missing_action = await base_api_client.get(
        f"/api/v1/attachments/{attachment_id}"
    )
    _assert_problem(missing_action, status=403, code="ACCESS_DENIED")

    as_principal(
        _principal(
            {"attachment:read"},
            user_id=OTHER_ID,
            org_ids=frozenset({org2_id}),
        )
    )
    cross_org = await base_api_client.get(
        f"/api/v1/attachments/{attachment_id}"
    )
    _assert_problem(cross_org, status=404, code="ATTACHMENT_NOT_FOUND")

    recorded_actions = await _seed_audit_rows(base_session_factory, audit_sink.events)
    assert {
        "attachment.upload_intent_created",
        "attachment.upload_completed",
        "attachment.linked",
        "attachment.download_authorized",
        "attachment.revoked",
        "attachment.download_denied",
    }.issubset(set(recorded_actions))

    auditor = _principal(
        {"audit:read", "audit:export"},
        user_id=AUDITOR_ID,
        org_ids=frozenset({hq_id}),
        scopes=frozenset({"ALL_AUDIT"}),
    )
    as_principal(auditor)
    all_queried = await base_api_client.get(
        "/api/v1/audit-events",
        params={"aggregateType": "ATTACHMENT"},
    )
    assert all_queried.status_code == 200, all_queried.text
    assert {
        "attachment.upload_intent_created",
        "attachment.upload_completed",
        "attachment.linked",
        "attachment.download_authorized",
        "attachment.revoked",
        "attachment.download_denied",
    }.issubset({event["action"] for event in all_queried.json()["data"]})

    queried = await base_api_client.get(
        "/api/v1/audit-events",
        params={"aggregateType": "ATTACHMENT", "action": "attachment.revoked"},
    )
    assert queried.status_code == 200, queried.text
    assert len(queried.json()["data"]) == 1
    assert queried.json()["data"][0]["reason"] == "集成验收回滚"
    assert queried.json()["data"][0]["afterJson"]["reason"] == "集成验收回滚"

    exported = await base_api_client.get(
        "/api/v1/audit-events/export",
        params={"aggregateType": "ATTACHMENT"},
    )
    assert exported.status_code == 200, exported.text
    assert exported.headers["content-type"].startswith("text/csv")
    rows = list(csv.reader(io.StringIO(exported.text)))
    assert rows[0][0] == "occurredAt"
    assert "attachment.revoked" in exported.text
    assert "spec04-workflow-body-marker" not in exported.text
    assert "storage.test/download" not in exported.text
    assert any(event.action == "audit.exported" for event in audit_sink.events)

    as_principal(
        _principal(
            set(),
            user_id=OTHER_ID,
            org_ids=frozenset({hq_id}),
            scopes=frozenset({"ALL_AUDIT"}),
        )
    )
    _assert_problem(
        await base_api_client.get("/api/v1/audit-events"),
        status=403,
        code="ACCESS_DENIED",
    )
    _assert_problem(
        await base_api_client.get("/api/v1/audit-events/export"),
        status=403,
        code="ACCESS_DENIED",
    )
