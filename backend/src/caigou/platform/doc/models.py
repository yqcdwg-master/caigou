"""``doc`` schema ORM 映射。

只映射表结构，不依赖 API 或存储实现；约束名称与迁移
``20261213_0004_doc`` 保持一致。
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    CHAR,
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import Mapped, mapped_column

from caigou.db.base import Base


UUID_TYPE = postgresql.UUID(as_uuid=True)
TIMESTAMP = DateTime(timezone=True)


class Attachment(Base):
    __tablename__ = "attachment"
    __table_args__ = (
        ForeignKeyConstraint(
            ["org_id"],
            ["iam.organization.id"],
            name="fk_attachment_org",
            ondelete="RESTRICT",
        ),
        UniqueConstraint("object_key", name="uq_attachment_object_key"),
        CheckConstraint("btrim(file_name) <> ''", name="ck_attachment_file_name"),
        CheckConstraint("size_bytes > 0", name="ck_attachment_size_positive"),
        CheckConstraint(
            r"sha256 ~ '^[0-9a-f]{64}$'", name="ck_attachment_sha256_format"
        ),
        CheckConstraint(
            r"declared_sha256 ~ '^[0-9a-f]{64}$'",
            name="ck_attachment_declared_sha256_format",
        ),
        CheckConstraint(
            "upload_status IN "
            "('PENDING','UPLOADED','SCANNING','CLEAN','INFECTED','REJECTED','REVOKED')",
            name="ck_attachment_upload_status",
        ),
        CheckConstraint(
            "scan_status IN ('PENDING','SCANNING','CLEAN','INFECTED','SKIPPED')",
            name="ck_attachment_scan_status",
        ),
        CheckConstraint(
            "completed_at IS NULL OR completed_at >= created_at",
            name="ck_attachment_completed_at",
        ),
        CheckConstraint(
            "upload_status <> 'REVOKED' OR "
            "(revoked_at IS NOT NULL AND btrim(revoke_reason) <> '')",
            name="ck_attachment_revoke_fields",
        ),
        Index(
            "ix_attachment_org_status_created",
            "org_id",
            "upload_status",
            text("created_at DESC"),
        ),
        Index(
            "ix_attachment_created_by_created",
            "created_by",
            text("created_at DESC"),
        ),
        {"schema": "doc"},
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID_TYPE, primary_key=True)
    org_id: Mapped[uuid.UUID] = mapped_column(UUID_TYPE, nullable=False)
    object_key: Mapped[str] = mapped_column(String(512), nullable=False)
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    content_type: Mapped[str] = mapped_column(String(127), nullable=False)
    size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    sha256: Mapped[str] = mapped_column(CHAR(64), nullable=False)
    upload_status: Mapped[str] = mapped_column(
        String(32), nullable=False, server_default="PENDING"
    )
    scan_status: Mapped[str] = mapped_column(
        String(32), nullable=False, server_default="PENDING"
    )
    declared_sha256: Mapped[str] = mapped_column(CHAR(64), nullable=False)
    declared_content_type: Mapped[str] = mapped_column(String(127), nullable=False)
    storage_backend: Mapped[str] = mapped_column(
        String(32), nullable=False, server_default="S3"
    )
    upload_expires_at: Mapped[datetime] = mapped_column(TIMESTAMP, nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(TIMESTAMP, nullable=True)
    rejected_reason: Mapped[str | None] = mapped_column(String(64), nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(TIMESTAMP, nullable=True)
    revoked_by: Mapped[uuid.UUID | None] = mapped_column(UUID_TYPE, nullable=True)
    revoke_reason: Mapped[str | None] = mapped_column(String(500), nullable=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, server_default="1")
    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP, nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        TIMESTAMP, nullable=False, server_default=func.now()
    )
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID_TYPE, nullable=True)
    updated_by: Mapped[uuid.UUID | None] = mapped_column(UUID_TYPE, nullable=True)


class FileScan(Base):
    __tablename__ = "file_scan"
    __table_args__ = (
        ForeignKeyConstraint(
            ["attachment_id"],
            ["doc.attachment.id"],
            name="fk_file_scan_attachment",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "result IN ('CLEAN','INFECTED','ERROR')", name="ck_file_scan_result"
        ),
        Index(
            "ix_file_scan_attachment_scanned",
            "attachment_id",
            text("scanned_at DESC"),
        ),
        {"schema": "doc"},
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID_TYPE, primary_key=True)
    attachment_id: Mapped[uuid.UUID] = mapped_column(UUID_TYPE, nullable=False)
    engine: Mapped[str] = mapped_column(String(64), nullable=False)
    result: Mapped[str] = mapped_column(String(32), nullable=False)
    signature: Mapped[str | None] = mapped_column(String(255), nullable=True)
    scanned_at: Mapped[datetime] = mapped_column(
        TIMESTAMP, nullable=False, server_default=func.now()
    )


class AttachmentLink(Base):
    __tablename__ = "attachment_link"
    __table_args__ = (
        ForeignKeyConstraint(
            ["attachment_id"],
            ["doc.attachment.id"],
            name="fk_attachment_link_attachment",
            ondelete="RESTRICT",
        ),
        UniqueConstraint(
            "attachment_id",
            "subject_type",
            "subject_id",
            "file_role",
            name="uq_attachment_link_role",
        ),
        UniqueConstraint(
            "subject_type",
            "subject_id",
            "file_role",
            name="uq_attachment_link_subject_role",
        ),
        CheckConstraint(
            "btrim(subject_type) <> ''", name="ck_attachment_link_subject_type"
        ),
        CheckConstraint("btrim(file_role) <> ''", name="ck_attachment_link_file_role"),
        Index("ix_attachment_link_subject", "subject_type", "subject_id"),
        Index("ix_attachment_link_attachment", "attachment_id"),
        {"schema": "doc"},
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID_TYPE, primary_key=True)
    attachment_id: Mapped[uuid.UUID] = mapped_column(UUID_TYPE, nullable=False)
    subject_type: Mapped[str] = mapped_column(String(80), nullable=False)
    subject_id: Mapped[uuid.UUID] = mapped_column(UUID_TYPE, nullable=False)
    file_role: Mapped[str] = mapped_column(String(64), nullable=False)
    immutable: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False, server_default="1")
    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP, nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        TIMESTAMP, nullable=False, server_default=func.now()
    )
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID_TYPE, nullable=True)
    updated_by: Mapped[uuid.UUID | None] = mapped_column(UUID_TYPE, nullable=True)
