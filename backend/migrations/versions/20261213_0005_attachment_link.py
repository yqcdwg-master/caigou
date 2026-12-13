"""新增附件业务关联与撤销字段。

Revision ID: 20261213_0005
Revises: 20261213_0004
Create Date: 2026-12-13
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql


revision: str = "20261213_0005"
down_revision: str | None = "20261213_0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "attachment",
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        schema="doc",
    )
    op.add_column(
        "attachment",
        sa.Column("revoked_by", postgresql.UUID(as_uuid=True), nullable=True),
        schema="doc",
    )
    op.add_column(
        "attachment",
        sa.Column("revoke_reason", sa.String(length=500), nullable=True),
        schema="doc",
    )
    op.create_check_constraint(
        "ck_attachment_revoke_fields",
        "attachment",
        "upload_status <> 'REVOKED' OR "
        "(revoked_at IS NOT NULL AND btrim(revoke_reason) <> '')",
        schema="doc",
    )

    op.create_table(
        "attachment_link",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("attachment_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("subject_type", sa.String(length=80), nullable=False),
        sa.Column("subject_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("file_role", sa.String(length=64), nullable=False),
        sa.Column("immutable", sa.Boolean(), server_default=sa.text("false"), nullable=False),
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
            ["attachment_id"],
            ["doc.attachment.id"],
            name="fk_attachment_link_attachment",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_attachment_link"),
        sa.UniqueConstraint(
            "attachment_id",
            "subject_type",
            "subject_id",
            "file_role",
            name="uq_attachment_link_role",
        ),
        sa.UniqueConstraint(
            "subject_type",
            "subject_id",
            "file_role",
            name="uq_attachment_link_subject_role",
        ),
        sa.CheckConstraint(
            "btrim(subject_type) <> ''", name="ck_attachment_link_subject_type"
        ),
        sa.CheckConstraint(
            "btrim(file_role) <> ''", name="ck_attachment_link_file_role"
        ),
        schema="doc",
    )
    op.create_index(
        "ix_attachment_link_subject",
        "attachment_link",
        ["subject_type", "subject_id"],
        schema="doc",
    )
    op.create_index(
        "ix_attachment_link_attachment",
        "attachment_link",
        ["attachment_id"],
        schema="doc",
    )


def downgrade() -> None:
    op.drop_index(
        "ix_attachment_link_attachment", table_name="attachment_link", schema="doc"
    )
    op.drop_index(
        "ix_attachment_link_subject", table_name="attachment_link", schema="doc"
    )
    op.drop_table("attachment_link", schema="doc")
    op.drop_constraint(
        "ck_attachment_revoke_fields",
        "attachment",
        type_="check",
        schema="doc",
    )
    op.drop_column("attachment", "revoke_reason", schema="doc")
    op.drop_column("attachment", "revoked_by", schema="doc")
    op.drop_column("attachment", "revoked_at", schema="doc")
