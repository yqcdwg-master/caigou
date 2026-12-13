"""附件上传核心用例。"""

from __future__ import annotations

import hashlib
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import NoReturn

from caigou.platform.doc.models import Attachment, AttachmentLink, FileScan
from caigou.platform.doc.repository import DocRepository
from caigou.platform.doc.scan import FileScanner
from caigou.platform.doc.storage import ObjectStorage
from caigou.platform.doc.subjects import get_subject_authorizer
from caigou.platform.doc.validation import (
    detect_content_type,
    ensure_declared_matches_detected,
    normalize_content_type,
    validate_intent,
)
from caigou.platform.doc.values import (
    SCAN_CLEAN,
    SCAN_INFECTED,
    UPLOAD_CLEAN,
    UPLOAD_INFECTED,
    UPLOAD_PENDING,
    UPLOAD_REJECTED,
    UPLOAD_REVOKED,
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
    ObjectNotFoundError,
    UploadIntentCommand,
)
from caigou.platform.iam.principal import Principal
from caigou.platform.iam.security_audit import (
    SecurityAuditEvent,
    SecurityAuditSink,
    record_security_audit,
)


AGGREGATE_ATTACHMENT = "ATTACHMENT"

ACTION_UPLOAD_INTENT_CREATED = "attachment.upload_intent_created"
ACTION_UPLOAD_COMPLETED = "attachment.upload_completed"
ACTION_UPLOAD_REJECTED = "attachment.upload_rejected"
ACTION_METADATA_DENIED = "attachment.metadata_denied"
ACTION_UPLOAD_DENIED = "attachment.upload_denied"
ACTION_LINKED = "attachment.linked"
ACTION_LINK_DENIED = "attachment.link_denied"
ACTION_DOWNLOAD_AUTHORIZED = "attachment.download_authorized"
ACTION_DOWNLOAD_DENIED = "attachment.download_denied"
ACTION_REVOKED = "attachment.revoked"
ACTION_REVOKE_DENIED = "attachment.revoke_denied"
ACTION_ACCESS_DENIED = "attachment.access_denied"

REASON_OUT_OF_SCOPE = "OUT_OF_SCOPE"
REASON_NOT_CREATOR = "NOT_CREATOR"
REASON_NO_SUBJECT_ACCESS = "NO_SUBJECT_ACCESS"
REASON_IMMUTABLE = "IMMUTABLE"
REASON_NOT_CLEAN = "NOT_CLEAN"


@dataclass(frozen=True, slots=True)
class AuditContext:
    trace_id: str
    ip_address: str | None
    path: str


