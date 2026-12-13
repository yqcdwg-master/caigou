"""附件上传核心 API：上传意图、完成确认、元数据与权限负例。"""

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
from caigou.platform.iam.principal import Principal


pytestmark = pytest.mark.integration

CREATOR_ID = UUID("00000000-0000-0000-0000-0000000000d1")
OTHER_ID = UUID("00000000-0000-0000-0000-0000000000d2")

PDF_DATA = b"%PDF-1.7\n%\xe2\xe3\xcf\xd3\npayload"
PNG_DATA = b"\x89PNG\r\n\x1a\n" + b"\x00" * 24


def _principal(
    *permissions: str,
    org_ids: frozenset[UUID],
    user_id: UUID = CREATOR_ID,
) -> Principal:
    return Principal(
        user_id=user_id,
        subject="dev-buyer",
        display_name="采购员",
        email="buyer@example.com",
        status="ACTIVE",
        org_ids=org_ids,
        dept_ids=frozenset(),
        roles=frozenset({"BUYER"}),
        permissions=frozenset(permissions),
        scope_types=frozenset({"ORG"}),
    )


@pytest.fixture
def doc_storage() -> Iterator[InMemoryObjectStorage]:
    storage = InMemoryObjectStorage()
    app.dependency_overrides[get_object_storage] = lambda: storage
    try:
        yield storage
    finally:
        app.dependency_overrides.pop(get_object_storage, None)


def _body(
    *,
    data: bytes = PDF_DATA,
    content_type: str = "application/pdf",
    size: int | None = None,
    org_id: UUID | None = None,
    sha: str | None = None,
) -> dict[str, Any]:
    return {
        "fileName": "规格书.pdf",
        "contentType": content_type,
        "sizeBytes": len(data) if size is None else size,
        "sha256": hashlib.sha256(data).hexdigest() if sha is None else sha,
        "orgId": str(org_id) if org_id is not None else None,
    }


def _assert_problem(response: httpx.Response, *, status: int, code: str) -> Any:
    assert response.status_code == status
    assert response.headers["content-type"].startswith("application/problem+json")
    body = response.json()
    assert body["code"] == code
    return body


async def _create_and_upload(
    client: httpx.AsyncClient,
    storage: InMemoryObjectStorage,
    *,
    data: bytes = PDF_DATA,
    content_type: str = "application/pdf",
    org_id: UUID,
    declared_size: int | None = None,
    declared_sha: str | None = None,
) -> str:
    created = await client.post(
        "/api/v1/attachments/upload-intents",
        json=_body(
            data=data,
            content_type=content_type,
            size=declared_size,
            org_id=org_id,
            sha=declared_sha,
        ),
    )
    assert created.status_code == 201, created.text
    attachment_id = created.json()["id"]
    object_key = storage.last_upload_key
    assert object_key is not None
    storage.put_object(object_key=object_key, data=data, content_type=content_type)
    return attachment_id


async def test_upload_intent_complete_and_metadata(
    base_api_client: httpx.AsyncClient,
    as_principal: Callable[[Principal], None],
    doc_storage: InMemoryObjectStorage,
    audit_sink: Any,
    hq_id: UUID,
) -> None:
    as_principal(
        _principal(
            "attachment:create", "attachment:read", org_ids=frozenset({hq_id})
        )
    )
    created = await base_api_client.post(
        "/api/v1/attachments/upload-intents", json=_body(org_id=hq_id)
    )
    assert created.status_code == 201
    body = created.json()
    assert body["uploadStatus"] == "PENDING"
    assert body["uploadUrl"].startswith("https://storage.test/upload/")
    assert "objectKey" not in body
    assert created.headers["Location"].endswith(body["id"])

    object_key = doc_storage.last_upload_key
    assert object_key is not None
    assert object_key.startswith(f"org/{hq_id}/")
    doc_storage.put_object(
        object_key=object_key, data=PDF_DATA, content_type="application/pdf"
    )

    completed = await base_api_client.post(
        f"/api/v1/attachments/{body['id']}/complete"
    )
    assert completed.status_code == 200
    completed_body = completed.json()
    assert completed_body["uploadStatus"] == "CLEAN"
    assert completed_body["scanStatus"] == "CLEAN"
    assert completed_body["sha256"] == hashlib.sha256(PDF_DATA).hexdigest()
    assert completed_body["sizeBytes"] == len(PDF_DATA)

    detail = await base_api_client.get(f"/api/v1/attachments/{body['id']}")
    assert detail.status_code == 200
    assert detail.json()["fileName"] == "规格书.pdf"

    actions = [event.action for event in audit_sink.events]
    assert "attachment.upload_intent_created" in actions
    assert "attachment.upload_completed" in actions


async def test_complete_is_idempotent(
    base_api_client: httpx.AsyncClient,
    as_principal: Callable[[Principal], None],
    doc_storage: InMemoryObjectStorage,
    hq_id: UUID,
) -> None:
    as_principal(
        _principal(
            "attachment:create", "attachment:read", org_ids=frozenset({hq_id})
        )
    )
    attachment_id = await _create_and_upload(
        base_api_client, doc_storage, org_id=hq_id
    )
    first = await base_api_client.post(
        f"/api/v1/attachments/{attachment_id}/complete"
    )
    second = await base_api_client.post(
        f"/api/v1/attachments/{attachment_id}/complete"
    )
    assert first.status_code == 200
    assert second.status_code == 200
    assert second.json()["uploadStatus"] == "CLEAN"


