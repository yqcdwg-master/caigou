"""附件绑定、下载授权、撤销与不可变 API 测试。"""

from __future__ import annotations

import hashlib
from collections.abc import Callable, Iterator
from typing import Any
from uuid import UUID

import httpx
import pytest

from caigou.api.attachments import get_object_storage
from caigou.main import app
from caigou.platform.doc.storage import InMemoryObjectStorage
from caigou.platform.doc.subjects import register_subject_authorizer
from caigou.platform.iam.principal import Principal


pytestmark = pytest.mark.integration

CREATOR_ID = UUID("00000000-0000-0000-0000-0000000000e1")
READER_ID = UUID("00000000-0000-0000-0000-0000000000e2")
OTHER_ID = UUID("00000000-0000-0000-0000-0000000000e3")
ADMIN_ID = UUID("00000000-0000-0000-0000-0000000000e4")
SUBJECT_ID = UUID("00000000-0000-0000-0000-0000000000f1")
SUBJECT_TYPE = "TEST_CASE"

PDF_DATA = b"%PDF-1.7\n%\xe2\xe3\xcf\xd3\nlink-payload"

CREATOR_PERMISSIONS = frozenset(
    {"attachment:create", "attachment:read", "attachment:link", "attachment:download"}
)
READER_PERMISSIONS = frozenset({"attachment:read", "attachment:download"})
ADMIN_PERMISSIONS = frozenset({"attachment:revoke"})


class FakeSubjectAuthorizer:
    def __init__(self) -> None:
        self.readers: set[UUID] = set()
        self.writers: set[UUID] = set()
        self.immutable = False

    async def can_read(
        self, principal: Principal, subject_type: str, subject_id: UUID
    ) -> bool:
        return principal.user_id in self.readers

    async def can_write(
        self, principal: Principal, subject_type: str, subject_id: UUID
    ) -> bool:
        return principal.user_id in self.writers

    async def is_immutable(self, subject_type: str, subject_id: UUID) -> bool:
        return self.immutable


AUTHORIZER = FakeSubjectAuthorizer()
register_subject_authorizer(SUBJECT_TYPE, AUTHORIZER)


@pytest.fixture(autouse=True)
def reset_authorizer() -> Iterator[None]:
    AUTHORIZER.readers = {CREATOR_ID, READER_ID}
    AUTHORIZER.writers = {CREATOR_ID}
    AUTHORIZER.immutable = False
    yield


@pytest.fixture
def doc_storage() -> Iterator[InMemoryObjectStorage]:
    storage = InMemoryObjectStorage()
    app.dependency_overrides[get_object_storage] = lambda: storage
    try:
        yield storage
    finally:
        app.dependency_overrides.pop(get_object_storage, None)


def _principal(
    *permissions: str,
    org_ids: frozenset[UUID],
    user_id: UUID,
) -> Principal:
    return Principal(
        user_id=user_id,
        subject="dev-user",
        display_name="用户",
        email="user@example.com",
        status="ACTIVE",
        org_ids=org_ids,
        dept_ids=frozenset(),
        roles=frozenset({"BUYER"}),
        permissions=frozenset(permissions),
        scope_types=frozenset({"ORG"}),
    )


def _assert_problem(response: httpx.Response, *, status: int, code: str) -> Any:
    assert response.status_code == status, response.text
    assert response.headers["content-type"].startswith("application/problem+json")
    body = response.json()
    assert body["code"] == code
    return body


async def _create_clean_attachment(
    client: httpx.AsyncClient,
    storage: InMemoryObjectStorage,
    as_principal: Callable[[Principal], None],
    *,
    org_id: UUID,
    user_id: UUID = CREATOR_ID,
    permissions: frozenset[str] = CREATOR_PERMISSIONS,
    data: bytes = PDF_DATA,
) -> str:
    as_principal(_principal(*permissions, org_ids=frozenset({org_id}), user_id=user_id))
    created = await client.post(
        "/api/v1/attachments/upload-intents",
        json={
            "fileName": "规格书.pdf",
            "contentType": "application/pdf",
            "sizeBytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest(),
            "orgId": str(org_id),
        },
    )
    assert created.status_code == 201, created.text
    attachment_id = created.json()["id"]
    object_key = storage.last_upload_key
    assert object_key is not None
    storage.put_object(object_key=object_key, data=data, content_type="application/pdf")
    completed = await client.post(
        f"/api/v1/attachments/{attachment_id}/complete"
    )
    assert completed.status_code == 200, completed.text
    return attachment_id


