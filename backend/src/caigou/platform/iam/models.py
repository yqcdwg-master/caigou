"""IAM 表映射：既有组织/部门/用户，以及 SPEC-02 新增角色与授权表。"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import Mapped, mapped_column

from caigou.db.base import Base


UUID_TYPE = postgresql.UUID(as_uuid=True)


class Organization(Base):
    """``iam.organization`` 既有表映射。"""

    __tablename__ = "organization"
    __table_args__ = (
        UniqueConstraint("code", name="uq_organization_code"),
        CheckConstraint("status IN ('ACTIVE', 'INACTIVE')", name="status"),
        {"schema": "iam"},
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID_TYPE, primary_key=True)
    code: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, server_default="ACTIVE"
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False, server_default="1")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID_TYPE, nullable=True)
    updated_by: Mapped[uuid.UUID | None] = mapped_column(UUID_TYPE, nullable=True)


class Department(Base):
    """``iam.department`` 既有表映射。"""

    __tablename__ = "department"
    __table_args__ = (
        ForeignKeyConstraint(
            ["org_id"],
            ["iam.organization.id"],
            name="fk_department_org_id_organization",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["parent_id"],
            ["iam.department.id"],
            name="fk_department_parent_id_department",
            ondelete="RESTRICT",
        ),
        UniqueConstraint("org_id", "code", name="uq_department_org_code"),
        CheckConstraint("status IN ('ACTIVE', 'INACTIVE')", name="status"),
        Index("ix_department_org_parent", "org_id", "parent_id"),
        {"schema": "iam"},
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID_TYPE, primary_key=True)
    org_id: Mapped[uuid.UUID] = mapped_column(UUID_TYPE, nullable=False)
    parent_id: Mapped[uuid.UUID | None] = mapped_column(UUID_TYPE, nullable=True)
    code: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, server_default="ACTIVE"
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False, server_default="1")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class AppUser(Base):
    """``iam.app_user`` 既有表映射。"""

    __tablename__ = "app_user"
    __table_args__ = (
        UniqueConstraint("subject", name="uq_app_user_subject"),
        UniqueConstraint("email", name="uq_app_user_email"),
        CheckConstraint("status IN ('ACTIVE', 'DISABLED')", name="status"),
        Index("ix_app_user_status", "status"),
        {"schema": "iam"},
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID_TYPE, primary_key=True)
    subject: Mapped[str] = mapped_column(String(255), nullable=False)
    display_name: Mapped[str] = mapped_column(String(200), nullable=False)
    email: Mapped[str] = mapped_column(String(320), nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, server_default="ACTIVE"
    )
    last_login_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False, server_default="1")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class Role(Base):
    """``iam.role``：角色基线。"""

    __tablename__ = "role"
    __table_args__ = (
        UniqueConstraint("code", name="uq_role_code"),
        CheckConstraint(
            "role_type IN ('BUSINESS', 'PLATFORM', 'INTEGRATION')",
            name="role_type",
        ),
        CheckConstraint(
            "default_scope IN ('SELF', 'DEPT', 'ORG', 'CATEGORY', 'ASSIGNED', "
            "'ALL_AUDIT', 'NONE')",
            name="default_scope",
        ),
        CheckConstraint("status IN ('ACTIVE', 'INACTIVE')", name="status"),
        Index("ix_role_status", "status"),
        {"schema": "iam"},
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID_TYPE, primary_key=True)
    code: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    role_type: Mapped[str] = mapped_column(String(32), nullable=False)
    default_scope: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, server_default="ACTIVE"
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False, server_default="1")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID_TYPE, nullable=True)
    updated_by: Mapped[uuid.UUID | None] = mapped_column(UUID_TYPE, nullable=True)


class UserRole(Base):
    """``iam.user_role``：用户角色与数据范围授权。"""

    __tablename__ = "user_role"
    __table_args__ = (
        ForeignKeyConstraint(
            ["user_id"],
            ["iam.app_user.id"],
            name="fk_user_role_user_id_app_user",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["role_id"],
            ["iam.role.id"],
            name="fk_user_role_role_id_role",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["org_id"],
            ["iam.organization.id"],
            name="fk_user_role_org_id_organization",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["dept_id"],
            ["iam.department.id"],
            name="fk_user_role_dept_id_department",
            ondelete="RESTRICT",
        ),
        UniqueConstraint(
            "user_id",
            "role_id",
            "org_id",
            "dept_id",
            name="uq_user_role_scope",
            postgresql_nulls_not_distinct=True,
        ),
        CheckConstraint(
            "scope_type IN ('SELF', 'DEPT', 'ORG', 'ALL_AUDIT')",
            name="scope_type",
        ),
        CheckConstraint(
            "status IN ('ACTIVE', 'INACTIVE')",
            name="status",
        ),
        CheckConstraint(
            "(scope_type = 'SELF')"
            " OR (scope_type = 'DEPT' AND org_id IS NOT NULL AND dept_id IS NOT NULL)"
            " OR (scope_type = 'ORG' AND org_id IS NOT NULL AND dept_id IS NULL)"
            " OR (scope_type = 'ALL_AUDIT' AND org_id IS NULL AND dept_id IS NULL)",
            name="scope_shape",
        ),
        Index("ix_user_role_user", "user_id"),
        Index("ix_user_role_role", "role_id"),
        Index("ix_user_role_org_dept", "org_id", "dept_id"),
        Index("ix_user_role_status", "status"),
        {"schema": "iam"},
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID_TYPE, primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID_TYPE, nullable=False)
    role_id: Mapped[uuid.UUID] = mapped_column(UUID_TYPE, nullable=False)
    org_id: Mapped[uuid.UUID | None] = mapped_column(UUID_TYPE, nullable=True)
    dept_id: Mapped[uuid.UUID | None] = mapped_column(UUID_TYPE, nullable=True)
    scope_type: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, server_default="ACTIVE"
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False, server_default="1")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID_TYPE, nullable=True)
    updated_by: Mapped[uuid.UUID | None] = mapped_column(UUID_TYPE, nullable=True)


class RolePermission(Base):
    """``iam.role_permission``：角色到注册表权限编码的授权关系。"""

    __tablename__ = "role_permission"
    __table_args__ = (
        ForeignKeyConstraint(
            ["role_id"],
            ["iam.role.id"],
            name="fk_role_permission_role_id_role",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            r"permission_code ~ '^[a-z][a-z0-9_]*:[a-z][a-z0-9_]*$'",
            name="permission_code",
        ),
        Index("ix_role_permission_code", "permission_code"),
        {"schema": "iam"},
    )

    role_id: Mapped[uuid.UUID] = mapped_column(UUID_TYPE, primary_key=True)
    permission_code: Mapped[str] = mapped_column(
        String(120), primary_key=True, nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
