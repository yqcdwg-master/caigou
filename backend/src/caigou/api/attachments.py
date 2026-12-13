"""附件上传意图、完成确认和元数据查询 API。"""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Body, Depends, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from caigou.api.auth import (
    get_security_audit_sink,
    request_client_ip,
    request_trace_id,
)
from caigou.api.base_common import CamelModel, action_guard
from caigou.api.errors import ApiError
from caigou.core.config import get_settings
from caigou.db.session import get_session
from caigou.platform.doc.permissions import (
    ATTACHMENT_CREATE,
    ATTACHMENT_DOWNLOAD,
    ATTACHMENT_LINK,
    ATTACHMENT_READ,
    ATTACHMENT_REVOKE,
)
from caigou.platform.doc.repository import DocRepository
from caigou.platform.doc.scan import (
    FileScanner,
    StructuralFileScanner,
    UnavailableFileScanner,
)
from caigou.platform.doc.service import (
    AGGREGATE_ATTACHMENT,
    AuditContext,
    DocService,
)
from caigou.platform.doc.storage import ObjectStorage
from caigou.platform.doc.values import (
    AttachmentLinkImmutableError,
    AttachmentLinkNotFoundError,
    AttachmentLinkView,
    AttachmentNotFoundError,
    AttachmentNotReadyError,
    AttachmentRejectedError,
    AttachmentRevokedError,
    AttachmentRoleConflictError,
    AttachmentSubjectForbiddenError,
    AttachmentView,
    DocValidationError,
    DownloadUrlView,
    LinkCommand,
    StorageUnavailableError,
    UploadIntentCommand,
)
from caigou.platform.iam.principal import Principal
from caigou.platform.iam.security_audit import SecurityAuditSink


router = APIRouter(tags=["attachments"])

require_attachment_create = action_guard(
    ATTACHMENT_CREATE,
    aggregate_type=AGGREGATE_ATTACHMENT,
    detail="当前账号无权创建附件上传意图。",
)
require_attachment_read = action_guard(
    ATTACHMENT_READ,
    aggregate_type=AGGREGATE_ATTACHMENT,
    detail="当前账号无权读取附件。",
)
require_attachment_link = action_guard(
    ATTACHMENT_LINK,
    aggregate_type=AGGREGATE_ATTACHMENT,
    detail="当前账号无权绑定附件。",
)
require_attachment_download = action_guard(
    ATTACHMENT_DOWNLOAD,
    aggregate_type=AGGREGATE_ATTACHMENT,
    detail="当前账号无权下载附件。",
)
require_attachment_revoke = action_guard(
    ATTACHMENT_REVOKE,
    aggregate_type=AGGREGATE_ATTACHMENT,
    detail="当前账号无权撤销附件。",
)


class UploadIntentRequest(CamelModel):
    file_name: str
    content_type: str
    size_bytes: int
    sha256: str
    org_id: UUID | None = None


class LinkRequest(CamelModel):
    subject_type: str
    subject_id: UUID
    file_role: str


class LinkResponse(CamelModel):
    id: UUID
    attachment_id: UUID
    subject_type: str
    subject_id: UUID
    file_role: str
    immutable: bool
    version: int
    created_by: UUID | None
    created_at: str

    @classmethod
    def from_view(cls, view: AttachmentLinkView) -> LinkResponse:
        return cls(
            id=view.id,
            attachment_id=view.attachment_id,
            subject_type=view.subject_type,
            subject_id=view.subject_id,
            file_role=view.file_role,
            immutable=view.immutable,
            version=view.version,
            created_by=view.created_by,
            created_at=view.created_at.isoformat(),
        )


class LinkListResponse(CamelModel):
    data: list[LinkResponse]


class DownloadUrlRequest(CamelModel):
    subject_type: str | None = None
    subject_id: UUID | None = None


class DownloadUrlResponse(CamelModel):
    download_url: str
    expires_at: str
    file_name: str
    content_type: str
    sha256: str

    @classmethod
    def from_view(cls, view: DownloadUrlView) -> DownloadUrlResponse:
        return cls(
            download_url=view.download_url,
            expires_at=view.expires_at.isoformat(),
            file_name=view.file_name,
            content_type=view.content_type,
            sha256=view.sha256,
        )


class RevokeRequest(CamelModel):
    reason: str


