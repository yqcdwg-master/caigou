"""对象存储适配：S3 兼容实现、测试内存实现和未配置占位实现。"""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
from typing import Protocol, cast
from urllib.parse import quote

import boto3
from botocore.config import Config as BotoConfig
from botocore.exceptions import BotoCoreError, ClientError

from caigou.platform.doc.values import (
    ObjectNotFoundError,
    StorageUnavailableError,
    StoredObject,
)


class ObjectStorage(Protocol):
    async def create_upload_url(
        self, *, object_key: str, content_type: str, expires_in: int
    ) -> str: ...

    async def create_download_url(
        self, *, object_key: str, file_name: str, expires_in: int
    ) -> str: ...

    async def stat(self, *, object_key: str) -> StoredObject: ...

    async def read_bytes(self, *, object_key: str) -> bytes: ...

    async def delete(self, *, object_key: str) -> None: ...


class StorageConfigurationError(ValueError):
    """生产环境对象存储配置缺失。"""


class S3ObjectStorage:
    def __init__(
        self,
        *,
        endpoint_url: str,
        bucket: str,
        region: str,
        access_key_id: str,
        secret_access_key: str,
        read_limit_bytes: int,
    ) -> None:
        self._bucket = bucket
        self._read_limit_bytes = read_limit_bytes
        self._client = boto3.client(
            "s3",
            endpoint_url=endpoint_url,
            region_name=region,
            aws_access_key_id=access_key_id,
            aws_secret_access_key=secret_access_key,
            config=BotoConfig(s3={"addressing_style": "path"}),
        )

    async def create_upload_url(
        self, *, object_key: str, content_type: str, expires_in: int
    ) -> str:
        def _presign() -> str:
            return cast(str, self._client.generate_presigned_url(
                "put_object",
                Params={
                    "Bucket": self._bucket,
                    "Key": object_key,
                    "ContentType": content_type,
                },
                ExpiresIn=expires_in,
            ))

        return cast(str, await asyncio.to_thread(_presign))

    async def create_download_url(
        self, *, object_key: str, file_name: str, expires_in: int
    ) -> str:
        disposition = _attachment_disposition(file_name)

        def _presign() -> str:
            return cast(
                str,
                self._client.generate_presigned_url(
                    "get_object",
                    Params={
                        "Bucket": self._bucket,
                        "Key": object_key,
                        "ResponseContentDisposition": disposition,
                    },
                    ExpiresIn=expires_in,
                ),
            )

        return await asyncio.to_thread(_presign)

    async def stat(self, *, object_key: str) -> StoredObject:
        def _head() -> Mapping[str, object]:
            response = self._client.head_object(Bucket=self._bucket, Key=object_key)
            return cast(Mapping[str, object], response)

        try:
            response = cast(Mapping[str, object], await asyncio.to_thread(_head))
        except ClientError as exc:
            if _is_not_found(exc):
                raise ObjectNotFoundError(object_key) from exc
            raise StorageUnavailableError(str(exc)) from exc
        except BotoCoreError as exc:
            raise StorageUnavailableError(str(exc)) from exc
        size = response.get("ContentLength")
        content_type = response.get("ContentType")
        return StoredObject(
            size_bytes=int(size) if isinstance(size, int) else 0,
            content_type=content_type if isinstance(content_type, str) else None,
        )

    async def read_bytes(self, *, object_key: str) -> bytes:
        def _read() -> bytes:
            response = self._client.get_object(Bucket=self._bucket, Key=object_key)
            body = response["Body"]
            return cast(bytes, body.read(self._read_limit_bytes + 1))

        try:
            return cast(bytes, await asyncio.to_thread(_read))
        except ClientError as exc:
            if _is_not_found(exc):
                raise ObjectNotFoundError(object_key) from exc
            raise StorageUnavailableError(str(exc)) from exc
        except BotoCoreError as exc:
            raise StorageUnavailableError(str(exc)) from exc

    async def delete(self, *, object_key: str) -> None:
        def _delete() -> None:
            self._client.delete_object(Bucket=self._bucket, Key=object_key)

        try:
            await asyncio.to_thread(_delete)
        except (ClientError, BotoCoreError) as exc:
            raise StorageUnavailableError(str(exc)) from exc


