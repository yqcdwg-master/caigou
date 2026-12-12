"""IAM 查询仓储：按外部 ``subject`` 读取用户、启用角色、权限和授权范围。"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from caigou.platform.iam.models import (
    AppUser,
    Department,
    Organization,
    Role,
    RolePermission,
    UserRole,
)


ACTIVE = "ACTIVE"


@dataclass(frozen=True, slots=True)
class OrganizationRef:
    id: UUID
    code: str
    name: str
    status: str


@dataclass(frozen=True, slots=True)
class DepartmentRef:
    id: UUID
    org_id: UUID
    code: str
    name: str
    status: str


@dataclass(frozen=True, slots=True)
class Assignment:
    role_id: UUID
    role_code: str
    role_name: str
    scope_type: str
    org_id: UUID | None
    dept_id: UUID | None
    org: OrganizationRef | None
    dept: DepartmentRef | None

    @property
    def is_effective(self) -> bool:
        """角色、组织和部门都处于启用状态时授权才生效。"""

        if self.org is not None and self.org.status != ACTIVE:
            return False
        if self.dept is not None and self.dept.status != ACTIVE:
            return False
        return True


class IamRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_user_by_subject(self, subject: str) -> AppUser | None:
        result = await self._session.execute(
            select(AppUser).where(AppUser.subject == subject)
        )
        return result.scalar_one_or_none()

    async def get_user_by_id(self, user_id: UUID) -> AppUser | None:
        result = await self._session.execute(
            select(AppUser).where(AppUser.id == user_id)
        )
        return result.scalar_one_or_none()

    async def list_assignments(self, user_id: UUID) -> list[Assignment]:
        statement = (
            select(UserRole, Role, Organization, Department)
            .select_from(UserRole)
            .join(Role, UserRole.role_id == Role.id)
            .outerjoin(Organization, UserRole.org_id == Organization.id)
            .outerjoin(Department, UserRole.dept_id == Department.id)
            .where(
                UserRole.user_id == user_id,
                UserRole.status == ACTIVE,
                Role.status == ACTIVE,
            )
            .order_by(Role.code, UserRole.scope_type, UserRole.id)
        )
        rows = (await self._session.execute(statement)).all()
        return [
            Assignment(
                role_id=role.id,
                role_code=role.code,
                role_name=role.name,
                scope_type=user_role.scope_type,
                org_id=user_role.org_id,
                dept_id=user_role.dept_id,
                org=_organization_ref(organization),
                dept=_department_ref(department),
            )
            for user_role, role, organization, department in rows
        ]

    async def list_permissions(self, role_ids: Iterable[UUID]) -> frozenset[str]:
        ids = list(dict.fromkeys(role_ids))
        if not ids:
            return frozenset()
        result = await self._session.execute(
            select(RolePermission.permission_code).where(
                RolePermission.role_id.in_(ids)
            )
        )
        return frozenset(result.scalars().all())


def _organization_ref(organization: Organization | None) -> OrganizationRef | None:
    if organization is None:
        return None
    return OrganizationRef(
        id=organization.id,
        code=organization.code,
        name=organization.name,
        status=organization.status,
    )


def _department_ref(department: Department | None) -> DepartmentRef | None:
    if department is None:
        return None
    return DepartmentRef(
        id=department.id,
        org_id=department.org_id,
        code=department.code,
        name=department.name,
        status=department.status,
    )
