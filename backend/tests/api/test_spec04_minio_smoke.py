"""可选的真实本地 MinIO 网络冒烟；仅在显式启用时执行。"""

from __future__ import annotations

import hashlib
import os
from collections.abc import Callable, Iterator
from datetime import UTC, datetime
from uuid import UUID

import httpx
import pytest

from caigou.api.attachments import get_object_storage
from caigou.main import app
from caigou.platform.doc.storage import S3ObjectStorage
from caigou.platform.doc.subjects import register_subject_authorizer
from caigou.platform.iam.principal import Principal


pytestmark = pytest.mark.integration

CREATOR_ID = UUID("00000000-0000-0000-0000-0000000000f1")
SUBJECT_ID = UUID("00000000-0000-0000-0000-0000000000f2")
SUBJECT_TYPE = "SPEC04_MINIO"
PDF_DATA = b"%PDF-1.7\n%\xe2\xe3\xcf\xd3\nminio-network-smoke"
REQUIRED_SMOKE_ENV = (
    "CAIGOU_S3_ENDPOINT_URL",
    "CAIGOU_S3_BUCKET",
    "CAIGOU_S3_ACCESS_KEY_ID",
    "CAIGOU_S3_SECRET_ACCESS_KEY",
)


class MinioAuthorizer:
    async def can_read(
        self, principal: Principal, subject_type: str, subject_id: UUID
    ) -> bool:
        return principal.user_id == CREATOR_ID

    async def can_write(
        self, principal: Principal, subject_type: str, subject_id: UUID
    ) -> bool:
        return principal.user_id == CREATOR_ID

    async def is_immutable(self, subject_type: str, subject_id: UUID) -> bool:
        return False


register_subject_authorizer(SUBJECT_TYPE, MinioAuthorizer())


def _missing_smoke_env() -> tuple[str, ...]:
    return tuple(
        name for name in REQUIRED_SMOKE_ENV if not os.environ.get(name, "").strip()
    )


def _enabled() -> bool:
    return os.environ.get("CAIGOU_S3_SMOKE") == "1" and not _missing_smoke_env()


@pytest.fixture
def minio_storage() -> Iterator[S3ObjectStorage]:
    if not _enabled():
        missing = _missing_smoke_env()
        pytest.skip(
            "设置 CAIGOU_S3_SMOKE=1 及 "
            f"{', '.join(missing) or '全部 MinIO 环境变量'} 后执行真实 MinIO 冒烟。"
        )
    storage = S3ObjectStorage(
        endpoint_url=os.environ.get("CAIGOU_S3_ENDPOINT_URL", "http://localhost:9000"),
        bucket=os.environ.get("CAIGOU_S3_BUCKET", "caigou-attachments"),
        region=os.environ.get("CAIGOU_S3_REGION", "us-east-1"),
        access_key_id=os.environ.get("CAIGOU_S3_ACCESS_KEY_ID", "caigou"),
        secret_access_key=os.environ.get(
            "CAIGOU_S3_SECRET_ACCESS_KEY",
            "caigou-dev-secret",
        ),
        read_limit_bytes=10 * 1024 * 1024,
    )
    app.dependency_overrides[get_object_storage] = lambda: storage
    try:
        yield storage
    finally:
        app.dependency_overrides.pop(get_object_storage, None)


def _principal(*permissions: str, org_id: UUID) -> Principal:
    return Principal(
        user_id=CREATOR_ID,
        subject="spec04-minio-smoke",
        display_name="MinIO 冒烟用户",
        email="minio-smoke@example.com",
        status="ACTIVE",
        org_ids=frozenset({org_id}),
        dept_ids=frozenset(),
        roles=frozenset({"BUYER"}),
        permissions=frozenset(permissions),
        scope_types=frozenset({"ORG"}),
    )


async def test_real_minio_upload_read_download_and_revoke(
    base_api_client: httpx.AsyncClient,
    as_principal: Callable[[Principal], None],
    minio_storage: S3ObjectStorage,
    hq_id: UUID,
) -> None:
    as_principal(
        _principal(
            "attachment:create",
            "attachment:read",
            "attachment:link",
            "attachment:download",
            "attachment:revoke",
            org_id=hq_id,
        )
    )
    created = await base_api_client.post(
        "/api/v1/attachments/upload-intents",
        json={
            "fileName": "minio-smoke.pdf",
            "contentType": "application/pdf",
            "sizeBytes": len(PDF_DATA),
            "sha256": hashlib.sha256(PDF_DATA).hexdigest(),
            "orgId": str(hq_id),
        },
    )
    assert created.status_code == 201, created.text
    created_body = created.json()
    attachment_id = created_body["id"]

    try:
        async with httpx.AsyncClient(timeout=20) as network:
            uploaded = await network.put(
                created_body["uploadUrl"],
                content=PDF_DATA,
                headers={"Content-Type": "application/pdf"},
            )
            assert uploaded.status_code == 200, uploaded.text

        completed = await base_api_client.post(
            f"/api/v1/attachments/{attachment_id}/complete"
        )
        assert completed.status_code == 200, completed.text
        assert completed.json()["uploadStatus"] == "CLEAN"

        metadata = await base_api_client.get(
            f"/api/v1/attachments/{attachment_id}"
        )
        assert metadata.status_code == 200, metadata.text
        assert metadata.json()["sizeBytes"] == len(PDF_DATA)

        linked = await base_api_client.post(
            f"/api/v1/attachments/{attachment_id}/links",
            json={
                "subjectType": SUBJECT_TYPE,
                "subjectId": str(SUBJECT_ID),
                "fileRole": "SPECIFICATION",
            },
        )
        assert linked.status_code == 201, linked.text

        authorized = await base_api_client.post(
            f"/api/v1/attachments/{attachment_id}/download-url",
            json={"subjectType": SUBJECT_TYPE, "subjectId": str(SUBJECT_ID)},
        )
        assert authorized.status_code == 200, authorized.text
        async with httpx.AsyncClient(timeout=20) as network:
            downloaded = await network.get(authorized.json()["downloadUrl"])
            assert downloaded.status_code == 200
            assert downloaded.content == PDF_DATA

        revoked = await base_api_client.post(
            f"/api/v1/attachments/{attachment_id}/revoke",
            json={"reason": "MinIO 冒烟完成"},
        )
        assert revoked.status_code == 200, revoked.text
        denied = await base_api_client.post(
            f"/api/v1/attachments/{attachment_id}/download-url",
            json={"subjectType": SUBJECT_TYPE, "subjectId": str(SUBJECT_ID)},
        )
        assert denied.status_code == 409
        assert denied.json()["code"] == "ATTACHMENT_REVOKED"
    finally:
        prefix = f"org/{hq_id}/{datetime.now(UTC):%Y/%m}/"
        response = minio_storage._client.list_objects_v2(
            Bucket=minio_storage._bucket,
            Prefix=prefix,
        )
        for item in response.get("Contents", []):
            key = str(item.get("Key") or "")
            if attachment_id in key:
                minio_storage._client.delete_object(
                    Bucket=minio_storage._bucket,
                    Key=key,
                )
        remaining = minio_storage._client.list_objects_v2(
            Bucket=minio_storage._bucket,
            Prefix=prefix,
        )
        assert not [
            item
            for item in remaining.get("Contents", [])
            if attachment_id in str(item.get("Key") or "")
        ]
        minio_storage._client.close()