async def test_hash_mismatch_is_rejected(
    base_api_client: httpx.AsyncClient,
    as_principal: Callable[[Principal], None],
    doc_storage: InMemoryObjectStorage,
    hq_id: UUID,
) -> None:
    as_principal(
        _principal(
            "attachment:create", "attachment:read", org_ids=frozenset({hq_id})
        )
    )
    tampered = PDF_DATA[:-1] + b"X"
    attachment_id = await _create_and_upload(
        base_api_client,
        doc_storage,
        data=tampered,
        org_id=hq_id,
        declared_sha=hashlib.sha256(PDF_DATA).hexdigest(),
    )
    response = await base_api_client.post(
        f"/api/v1/attachments/{attachment_id}/complete"
    )
    _assert_problem(response, status=409, code="ATTACHMENT_HASH_MISMATCH")

    detail = await base_api_client.get(f"/api/v1/attachments/{attachment_id}")
    assert detail.json()["uploadStatus"] == "REJECTED"


async def test_type_mismatch_is_rejected(
    base_api_client: httpx.AsyncClient,
    as_principal: Callable[[Principal], None],
    doc_storage: InMemoryObjectStorage,
    hq_id: UUID,
) -> None:
    as_principal(
        _principal(
            "attachment:create", "attachment:read", org_ids=frozenset({hq_id})
        )
    )
    attachment_id = await _create_and_upload(
        base_api_client,
        doc_storage,
        data=PNG_DATA,
        content_type="application/pdf",
        org_id=hq_id,
    )
    response = await base_api_client.post(
        f"/api/v1/attachments/{attachment_id}/complete"
    )
    _assert_problem(response, status=422, code="ATTACHMENT_TYPE_NOT_ALLOWED")


async def test_size_mismatch_is_rejected(
    base_api_client: httpx.AsyncClient,
    as_principal: Callable[[Principal], None],
    doc_storage: InMemoryObjectStorage,
    hq_id: UUID,
) -> None:
    as_principal(
        _principal(
            "attachment:create", "attachment:read", org_ids=frozenset({hq_id})
        )
    )
    attachment_id = await _create_and_upload(
        base_api_client,
        doc_storage,
        data=PDF_DATA,
        org_id=hq_id,
        declared_size=len(PDF_DATA) + 10,
    )
    response = await base_api_client.post(
        f"/api/v1/attachments/{attachment_id}/complete"
    )
    _assert_problem(response, status=409, code="ATTACHMENT_SIZE_MISMATCH")


async def test_missing_object_is_not_ready(
    base_api_client: httpx.AsyncClient,
    as_principal: Callable[[Principal], None],
    doc_storage: InMemoryObjectStorage,
    hq_id: UUID,
) -> None:
    as_principal(
        _principal(
            "attachment:create", "attachment:read", org_ids=frozenset({hq_id})
        )
    )
    created = await base_api_client.post(
        "/api/v1/attachments/upload-intents", json=_body(org_id=hq_id)
    )
    response = await base_api_client.post(
        f"/api/v1/attachments/{created.json()['id']}/complete"
    )
    _assert_problem(response, status=409, code="ATTACHMENT_NOT_READY")


async def test_metadata_hidden_from_other_user(
    base_api_client: httpx.AsyncClient,
    as_principal: Callable[[Principal], None],
    doc_storage: InMemoryObjectStorage,
    audit_sink: Any,
    hq_id: UUID,
) -> None:
    as_principal(
        _principal(
            "attachment:create", "attachment:read", org_ids=frozenset({hq_id})
        )
    )
    created = await base_api_client.post(
        "/api/v1/attachments/upload-intents", json=_body(org_id=hq_id)
    )
    attachment_id = created.json()["id"]

    as_principal(
        _principal(
            "attachment:read",
            org_ids=frozenset({hq_id}),
            user_id=OTHER_ID,
        )
    )
    response = await base_api_client.get(f"/api/v1/attachments/{attachment_id}")
    _assert_problem(response, status=404, code="ATTACHMENT_NOT_FOUND")
    assert any(
        event.action == "attachment.metadata_denied" for event in audit_sink.events
    )


async def test_missing_permission_and_cross_org(
    base_api_client: httpx.AsyncClient,
    as_principal: Callable[[Principal], None],
    doc_storage: InMemoryObjectStorage,
    audit_sink: Any,
    hq_id: UUID,
    org2_id: UUID,
) -> None:
    as_principal(_principal(org_ids=frozenset({hq_id})))
    denied = await base_api_client.post(
        "/api/v1/attachments/upload-intents", json=_body(org_id=hq_id)
    )
    _assert_problem(denied, status=403, code="ACCESS_DENIED")

    as_principal(
        _principal(
            "attachment:create", "attachment:read", org_ids=frozenset({hq_id})
        )
    )
    cross_org = await base_api_client.post(
        "/api/v1/attachments/upload-intents", json=_body(org_id=org2_id)
    )
    _assert_problem(cross_org, status=403, code="DATA_SCOPE_DENIED")
    assert any(
        event.action == "attachment.upload_denied" for event in audit_sink.events
    )