class InMemoryObjectStorage:
    """测试替身：对象内容保存在内存；上传 URL 不需要真实网络。"""

    def __init__(self) -> None:
        self._objects: dict[str, tuple[bytes, str | None]] = {}
        self.last_upload_key: str | None = None

    def put_object(
        self, *, object_key: str, data: bytes, content_type: str | None = None
    ) -> None:
        self._objects[object_key] = (data, content_type)

    def remove_object(self, *, object_key: str) -> None:
        self._objects.pop(object_key, None)

    def object_keys(self) -> tuple[str, ...]:
        return tuple(self._objects)

    async def create_upload_url(
        self, *, object_key: str, content_type: str, expires_in: int
    ) -> str:
        self.last_upload_key = object_key
        return (
            f"https://storage.test/upload/{quote(object_key)}"
            f"?contentType={quote(content_type)}&expiresIn={expires_in}"
        )

    async def create_download_url(
        self, *, object_key: str, file_name: str, expires_in: int
    ) -> str:
        return (
            f"https://storage.test/download/{quote(object_key)}"
            f"?fileName={quote(file_name)}&expiresIn={expires_in}"
        )

    async def stat(self, *, object_key: str) -> StoredObject:
        stored = self._objects.get(object_key)
        if stored is None:
            raise ObjectNotFoundError(object_key)
        data, content_type = stored
        return StoredObject(size_bytes=len(data), content_type=content_type)

    async def read_bytes(self, *, object_key: str) -> bytes:
        stored = self._objects.get(object_key)
        if stored is None:
            raise ObjectNotFoundError(object_key)
        return stored[0]

    async def delete(self, *, object_key: str) -> None:
        self._objects.pop(object_key, None)


class UnavailableObjectStorage:
    """本地未配置对象存储时的占位实现；任何调用都返回 503。"""

    async def create_upload_url(
        self, *, object_key: str, content_type: str, expires_in: int
    ) -> str:
        raise StorageUnavailableError("对象存储未配置")

    async def create_download_url(
        self, *, object_key: str, file_name: str, expires_in: int
    ) -> str:
        raise StorageUnavailableError("对象存储未配置")

    async def stat(self, *, object_key: str) -> StoredObject:
        raise StorageUnavailableError("对象存储未配置")

    async def read_bytes(self, *, object_key: str) -> bytes:
        raise StorageUnavailableError("对象存储未配置")

    async def delete(self, *, object_key: str) -> None:
        raise StorageUnavailableError("对象存储未配置")


def create_object_storage(
    *,
    environment: str,
    endpoint_url: str,
    bucket: str,
    region: str,
    access_key_id: str,
    secret_access_key: str,
    max_upload_bytes: int,
) -> ObjectStorage:
    production = environment.strip().lower() in {"prod", "production"}
    configured = bool(
        endpoint_url.strip()
        and bucket.strip()
        and access_key_id.strip()
        and secret_access_key.strip()
    )
    if not configured:
        if production:
            raise StorageConfigurationError(
                "生产环境必须配置 CAIGOU_S3_ENDPOINT_URL、CAIGOU_S3_BUCKET、"
                "CAIGOU_S3_ACCESS_KEY_ID 和 CAIGOU_S3_SECRET_ACCESS_KEY"
            )
        return UnavailableObjectStorage()
    return S3ObjectStorage(
        endpoint_url=endpoint_url,
        bucket=bucket,
        region=region,
        access_key_id=access_key_id,
        secret_access_key=secret_access_key,
        read_limit_bytes=max_upload_bytes,
    )


def _attachment_disposition(file_name: str) -> str:
    safe = file_name.replace("\r", "").replace("\n", "").replace('"', "")
    return f"attachment; filename*=UTF-8''{quote(safe)}"


def _is_not_found(exc: ClientError) -> bool:
    error = exc.response.get("Error", {})
    code = error.get("Code") if isinstance(error, dict) else None
    return code in {"404", "NoSuchKey", "NotFound"}