class AttachmentResponse(CamelModel):
    id: UUID
    org_id: UUID
    file_name: str
    content_type: str
    size_bytes: int
    sha256: str
    upload_status: str
    scan_status: str
    version: int
    created_by: UUID | None
    created_at: str
    completed_at: str | None
    upload_url: str | None = None
    upload_expires_at: str | None = None

    @classmethod
    def from_view(cls, view: AttachmentView) -> AttachmentResponse:
        return cls(
            id=view.id,
            org_id=view.org_id,
            file_name=view.file_name,
            content_type=view.content_type,
            size_bytes=view.size_bytes,
            sha256=view.sha256,
            upload_status=view.upload_status,
            scan_status=view.scan_status,
            version=view.version,
            created_by=view.created_by,
            created_at=view.created_at.isoformat(),
            completed_at=view.completed_at.isoformat() if view.completed_at else None,
            upload_url=view.upload_url,
            upload_expires_at=(
                view.upload_expires_at.isoformat() if view.upload_expires_at else None
            ),
        )


def get_object_storage(request: Request) -> ObjectStorage:
    storage: ObjectStorage | None = getattr(
        request.app.state, "object_storage", None
    )
    if storage is None:
        raise ApiError(
            status_code=503,
            code="STORAGE_UNAVAILABLE",
            title="附件存储暂不可用",
            detail="请稍后重试或联系系统管理员。",
        )
    return storage


def get_file_scanner(request: Request) -> FileScanner:
    scanner: FileScanner | None = getattr(
        request.app.state, "file_scanner", None
    )
    if scanner is not None:
        return scanner
    if get_settings().file_scanner == "external":
        return UnavailableFileScanner()
    return StructuralFileScanner()


def get_doc_service(
    request: Request,
    session: Annotated[AsyncSession, Depends(get_session)],
    storage: Annotated[ObjectStorage, Depends(get_object_storage)],
    scanner: Annotated[FileScanner, Depends(get_file_scanner)],
    sink: Annotated[SecurityAuditSink, Depends(get_security_audit_sink)],
) -> DocService:
    settings = get_settings()
    return DocService(
        DocRepository(session),
        storage,
        scanner,
        sink,
        max_upload_bytes=settings.attachment_max_upload_bytes,
        upload_url_ttl_seconds=settings.attachment_upload_url_ttl_seconds,
        download_url_ttl_seconds=settings.attachment_download_url_ttl_seconds,
        storage_backend="S3",
    )


def _audit_context(request: Request) -> AuditContext:
    return AuditContext(
        trace_id=request_trace_id(request),
        ip_address=request_client_ip(request),
        path=request.url.path,
    )


def _validation_problem(exc: DocValidationError) -> ApiError:
    status = 413 if exc.code == "ATTACHMENT_TOO_LARGE" else 422
    return ApiError(
        status_code=status,
        code=exc.code,
        title="附件校验失败",
        detail=exc.message,
        field_errors=[{"field": exc.field, "message": exc.message}],
    )


def _rejected_problem(exc: AttachmentRejectedError) -> ApiError:
    status = 413 if exc.code == "ATTACHMENT_TOO_LARGE" else 422
    if exc.code in {
        "ATTACHMENT_HASH_MISMATCH",
        "ATTACHMENT_SIZE_MISMATCH",
        "ATTACHMENT_NOT_READY",
        "ATTACHMENT_REVOKED",
        "ATTACHMENT_INFECTED",
    }:
        status = 409
    return ApiError(
        status_code=status,
        code=exc.code,
        title="附件不可用",
        detail=exc.message,
    )


@router.post(
    "/attachments/upload-intents",
    status_code=201,
    response_model=AttachmentResponse,
    response_model_by_alias=True,
)
async def create_upload_intent(
    body: Annotated[UploadIntentRequest, Body()],
    request: Request,
    response: Response,
    principal: Annotated[Principal, Depends(require_attachment_create)],
    service: Annotated[DocService, Depends(get_doc_service)],
) -> AttachmentResponse:
    try:
        view = await service.create_upload_intent(
            principal,
            UploadIntentCommand(
                file_name=body.file_name,
                content_type=body.content_type,
                size_bytes=body.size_bytes,
                sha256=body.sha256,
                org_id=body.org_id,
            ),
            _audit_context(request),
        )
    except DocValidationError as exc:
        raise _validation_problem(exc) from exc
    except AttachmentNotFoundError as exc:
        raise ApiError(
            status_code=403,
            code="DATA_SCOPE_DENIED",
            title="组织不在授权范围",
            detail="只能在已授权的组织下上传附件。",
        ) from exc
    except StorageUnavailableError as exc:
        raise ApiError(
            status_code=503,
            code="STORAGE_UNAVAILABLE",
            title="附件存储暂不可用",
            detail="请稍后重试或联系系统管理员。",
        ) from exc
    response.headers["Location"] = f"/api/v1/attachments/{view.id}"
    return AttachmentResponse.from_view(view)