async def _bind(
    client: httpx.AsyncClient,
    attachment_id: str,
    *,
    subject_id: UUID = SUBJECT_ID,
    file_role: str = "SPECIFICATION",
) -> httpx.Response:
    return await client.post(
        f"/api/v1/attachments/{attachment_id}/links",
        json={
            "subjectType": SUBJECT_TYPE,
            "subjectId": str(subject_id),
            "fileRole": file_role,
        },
    )


async def test_bind_is_idempotent_and_lists_links(
    base_api_client: httpx.AsyncClient,
    as_principal: Callable[[Principal], None],
    doc_storage: InMemoryObjectStorage,
    audit_sink: Any,
    hq_id: UUID,
) -> None:
    attachment_id = await _create_clean_attachment(
        base_api_client, doc_storage, as_principal, org_id=hq_id
    )
    first = await _bind(base_api_client, attachment_id)
    assert first.status_code == 201
    body = first.json()
    assert body["subjectType"] == SUBJECT_TYPE
    assert body["fileRole"] == "SPECIFICATION"
    assert body["immutable"] is False

    second = await _bind(base_api_client, attachment_id)
    assert second.status_code == 200
    assert second.json()["id"] == body["id"]

    links = await base_api_client.get(
        f"/api/v1/attachments/{attachment_id}/links"
    )
    assert links.status_code == 200
    assert len(links.json()["data"]) == 1
    assert any(event.action == "attachment.linked" for event in audit_sink.events)


async def test_role_conflict_and_not_clean(
    base_api_client: httpx.AsyncClient,
    as_principal: Callable[[Principal], None],
    doc_storage: InMemoryObjectStorage,
    hq_id: UUID,
) -> None:
    first_id = await _create_clean_attachment(
        base_api_client, doc_storage, as_principal, org_id=hq_id
    )
    second_id = await _create_clean_attachment(
        base_api_client, doc_storage, as_principal, org_id=hq_id
    )
    assert (await _bind(base_api_client, first_id)).status_code == 201
    conflict = await _bind(base_api_client, second_id)
    _assert_problem(conflict, status=409, code="ATTACHMENT_ROLE_CONFLICT")

    as_principal(
        _principal(*CREATOR_PERMISSIONS, org_ids=frozenset({hq_id}), user_id=CREATOR_ID)
    )
    pending = await base_api_client.post(
        "/api/v1/attachments/upload-intents",
        json={
            "fileName": "pending.pdf",
            "contentType": "application/pdf",
            "sizeBytes": len(PDF_DATA),
            "sha256": hashlib.sha256(PDF_DATA).hexdigest(),
            "orgId": str(hq_id),
        },
    )
    not_ready = await _bind(base_api_client, pending.json()["id"])
    _assert_problem(not_ready, status=409, code="ATTACHMENT_NOT_READY")


async def test_bind_requires_permission_and_subject_write(
    base_api_client: httpx.AsyncClient,
    as_principal: Callable[[Principal], None],
    doc_storage: InMemoryObjectStorage,
    hq_id: UUID,
) -> None:
    attachment_id = await _create_clean_attachment(
        base_api_client, doc_storage, as_principal, org_id=hq_id
    )
    as_principal(
        _principal("attachment:read", org_ids=frozenset({hq_id}), user_id=OTHER_ID)
    )
    denied = await _bind(base_api_client, attachment_id)
    _assert_problem(denied, status=403, code="ACCESS_DENIED")

    as_principal(
        _principal(*CREATOR_PERMISSIONS, org_ids=frozenset({hq_id}), user_id=OTHER_ID)
    )
    forbidden = await _bind(base_api_client, attachment_id)
    _assert_problem(forbidden, status=403, code="ATTACHMENT_SUBJECT_FORBIDDEN")


async def test_cross_org_bind_is_hidden(
    base_api_client: httpx.AsyncClient,
    as_principal: Callable[[Principal], None],
    doc_storage: InMemoryObjectStorage,
    hq_id: UUID,
    org2_id: UUID,
) -> None:
    attachment_id = await _create_clean_attachment(
        base_api_client,
        doc_storage,
        as_principal,
        org_id=org2_id,
        user_id=OTHER_ID,
    )
    as_principal(
        _principal(*CREATOR_PERMISSIONS, org_ids=frozenset({hq_id}), user_id=CREATOR_ID)
    )
    response = await _bind(base_api_client, attachment_id)
    _assert_problem(response, status=404, code="ATTACHMENT_NOT_FOUND")


