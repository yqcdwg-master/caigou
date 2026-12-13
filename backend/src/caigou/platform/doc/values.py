"""附件模块的常量、值对象和错误类型。"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime


UPLOAD_PENDING = "PENDING"
UPLOAD_UPLOADED = "UPLOADED"
UPLOAD_SCANNING = "SCANNING"
UPLOAD_CLEAN = "CLEAN"
UPLOAD_INFECTED = "INFECTED"
UPLOAD_REJECTED = "REJECTED"
UPLOAD_REVOKED = "REVOKED"

UPLOAD_STATUSES = frozenset(
    {
        UPLOAD_PENDING,
        UPLOAD_UPLOADED,
        UPLOAD_SCANNING,
        UPLOAD_CLEAN,
        UPLOAD_INFECTED,
        UPLOAD_REJECTED,
        UPLOAD_REVOKED,
    }
)

SCAN_PENDING = "PENDING"
SCAN_SCANNING = "SCANNING"
SCAN_CLEAN = "CLEAN"
SCAN_INFECTED = "INFECTED"
SCAN_SKIPPED = "SKIPPED"

SCAN_STATUSES = frozenset(
    {SCAN_PENDING, SCAN_SCANNING, SCAN_CLEAN, SCAN_INFECTED, SCAN_SKIPPED}
)

STORAGE_BACKEND_S3 = "S3"
STORAGE_BACKEND_MEMORY = "MEMORY"

MAX_FILE_NAME_LENGTH = 255
MAX_CONTENT_TYPE_LENGTH = 127
MAX_SHA256_LENGTH = 64

ALLOWED_CONTENT_TYPES = frozenset(
    {
        "application/pdf",
        "image/png",
        "image/jpeg",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    }
)

CONTENT_TYPE_ALIASES: dict[str, str] = {
    "image/jpg": "image/jpeg",
    "image/pjpeg": "image/jpeg",
}

FORBIDDEN_CONTENT_TYPES = frozenset(
    {
        "text/html",
        "image/svg+xml",
        "application/javascript",
        "text/javascript",
        "application/x-msdownload",
        "application/x-executable",
        "application/x-sh",
    }
)


class DocValidationError(ValueError):
    """字段级校验失败；由 API 映射为 422 problem。"""

    def __init__(self, field: str, message: str, *, code: str = "INVALID") -> None:
        super().__init__(message)
        self.field = field
        self.message = message
        self.code = code


class ObjectNotFoundError(LookupError):
    """对象存储中不存在目标对象。"""


class AttachmentNotFoundError(LookupError):
    """附件不存在或当前用户不可见。"""


class AttachmentNotReadyError(RuntimeError):
    """附件尚未上传完成、已过期或不可绑定。"""

    def __init__(self, code: str = "ATTACHMENT_NOT_READY") -> None:
        super().__init__(code)
        self.code = code


class AttachmentRejectedError(RuntimeError):
    """附件校验失败，已进入 REJECTED。"""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


class AttachmentRevokedError(RuntimeError):
    """附件已撤销。"""


class StorageUnavailableError(RuntimeError):
    """对象存储未配置或暂不可用。"""


class AttachmentSubjectForbiddenError(PermissionError):
    """当前用户对业务对象没有所需权限。"""


class AttachmentLinkNotFoundError(LookupError):
    """附件与业务对象的关联不存在。"""


class AttachmentRoleConflictError(RuntimeError):
    """同一业务对象同一文件角色已绑定其他附件。"""


class AttachmentLinkImmutableError(RuntimeError):
    """关联已不可变，禁止撤销或改绑。"""


@dataclass(frozen=True, slots=True)
class StoredObject:
    size_bytes: int
    content_type: str | None


@dataclass(frozen=True, slots=True)
class ScanResult:
    engine: str
    result: str
    signature: str | None = None


@dataclass(frozen=True, slots=True)
class UploadIntentCommand:
    file_name: str
    content_type: str
    size_bytes: int
    sha256: str
    org_id: uuid.UUID | None


@dataclass(frozen=True, slots=True)
class AttachmentView:
    id: uuid.UUID
    org_id: uuid.UUID
    file_name: str
    content_type: str
    size_bytes: int
    sha256: str
    upload_status: str
    scan_status: str
    version: int
    created_by: uuid.UUID | None
    created_at: datetime
    completed_at: datetime | None
    upload_url: str | None = None
    upload_expires_at: datetime | None = None


@dataclass(frozen=True, slots=True)
class LinkCommand:
    subject_type: str
    subject_id: uuid.UUID
    file_role: str


@dataclass(frozen=True, slots=True)
class AttachmentLinkView:
    id: uuid.UUID
    attachment_id: uuid.UUID
    subject_type: str
    subject_id: uuid.UUID
    file_role: str
    immutable: bool
    version: int
    created_by: uuid.UUID | None
    created_at: datetime


@dataclass(frozen=True, slots=True)
class DownloadUrlView:
    download_url: str
    expires_at: datetime
    file_name: str
    content_type: str
    sha256: str