class DocService:
    def __init__(
        self,
        repository: DocRepository,
        storage: ObjectStorage,
        scanner: FileScanner,
        sink: SecurityAuditSink,
        *,
        max_upload_bytes: int,
        upload_url_ttl_seconds: int,
        download_url_ttl_seconds: int,
        storage_backend: str,
    ) -> None:
        self._repo = repository
        self._storage = storage
        self._scanner = scanner
        self._sink = sink
        self._max_upload_bytes = max_upload_bytes
        self._upload_url_ttl_seconds = upload_url_ttl_seconds
        self._download_url_ttl_seconds = download_url_ttl_seconds
        self._storage_backend = storage_backend

    async def create_upload_intent(
        self,
        principal: Principal,
        command: UploadIntentCommand,
        audit: AuditContext,
    ) -> AttachmentView:
        validated = validate_intent(
            file_name=command.file_name,
            content_type=command.content_type,
            size_bytes=command.size_bytes,
            sha256=command.sha256,
            max_bytes=self._max_upload_bytes,
        )
        org_id = await self._resolve_org(principal, command.org_id, audit)

        attachment_id = uuid.uuid4()
        now = datetime.now(UTC)
        object_key = f"org/{org_id}/{now:%Y/%m}/{attachment_id}"
        upload_url = await self._storage.create_upload_url(
            object_key=object_key,
            content_type=validated.content_type,
            expires_in=self._upload_url_ttl_seconds,
        )
        expires_at = now + timedelta(seconds=self._upload_url_ttl_seconds)
        attachment = Attachment(
            id=attachment_id,
            org_id=org_id,
            object_key=object_key,
            file_name=validated.file_name,
            content_type=validated.content_type,
            size_bytes=validated.size_bytes,
            sha256=validated.sha256,
            upload_status=UPLOAD_PENDING,
            scan_status=UPLOAD_PENDING,
            declared_sha256=validated.sha256,
            declared_content_type=validated.content_type,
            storage_backend=self._storage_backend,
            upload_expires_at=expires_at,
            created_by=principal.user_id,
            updated_by=principal.user_id,
        )
        self._repo.add(attachment)
        await self._repo.flush()
        await self._repo.commit()

        await self._write_audit(
            audit,
            principal,
            action=ACTION_UPLOAD_INTENT_CREATED,
            attachment_id=attachment_id,
            after_json={
                "fileName": validated.file_name,
                "contentType": validated.content_type,
                "sizeBytes": validated.size_bytes,
                "sha256": validated.sha256,
            },
        )
        return _view(attachment, upload_url=upload_url)

    async def complete(
        self,
        principal: Principal,
        attachment_id: uuid.UUID,
        audit: AuditContext,
    ) -> AttachmentView:
        attachment = await self._repo.get(attachment_id, for_update=True)
        if attachment is None or attachment.created_by != principal.user_id:
            raise AttachmentNotFoundError(str(attachment_id))
        if attachment.upload_status == UPLOAD_REVOKED:
            raise AttachmentRevokedError(str(attachment_id))
        if attachment.upload_status == UPLOAD_CLEAN:
            await self._repo.commit()
            return _view(attachment)
        if attachment.upload_status == UPLOAD_REJECTED:
            await self._repo.commit()
            raise AttachmentRejectedError(
                attachment.rejected_reason or "ATTACHMENT_TYPE_NOT_ALLOWED",
                "附件校验未通过，请重新上传",
            )

        now = datetime.now(UTC)
        if now > attachment.upload_expires_at:
            await self._repo.rollback()
            raise AttachmentNotReadyError()

        try:
            data = await self._storage.read_bytes(object_key=attachment.object_key)
        except ObjectNotFoundError as exc:
            await self._repo.rollback()
            raise AttachmentNotReadyError() from exc

        if len(data) > self._max_upload_bytes:
            await self._reject(
                attachment,
                principal,
                audit,
                code="ATTACHMENT_TOO_LARGE",
                message="文件大小超过允许上限",
            )
        if len(data) != attachment.size_bytes:
            await self._reject(
                attachment,
                principal,
                audit,
                code="ATTACHMENT_SIZE_MISMATCH",
                message="实际文件大小与声明不一致",
            )

        try:
            detected = detect_content_type(data)
            ensure_declared_matches_detected(attachment.declared_content_type, detected)
        except DocValidationError as exc:
            await self._reject(
                attachment,
                principal,
                audit,
                code=exc.code,
                message=exc.message,
            )

        actual_sha256 = hashlib.sha256(data).hexdigest()
        if actual_sha256 != attachment.declared_sha256:
            await self._reject(
                attachment,
                principal,
                audit,
                code="ATTACHMENT_HASH_MISMATCH",
                message="SHA-256 与声明不一致",
            )

        scan_result = await self._scanner.scan(data=data, content_type=detected)
        if scan_result.result == SCAN_CLEAN:
            attachment.upload_status = UPLOAD_CLEAN
            attachment.scan_status = SCAN_CLEAN
        else:
            attachment.upload_status = UPLOAD_INFECTED
            attachment.scan_status = SCAN_INFECTED
        attachment.content_type = detected
        attachment.size_bytes = len(data)
        attachment.sha256 = actual_sha256
        attachment.completed_at = now
        attachment.updated_by = principal.user_id
        attachment.version += 1
        self._repo.add_scan(
            FileScan(
                id=uuid.uuid4(),
                attachment_id=attachment.id,
                engine=scan_result.engine,
                result=scan_result.result,
                signature=scan_result.signature,
            )
        )
        await self._repo.flush()
        await self._repo.commit()

        await self._write_audit(
            audit,
            principal,
            action=ACTION_UPLOAD_COMPLETED,
            attachment_id=attachment.id,
            after_json={
                "fileName": attachment.file_name,
                "contentType": attachment.content_type,
                "sizeBytes": attachment.size_bytes,
                "sha256": attachment.sha256,
                "uploadStatus": attachment.upload_status,
                "scanStatus": attachment.scan_status,
            },
        )
        if attachment.upload_status == UPLOAD_INFECTED:
            raise AttachmentRejectedError(
                "ATTACHMENT_INFECTED", "文件未通过扫描，禁止使用"
            )
        return _view(attachment)

    async def get(
        self,
        principal: Principal,
        attachment_id: uuid.UUID,
        audit: AuditContext,
    ) -> AttachmentView:
        attachment = await self._repo.get(attachment_id)
        if attachment is None:
            raise AttachmentNotFoundError(str(attachment_id))
        if attachment.created_by != principal.user_id:
            await self._write_audit(
                audit,
                principal,
                action=ACTION_METADATA_DENIED,
                attachment_id=attachment.id,
                after_json={"reason": REASON_NOT_CREATOR},
                reason=REASON_NOT_CREATOR,
            )
            raise AttachmentNotFoundError(str(attachment_id))
        return _view(attachment)

    async def bind(
        self,
        principal: Principal,
        attachment_id: uuid.UUID,
        command: LinkCommand,
        audit: AuditContext,
    ) -> tuple[AttachmentLinkView, bool]:
        subject_type = command.subject_type.strip()
        file_role = command.file_role.strip()
        if not subject_type or not file_role:
            raise DocValidationError("fileRole", "业务对象类型和文件角色不能为空")
        attachment = await self._require_attachment(
            principal, attachment_id, audit, for_update=True
        )
        if attachment.upload_status == UPLOAD_REVOKED:
            await self._repo.rollback()
            raise AttachmentRevokedError(str(attachment_id))
        if attachment.upload_status != UPLOAD_CLEAN:
            await self._repo.rollback()
            raise AttachmentNotReadyError()

        authorizer = get_subject_authorizer(subject_type)
        if not await authorizer.can_write(principal, subject_type, command.subject_id):
            await self._write_audit(
                audit,
                principal,
                action=ACTION_LINK_DENIED,
                attachment_id=attachment_id,
                after_json={
                    "subjectType": subject_type,
                    "subjectId": str(command.subject_id),
                    "fileRole": file_role,
                    "reason": REASON_NO_SUBJECT_ACCESS,
                },
                reason=REASON_NO_SUBJECT_ACCESS,
            )
            await self._repo.rollback()
            raise AttachmentSubjectForbiddenError(subject_type)

        existing = await self._repo.find_link(
            attachment_id=attachment_id,
            subject_type=subject_type,
            subject_id=command.subject_id,
            file_role=file_role,
        )
        if existing is not None:
            await self._repo.commit()
            return _link_view(existing), False

        conflict = await self._repo.find_subject_role_link(
            subject_type=subject_type,
            subject_id=command.subject_id,
            file_role=file_role,
        )
        if conflict is not None:
            conflict_id = conflict.id
            immutable = conflict.immutable or await authorizer.is_immutable(
                subject_type, command.subject_id
            )
            await self._repo.rollback()
            if immutable:
                raise AttachmentLinkImmutableError(str(conflict_id))
            raise AttachmentRoleConflictError(str(conflict_id))

        link = AttachmentLink(
            id=uuid.uuid4(),
            attachment_id=attachment_id,
            subject_type=subject_type,
            subject_id=command.subject_id,
            file_role=file_role,
            immutable=await authorizer.is_immutable(
                subject_type, command.subject_id
            ),
            created_by=principal.user_id,
            updated_by=principal.user_id,
        )
        self._repo.add_link(link)
        await self._repo.flush()
        await self._repo.commit()
        await self._write_audit(
            audit,
            principal,
            action=ACTION_LINKED,
            attachment_id=attachment_id,
            after_json={
                "subjectType": subject_type,
                "subjectId": str(command.subject_id),
                "fileRole": file_role,
                "immutable": link.immutable,
            },
        )
        return _link_view(link), True

    async def list_links(
        self,
        principal: Principal,
        attachment_id: uuid.UUID,
        audit: AuditContext,
    ) -> list[AttachmentLinkView]:
        attachment = await self._require_attachment(
            principal, attachment_id, audit, for_update=False
        )
        if attachment.created_by != principal.user_id:
            await self._write_audit(
                audit,
                principal,
                action=ACTION_METADATA_DENIED,
                attachment_id=attachment.id,
                after_json={"reason": REASON_NOT_CREATOR},
                reason=REASON_NOT_CREATOR,
            )
            raise AttachmentNotFoundError(str(attachment_id))
        links = await self._repo.list_links(attachment_id)
        return [_link_view(link) for link in links]

    async def create_download_url(
        self,
        principal: Principal,
        attachment_id: uuid.UUID,
        *,
        subject_type: str | None,
        subject_id: uuid.UUID | None,
        audit: AuditContext,
    ) -> DownloadUrlView:
        attachment = await self._require_attachment(
            principal, attachment_id, audit, for_update=False
        )
        if attachment.upload_status == UPLOAD_REVOKED:
            await self._audit_download_denied(
                audit, principal, attachment_id, "ATTACHMENT_REVOKED"
            )
            raise AttachmentRevokedError(str(attachment_id))
        if attachment.upload_status != UPLOAD_CLEAN:
            await self._audit_download_denied(
                audit, principal, attachment_id, REASON_NOT_CLEAN
            )
            raise AttachmentNotReadyError()

        if (subject_type is None) != (subject_id is None):
            raise DocValidationError(
                "subjectType", "subjectType 和 subjectId 必须同时提供"
            )

        link: AttachmentLink | None = None
        if subject_type is not None and subject_id is not None:
            normalized_type = subject_type.strip()
            link = await self._find_any_link(
                attachment_id, normalized_type, subject_id
            )
            authorizer = get_subject_authorizer(normalized_type)
            if link is None or not await authorizer.can_read(
                principal, normalized_type, subject_id
            ):
                await self._audit_download_denied(
                    audit, principal, attachment_id, REASON_NO_SUBJECT_ACCESS,
                    subject_type=normalized_type, subject_id=subject_id,
                )
                raise AttachmentLinkNotFoundError(str(attachment_id))
        elif attachment.created_by != principal.user_id:
            await self._audit_download_denied(
                audit, principal, attachment_id, REASON_NOT_CREATOR
            )
            raise AttachmentNotFoundError(str(attachment_id))

        download_url = await self._storage.create_download_url(
            object_key=attachment.object_key,
            file_name=attachment.file_name,
            expires_in=self._download_url_ttl_seconds,
        )
        expires_at = datetime.now(UTC) + timedelta(
            seconds=self._download_url_ttl_seconds
        )
        await self._write_audit(
            audit,
            principal,
            action=ACTION_DOWNLOAD_AUTHORIZED,
            attachment_id=attachment_id,
            after_json={
                "subjectType": subject_type,
                "subjectId": str(subject_id) if subject_id else None,
                "fileRole": link.file_role if link is not None else None,
            },
        )
        return DownloadUrlView(
            download_url=download_url,
            expires_at=expires_at,
            file_name=attachment.file_name,
            content_type=attachment.content_type,
            sha256=attachment.sha256,
        )

    async def revoke(
        self,
        principal: Principal,
        attachment_id: uuid.UUID,
        reason: str,
        audit: AuditContext,
    ) -> AttachmentView:
        normalized_reason = reason.strip()
        if not normalized_reason:
            raise DocValidationError("reason", "撤销原因不能为空")
        if len(normalized_reason) > 500:
            raise DocValidationError("reason", "撤销原因不能超过 500 字符")
        attachment = await self._require_attachment(
            principal, attachment_id, audit, for_update=True
        )
        if attachment.upload_status == UPLOAD_REVOKED:
            await self._repo.commit()
            return _view(attachment)

        links = await self._repo.list_links(attachment_id)
        for link in links:
            authorizer = get_subject_authorizer(link.subject_type)
            if link.immutable or await authorizer.is_immutable(
                link.subject_type, link.subject_id
            ):
                link_id = link.id
                await self._write_audit(
                    audit,
                    principal,
                    action=ACTION_REVOKE_DENIED,
                    attachment_id=attachment_id,
                    after_json={"reason": REASON_IMMUTABLE},
                    reason=REASON_IMMUTABLE,
                )
                await self._repo.rollback()
                raise AttachmentLinkImmutableError(str(link_id))

        now = datetime.now(UTC)
        attachment.upload_status = UPLOAD_REVOKED
        attachment.revoked_at = now
        attachment.revoked_by = principal.user_id
        attachment.revoke_reason = normalized_reason
        attachment.updated_by = principal.user_id
        attachment.version += 1
        await self._repo.flush()
        await self._repo.commit()
        await self._write_audit(
            audit,
            principal,
            action=ACTION_REVOKED,
            attachment_id=attachment_id,
            after_json={
                "reason": normalized_reason,
                "revokedAt": now.isoformat(),
            },
            reason=normalized_reason,
        )
        return _view(attachment)

    async def _find_any_link(
        self,
        attachment_id: uuid.UUID,
        subject_type: str,
        subject_id: uuid.UUID,
    ) -> AttachmentLink | None:
        links = await self._repo.list_links(attachment_id)
        return next(
            (
                link
                for link in links
                if link.subject_type == subject_type and link.subject_id == subject_id
            ),
            None,
        )

    async def _require_attachment(
        self,
        principal: Principal,
        attachment_id: uuid.UUID,
        audit: AuditContext,
        *,
        for_update: bool,
    ) -> Attachment:
        attachment = await self._repo.get(attachment_id, for_update=for_update)
        if attachment is None or attachment.org_id not in principal.org_ids:
            await self._write_audit(
                audit,
                principal,
                action=ACTION_ACCESS_DENIED,
                attachment_id=attachment_id,
                after_json={"reason": REASON_OUT_OF_SCOPE},
                reason=REASON_OUT_OF_SCOPE,
            )
            raise AttachmentNotFoundError(str(attachment_id))
        return attachment

    async def _audit_download_denied(
        self,
        audit: AuditContext,
        principal: Principal,
        attachment_id: uuid.UUID,
        reason: str,
        *,
        subject_type: str | None = None,
        subject_id: uuid.UUID | None = None,
    ) -> None:
        await self._write_audit(
            audit,
            principal,
            action=ACTION_DOWNLOAD_DENIED,
            attachment_id=attachment_id,
            after_json={
                "reason": reason,
                "subjectType": subject_type,
                "subjectId": str(subject_id) if subject_id else None,
            },
            reason=reason,
        )

    async def _resolve_org(
        self,
        principal: Principal,
        requested: uuid.UUID | None,
        audit: AuditContext,
    ) -> uuid.UUID:
        if not principal.org_ids or (
            requested is not None and requested not in principal.org_ids
        ):
            await self._write_audit(
                audit,
                principal,
                action=ACTION_UPLOAD_DENIED,
                attachment_id=requested or principal.user_id,
                after_json={"reason": REASON_OUT_OF_SCOPE},
                reason=REASON_OUT_OF_SCOPE,
            )
            raise AttachmentNotFoundError(str(requested))
        if requested is None:
            return min(principal.org_ids, key=lambda value: value.int)
        return requested

    async def _reject(
        self,
        attachment: Attachment,
        principal: Principal,
        audit: AuditContext,
        *,
        code: str,
        message: str,
    ) -> NoReturn:
        attachment.upload_status = UPLOAD_REJECTED
        attachment.rejected_reason = code
        attachment.completed_at = datetime.now(UTC)
        attachment.updated_by = principal.user_id
        attachment.version += 1
        await self._repo.flush()
        await self._repo.commit()
        await self._write_audit(
            audit,
            principal,
            action=ACTION_UPLOAD_REJECTED,
            attachment_id=attachment.id,
            after_json={
                "fileName": attachment.file_name,
                "sizeBytes": attachment.size_bytes,
                "reason": code,
            },
            reason=code,
        )
        raise AttachmentRejectedError(code, message)

    async def _write_audit(
        self,
        audit: AuditContext,
        principal: Principal,
        *,
        action: str,
        attachment_id: uuid.UUID,
        after_json: dict[str, object],
        reason: str = "",
    ) -> None:
        await record_security_audit(
            self._sink,
            SecurityAuditEvent(
                action=action,
                reason=reason,
                actor_id=principal.user_id,
                aggregate_id=attachment_id,
                aggregate_type=AGGREGATE_ATTACHMENT,
                trace_id=audit.trace_id,
                path=audit.path,
                ip_address=audit.ip_address,
                after_json=after_json,
            ),
        )


def _view(attachment: Attachment, *, upload_url: str | None = None) -> AttachmentView:
    return AttachmentView(
        id=attachment.id,
        org_id=attachment.org_id,
        file_name=attachment.file_name,
        content_type=attachment.content_type,
        size_bytes=attachment.size_bytes,
        sha256=attachment.sha256,
        upload_status=attachment.upload_status,
        scan_status=attachment.scan_status,
        version=attachment.version,
        created_by=attachment.created_by,
        created_at=attachment.created_at,
        completed_at=attachment.completed_at,
        upload_url=upload_url,
        upload_expires_at=attachment.upload_expires_at if upload_url else None,
    )


def _link_view(link: AttachmentLink) -> AttachmentLinkView:
    return AttachmentLinkView(
        id=link.id,
        attachment_id=link.attachment_id,
        subject_type=link.subject_type,
        subject_id=link.subject_id,
        file_role=link.file_role,
        immutable=link.immutable,
        version=link.version,
        created_by=link.created_by,
        created_at=link.created_at,
    )


def normalized_content_type(value: str) -> str:
    return normalize_content_type(value)
