"""建立 IAM 角色与授权表。

Revision ID: 20261212_0002
Revises: 20261212_0001
Create Date: 2026-12-12
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql


revision: str = "20261212_0002"
down_revision: str | None = "20261212_0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "role",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("code", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("role_type", sa.String(length=32), nullable=False),
        sa.Column("default_scope", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=32), server_default="ACTIVE", nullable=False),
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
        sa.PrimaryKeyConstraint("id", name="pk_role"),
        sa.UniqueConstraint("code", name="uq_role_code"),
        sa.CheckConstraint(
            "role_type IN ('BUSINESS', 'PLATFORM', 'INTEGRATION')",
            name="role_type",
        ),
        sa.CheckConstraint(
            "default_scope IN ('SELF', 'DEPT', 'ORG', 'CATEGORY', 'ASSIGNED', "
            "'ALL_AUDIT', 'NONE')",
            name="default_scope",
        ),
        sa.CheckConstraint("status IN ('ACTIVE', 'INACTIVE')", name="status"),
        schema="iam",
    )
    op.create_index("ix_role_status", "role", ["status"], schema="iam")

    op.create_table(
        "user_role",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("role_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("dept_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("scope_type", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=32), server_default="ACTIVE", nullable=False),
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
            ["user_id"],
            ["iam.app_user.id"],
            name="fk_user_role_user_id_app_user",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["role_id"],
            ["iam.role.id"],
            name="fk_user_role_role_id_role",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["org_id"],
            ["iam.organization.id"],
            name="fk_user_role_org_id_organization",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["dept_id"],
            ["iam.department.id"],
            name="fk_user_role_dept_id_department",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_user_role"),
        sa.UniqueConstraint(
            "user_id",
            "role_id",
            "org_id",
            "dept_id",
            name="uq_user_role_scope",
            postgresql_nulls_not_distinct=True,
        ),
        sa.CheckConstraint(
            "scope_type IN ('SELF', 'DEPT', 'ORG', 'ALL_AUDIT')",
            name="scope_type",
        ),
        sa.CheckConstraint("status IN ('ACTIVE', 'INACTIVE')", name="status"),
        sa.CheckConstraint(
            "(scope_type = 'SELF')"
            " OR (scope_type = 'DEPT' AND org_id IS NOT NULL AND dept_id IS NOT NULL)"
            " OR (scope_type = 'ORG' AND org_id IS NOT NULL AND dept_id IS NULL)"
            " OR (scope_type = 'ALL_AUDIT' AND org_id IS NULL AND dept_id IS NULL)",
            name="scope_shape",
        ),
        schema="iam",
    )
    op.create_index("ix_user_role_user", "user_role", ["user_id"], schema="iam")
    op.create_index("ix_user_role_role", "user_role", ["role_id"], schema="iam")
    op.create_index(
        "ix_user_role_org_dept",
        "user_role",
        ["org_id", "dept_id"],
        schema="iam",
    )
    op.create_index("ix_user_role_status", "user_role", ["status"], schema="iam")

    op.create_table(
        "role_permission",
        sa.Column("role_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("permission_code", sa.String(length=120), nullable=False),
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
        sa.ForeignKeyConstraint(
            ["role_id"],
            ["iam.role.id"],
            name="fk_role_permission_role_id_role",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint(
            "role_id",
            "permission_code",
            name="pk_role_permission",
        ),
        sa.CheckConstraint(
            r"permission_code ~ '^[a-z][a-z0-9_]*:[a-z][a-z0-9_]*$'",
            name="permission_code",
        ),
        schema="iam",
    )
    op.create_index(
        "ix_role_permission_code",
        "role_permission",
        ["permission_code"],
        schema="iam",
    )


def downgrade() -> None:
    op.drop_index("ix_role_permission_code", table_name="role_permission", schema="iam")
    op.drop_table("role_permission", schema="iam")
    op.drop_index("ix_user_role_status", table_name="user_role", schema="iam")
    op.drop_index("ix_user_role_org_dept", table_name="user_role", schema="iam")
    op.drop_index("ix_user_role_role", table_name="user_role", schema="iam")
    op.drop_index("ix_user_role_user", table_name="user_role", schema="iam")
    op.drop_table("user_role", schema="iam")
    op.drop_index("ix_role_status", table_name="role", schema="iam")
    op.drop_table("role", schema="iam")