@router.post(
    "/attachments/{attachment_id}/complete",
    response_model=AttachmentResponse,
    response_model_by_alias=True,
)
async def complete_upload(
    attachment_id: UUID,
    request: Request,
    principal: Annotated[Principal, Depends(require_attachment_create)],
    service: Annotated[DocService, Depends(get_doc_service)],
) -> AttachmentResponse:
    try:
        view = await service.complete(
            principal, attachment_id, _audit_context(request)
        )
    except AttachmentNotFoundError as exc:
        raise _not_found(exc) from exc
    except AttachmentNotReadyError as exc:
        raise ApiError(
            status_code=409,
            code="ATTACHMENT_NOT_READY",
            title="附件尚未就绪",
            detail="文件尚未上传、上传意图已过期或对象不存在。",
        ) from exc
    except AttachmentRevokedError as exc:
        raise ApiError(
            status_code=409,
            code="ATTACHMENT_REVOKED",
            title="附件已撤销",
            detail="该附件已被撤销，不能继续使用。",
        ) from exc
    except AttachmentRejectedError as exc:
        raise _rejected_problem(exc) from exc
    except DocValidationError as exc:
        raise _validation_problem(exc) from exc
    except StorageUnavailableError as exc:
        raise ApiError(
            status_code=503,
            code="STORAGE_UNAVAILABLE",
            title="附件存储暂不可用",
            detail="请稍后重试或联系系统管理员。",
        ) from exc
    return AttachmentResponse.from_view(view)


@router.get(
    "/attachments/{attachment_id}",
    response_model=AttachmentResponse,
    response_model_by_alias=True,
)
async def read_attachment(
    attachment_id: UUID,
    request: Request,
    principal: Annotated[Principal, Depends(require_attachment_read)],
    service: Annotated[DocService, Depends(get_doc_service)],
) -> AttachmentResponse:
    try:
        view = await service.get(
            principal, attachment_id, _audit_context(request)
        )
    except AttachmentNotFoundError as exc:
        raise _not_found(exc) from exc
    return AttachmentResponse.from_view(view)


@router.post(
    "/attachments/{attachment_id}/links",
    status_code=201,
    response_model=LinkResponse,
    response_model_by_alias=True,
)
async def bind_attachment(
    attachment_id: UUID,
    body: Annotated[LinkRequest, Body()],
    request: Request,
    response: Response,
    principal: Annotated[Principal, Depends(require_attachment_link)],
    service: Annotated[DocService, Depends(get_doc_service)],
) -> LinkResponse:
    try:
        view, created = await service.bind(
            principal,
            attachment_id,
            LinkCommand(
                subject_type=body.subject_type,
                subject_id=body.subject_id,
                file_role=body.file_role,
            ),
            _audit_context(request),
        )
    except AttachmentNotFoundError as exc:
        raise _not_found(exc) from exc
    except AttachmentRevokedError as exc:
        raise _revoked() from exc
    except AttachmentNotReadyError as exc:
        raise _not_ready() from exc
    except AttachmentSubjectForbiddenError as exc:
        raise _subject_forbidden() from exc
    except AttachmentRoleConflictError as exc:
        raise ApiError(
            status_code=409,
            code="ATTACHMENT_ROLE_CONFLICT",
            title="文件角色已绑定其他附件",
            detail="同一业务对象的同一文件角色只能绑定一个附件。",
        ) from exc
    except AttachmentLinkImmutableError as exc:
        raise _immutable() from exc
    except DocValidationError as exc:
        raise _validation_problem(exc) from exc
    except StorageUnavailableError as exc:
        raise _storage_unavailable() from exc
    response.status_code = 201 if created else 200
    return LinkResponse.from_view(view)