async def test_download_creator_and_subject_reader(
    base_api_client: httpx.AsyncClient,
    as_principal: Callable[[Principal], None],
    doc_storage: InMemoryObjectStorage,
    hq_id: UUID,
) -> None:
    attachment_id = await _create_clean_attachment(
        base_api_client, doc_storage, as_principal, org_id=hq_id
    )
    assert (await _bind(base_api_client, attachment_id)).status_code == 201

    as_principal(
        _principal(*CREATOR_PERMISSIONS, org_ids=frozenset({hq_id}), user_id=CREATOR_ID)
    )
    own = await base_api_client.post(
        f"/api/v1/attachments/{attachment_id}/download-url", json={}
    )
    assert own.status_code == 200
    assert own.json()["downloadUrl"].startswith("https://storage.test/download/")

    as_principal(
        _principal(*READER_PERMISSIONS, org_ids=frozenset({hq_id}), user_id=READER_ID)
    )
    shared = await base_api_client.post(
        f"/api/v1/attachments/{attachment_id}/download-url",
        json={"subjectType": SUBJECT_TYPE, "subjectId": str(SUBJECT_ID)},
    )
    assert shared.status_code == 200
    assert shared.json()["fileName"] == "规格书.pdf"


async def test_download_denied_without_subject_access(
    base_api_client: httpx.AsyncClient,
    as_principal: Callable[[Principal], None],
    doc_storage: InMemoryObjectStorage,
    audit_sink: Any,
    hq_id: UUID,
) -> None:
    attachment_id = await _create_clean_attachment(
        base_api_client, doc_storage, as_principal, org_id=hq_id
    )
    assert (await _bind(base_api_client, attachment_id)).status_code == 201

    as_principal(
        _principal(*READER_PERMISSIONS, org_ids=frozenset({hq_id}), user_id=OTHER_ID)
    )
    no_context = await base_api_client.post(
        f"/api/v1/attachments/{attachment_id}/download-url", json={}
    )
    _assert_problem(no_context, status=404, code="ATTACHMENT_NOT_FOUND")

    with_context = await base_api_client.post(
        f"/api/v1/attachments/{attachment_id}/download-url",
        json={"subjectType": SUBJECT_TYPE, "subjectId": str(SUBJECT_ID)},
    )
    _assert_problem(with_context, status=404, code="ATTACHMENT_LINK_NOT_FOUND")
    assert any(
        event.action == "attachment.download_denied" for event in audit_sink.events
    )


async def test_revoke_blocks_download_and_bind(
    base_api_client: httpx.AsyncClient,
    as_principal: Callable[[Principal], None],
    doc_storage: InMemoryObjectStorage,
    audit_sink: Any,
    hq_id: UUID,
) -> None:
    attachment_id = await _create_clean_attachment(
        base_api_client, doc_storage, as_principal, org_id=hq_id
    )
    assert (await _bind(base_api_client, attachment_id)).status_code == 201

    as_principal(
        _principal(*ADMIN_PERMISSIONS, org_ids=frozenset({hq_id}), user_id=ADMIN_ID)
    )
    revoked = await base_api_client.post(
        f"/api/v1/attachments/{attachment_id}/revoke",
        json={"reason": "误传，需要重新提交"},
    )
    assert revoked.status_code == 200
    assert revoked.json()["uploadStatus"] == "REVOKED"

    again = await base_api_client.post(
        f"/api/v1/attachments/{attachment_id}/revoke",
        json={"reason": "重复撤销"},
    )
    assert again.status_code == 200

    as_principal(
        _principal(*CREATOR_PERMISSIONS, org_ids=frozenset({hq_id}), user_id=CREATOR_ID)
    )
    download = await base_api_client.post(
        f"/api/v1/attachments/{attachment_id}/download-url", json={}
    )
    _assert_problem(download, status=409, code="ATTACHMENT_REVOKED")
    bind = await _bind(base_api_client, attachment_id)
    _assert_problem(bind, status=409, code="ATTACHMENT_REVOKED")
    assert any(event.action == "attachment.revoked" for event in audit_sink.events)


async def test_revoke_immutable_link_is_rejected(
    base_api_client: httpx.AsyncClient,
    as_principal: Callable[[Principal], None],
    doc_storage: InMemoryObjectStorage,
    hq_id: UUID,
) -> None:
    attachment_id = await _create_clean_attachment(
        base_api_client, doc_storage, as_principal, org_id=hq_id
    )
    assert (await _bind(base_api_client, attachment_id)).status_code == 201
    AUTHORIZER.immutable = True

    as_principal(
        _principal(*ADMIN_PERMISSIONS, org_ids=frozenset({hq_id}), user_id=ADMIN_ID)
    )
    response = await base_api_client.post(
        f"/api/v1/attachments/{attachment_id}/revoke",
        json={"reason": "试图撤销"},
    )
    _assert_problem(response, status=409, code="ATTACHMENT_LINK_IMMUTABLE")
