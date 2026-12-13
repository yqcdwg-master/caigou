"""建立附件元数据 ``doc`` schema。

Revision ID: 20261213_0004
Revises: 20261212_0003
Create Date: 2026-12-13
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql


revision: str = "20261213_0004"
down_revision: str | None = "20261212_0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("CREATE SCHEMA IF NOT EXISTS doc")

    op.create_table(
        "attachment",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("object_key", sa.String(length=512), nullable=False),
        sa.Column("file_name", sa.String(length=255), nullable=False),
        sa.Column("content_type", sa.String(length=127), nullable=False),
        sa.Column("size_bytes", sa.BigInteger(), nullable=False),
        sa.Column("sha256", sa.CHAR(length=64), nullable=False),
        sa.Column(
            "upload_status", sa.String(length=32), server_default="PENDING", nullable=False
        ),
        sa.Column(
            "scan_status", sa.String(length=32), server_default="PENDING", nullable=False
        ),
        sa.Column("declared_sha256", sa.CHAR(length=64), nullable=False),
        sa.Column("declared_content_type", sa.String(length=127), nullable=False),
        sa.Column(
            "storage_backend", sa.String(length=32), server_default="S3", nullable=False
        ),
        sa.Column("upload_expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("rejected_reason", sa.String(length=64), nullable=True),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["org_id"],
            ["iam.organization.id"],
            name="fk_attachment_org",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_attachment"),
        sa.UniqueConstraint("object_key", name="uq_attachment_object_key"),
        sa.CheckConstraint("btrim(file_name) <> ''", name="ck_attachment_file_name"),
        sa.CheckConstraint("size_bytes > 0", name="ck_attachment_size_positive"),
        sa.CheckConstraint(
            r"sha256 ~ '^[0-9a-f]{64}$'", name="ck_attachment_sha256_format"
        ),
        sa.CheckConstraint(
            r"declared_sha256 ~ '^[0-9a-f]{64}$'",
            name="ck_attachment_declared_sha256_format",
        ),
        sa.CheckConstraint(
            "upload_status IN "
            "('PENDING','UPLOADED','SCANNING','CLEAN','INFECTED','REJECTED','REVOKED')",
            name="ck_attachment_upload_status",
        ),
        sa.CheckConstraint(
            "scan_status IN ('PENDING','SCANNING','CLEAN','INFECTED','SKIPPED')",
            name="ck_attachment_scan_status",
        ),
        sa.CheckConstraint(
            "completed_at IS NULL OR completed_at >= created_at",
            name="ck_attachment_completed_at",
        ),
        schema="doc",
    )
    op.create_index(
        "ix_attachment_org_status_created",
        "attachment",
        ["org_id", "upload_status", sa.text("created_at DESC")],
        schema="doc",
    )
    op.create_index(
        "ix_attachment_created_by_created",
        "attachment",
        ["created_by", sa.text("created_at DESC")],
        schema="doc",
    )

    op.create_table(
        "file_scan",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("attachment_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("engine", sa.String(length=64), nullable=False),
        sa.Column("result", sa.String(length=32), nullable=False),
        sa.Column("signature", sa.String(length=255), nullable=True),
        sa.Column(
            "scanned_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["attachment_id"],
            ["doc.attachment.id"],
            name="fk_file_scan_attachment",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_file_scan"),
        sa.CheckConstraint(
            "result IN ('CLEAN','INFECTED','ERROR')", name="ck_file_scan_result"
        ),
        schema="doc",
    )
    op.create_index(
        "ix_file_scan_attachment_scanned",
        "file_scan",
        ["attachment_id", sa.text("scanned_at DESC")],
        schema="doc",
    )


def downgrade() -> None:
    op.drop_index(
        "ix_file_scan_attachment_scanned", table_name="file_scan", schema="doc"
    )
    op.drop_table("file_scan", schema="doc")
    op.drop_index(
        "ix_attachment_created_by_created", table_name="attachment", schema="doc"
    )
    op.drop_index(
        "ix_attachment_org_status_created", table_name="attachment", schema="doc"
    )
    op.drop_table("attachment", schema="doc")
    op.execute("DROP SCHEMA IF EXISTS doc")