@router.get(
    "/attachments/{attachment_id}/links",
    response_model=LinkListResponse,
    response_model_by_alias=True,
)
async def list_attachment_links(
    attachment_id: UUID,
    request: Request,
    principal: Annotated[Principal, Depends(require_attachment_read)],
    service: Annotated[DocService, Depends(get_doc_service)],
) -> LinkListResponse:
    try:
        views = await service.list_links(
            principal, attachment_id, _audit_context(request)
        )
    except AttachmentNotFoundError as exc:
        raise _not_found(exc) from exc
    return LinkListResponse(
        data=[LinkResponse.from_view(view) for view in views]
    )


@router.post(
    "/attachments/{attachment_id}/download-url",
    response_model=DownloadUrlResponse,
    response_model_by_alias=True,
)
async def create_download_url(
    attachment_id: UUID,
    body: Annotated[DownloadUrlRequest, Body()],
    request: Request,
    principal: Annotated[Principal, Depends(require_attachment_download)],
    service: Annotated[DocService, Depends(get_doc_service)],
) -> DownloadUrlResponse:
    try:
        view = await service.create_download_url(
            principal,
            attachment_id,
            subject_type=body.subject_type,
            subject_id=body.subject_id,
            audit=_audit_context(request),
        )
    except AttachmentNotFoundError as exc:
        raise _not_found(exc) from exc
    except AttachmentLinkNotFoundError as exc:
        raise ApiError(
            status_code=404,
            code="ATTACHMENT_LINK_NOT_FOUND",
            title="附件未关联该业务对象",
            detail="附件不存在或当前账号无权访问该业务对象。",
        ) from exc
    except AttachmentRevokedError as exc:
        raise _revoked() from exc
    except AttachmentNotReadyError as exc:
        raise _not_ready() from exc
    except DocValidationError as exc:
        raise _validation_problem(exc) from exc
    except StorageUnavailableError as exc:
        raise _storage_unavailable() from exc
    return DownloadUrlResponse.from_view(view)


@router.post(
    "/attachments/{attachment_id}/revoke",
    response_model=AttachmentResponse,
    response_model_by_alias=True,
)
async def revoke_attachment(
    attachment_id: UUID,
    body: Annotated[RevokeRequest, Body()],
    request: Request,
    principal: Annotated[Principal, Depends(require_attachment_revoke)],
    service: Annotated[DocService, Depends(get_doc_service)],
) -> AttachmentResponse:
    try:
        view = await service.revoke(
            principal, attachment_id, body.reason, _audit_context(request)
        )
    except AttachmentNotFoundError as exc:
        raise _not_found(exc) from exc
    except AttachmentLinkImmutableError as exc:
        raise _immutable() from exc
    except DocValidationError as exc:
        raise _validation_problem(exc) from exc
    return AttachmentResponse.from_view(view)


def _revoked() -> ApiError:
    return ApiError(
        status_code=409,
        code="ATTACHMENT_REVOKED",
        title="附件已撤销",
        detail="该附件已被撤销，不能继续使用。",
    )


def _not_ready() -> ApiError:
    return ApiError(
        status_code=409,
        code="ATTACHMENT_NOT_READY",
        title="附件尚未就绪",
        detail="附件尚未通过校验或已过期。",
    )


def _immutable() -> ApiError:
    return ApiError(
        status_code=409,
        code="ATTACHMENT_LINK_IMMUTABLE",
        title="附件关联已不可变",
        detail="业务对象已锁定，附件关系不能撤销或改绑。",
    )


def _subject_forbidden() -> ApiError:
    return ApiError(
        status_code=403,
        code="ATTACHMENT_SUBJECT_FORBIDDEN",
        title="无权操作该业务对象附件",
        detail="当前账号无权访问该业务对象。",
    )


def _storage_unavailable() -> ApiError:
    return ApiError(
        status_code=503,
        code="STORAGE_UNAVAILABLE",
        title="附件存储暂不可用",
        detail="请稍后重试或联系系统管理员。",
    )


def _not_found(exc: Exception) -> ApiError:
    return ApiError(
        status_code=404,
        code="ATTACHMENT_NOT_FOUND",
        title="附件不存在",
        detail="附件不存在或当前账号无权访问。",
    )
