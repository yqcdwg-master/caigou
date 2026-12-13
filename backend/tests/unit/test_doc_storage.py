"""对象存储测试替身和配置守卫单元测试。"""

from __future__ import annotations

import pytest

from caigou.platform.doc.storage import (
    InMemoryObjectStorage,
    StorageConfigurationError,
    UnavailableObjectStorage,
    create_object_storage,
)
from caigou.platform.doc.values import ObjectNotFoundError, StorageUnavailableError


async def test_in_memory_storage_put_stat_read_delete() -> None:
    storage = InMemoryObjectStorage()
    storage.put_object(
        object_key="org/o/2026/12/a",
        data=b"%PDF-1.7 data",
        content_type="application/pdf",
    )

    stat = await storage.stat(object_key="org/o/2026/12/a")
    assert stat.size_bytes == len(b"%PDF-1.7 data")
    assert stat.content_type == "application/pdf"
    assert await storage.read_bytes(object_key="org/o/2026/12/a") == b"%PDF-1.7 data"

    url = await storage.create_upload_url(
        object_key="org/o/2026/12/a",
        content_type="application/pdf",
        expires_in=900,
    )
    assert url.startswith("https://storage.test/upload/")
    assert "expiresIn=900" in url
    assert storage.object_keys() == ("org/o/2026/12/a",)

    await storage.delete(object_key="org/o/2026/12/a")
    with pytest.raises(ObjectNotFoundError):
        await storage.stat(object_key="org/o/2026/12/a")


async def test_in_memory_storage_missing_object() -> None:
    storage = InMemoryObjectStorage()
    with pytest.raises(ObjectNotFoundError):
        await storage.read_bytes(object_key="missing")


async def test_unavailable_storage_raises() -> None:
    storage = UnavailableObjectStorage()
    with pytest.raises(StorageUnavailableError):
        await storage.stat(object_key="any")


def test_storage_configuration_guard() -> None:
    local = create_object_storage(
        environment="local",
        endpoint_url="http://localhost:9000",
        bucket="bucket",
        region="us-east-1",
        access_key_id="",
        secret_access_key="",
        max_upload_bytes=1024,
    )
    assert isinstance(local, UnavailableObjectStorage)

    with pytest.raises(StorageConfigurationError):
        create_object_storage(
            environment="production",
            endpoint_url="",
            bucket="",
            region="us-east-1",
            access_key_id="",
            secret_access_key="",
            max_upload_bytes=1024,
        )
