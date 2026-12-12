"""IAM 查询仓储：按外部 ``subject`` 读取用户、启用角色、权限和授权范围。"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import InstrumentedAttribute

from caigou.platform.iam.models import (
    AppUser,
    Department,
    Organization,
    Role,
    RolePermission,
    UserRole,
)
from caigou.platform.iam.principal import Principal
from caigou.platform.iam.scope import build_scope_filter


ACTIVE = "ACTIVE"

USER_SORT_FIELDS: Mapping[str, InstrumentedAttribute[Any]] = MappingProxyType(
    {
        "displayName": AppUser.display_name,
        "email": AppUser.email,
        "status": AppUser.status,
        "createdAt": AppUser.created_at,
    }
)


@dataclass(frozen=True, slots=True)
class UserListQuery:
    """IAM 用户列表查询参数（已通过 API 层校验）。"""

    page: int = 0
    size: int = 20
    status: str | None = None
    q: str | None = None
    sort_field: str = "displayName"
    sort_desc: bool = False


@dataclass(frozen=True, slots=True)
class UserSummaryRow:
    id: UUID
    display_name: str
    email: str
    status: str
    roles: tuple[str, ...]
    org_ids: tuple[UUID, ...]
    dept_ids: tuple[UUID, ...]


@dataclass(slots=True)
class _UserAggregation:
    roles: set[str]
    org_ids: set[UUID]
    dept_ids: set[UUID]


def _like_pattern(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def _sorted_uuids(values: set[UUID]) -> tuple[UUID, ...]:
    return tuple(sorted(values, key=str))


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

    async def search_users(
        self,
        principal: Principal,
        query: UserListQuery,
    ) -> tuple[list[UserSummaryRow], int]:
        """按 SQL 层数据范围、过滤、排序和分页查询 IAM 用户。

        范围过滤通过 :func:`build_scope_filter` 生成 ``EXISTS`` 谓词，在 SQL 层执行。
        """

        filters = []
        scope_condition = build_scope_filter(principal)
        if scope_condition is not None:
            filters.append(scope_condition)
        if query.status is not None:
            filters.append(AppUser.status == query.status)
        if query.q is not None:
            pattern = _like_pattern(query.q)
            filters.append(
                or_(
                    AppUser.display_name.ilike(pattern, escape="\\"),
                    AppUser.email.ilike(pattern, escape="\\"),
                )
            )

        total = await self._session.scalar(
            select(func.count()).select_from(AppUser).where(*filters)
        )
        total_count = int(total or 0)

        column = USER_SORT_FIELDS[query.sort_field]
        order = column.desc() if query.sort_desc else column.asc()
        statement = (
            select(AppUser)
            .where(*filters)
            .order_by(order, AppUser.id.asc())
            .offset(query.page * query.size)
            .limit(query.size)
        )
        users = list((await self._session.execute(statement)).scalars().all())
        aggregations = await self._aggregate_assignments(
            [user.id for user in users]
        )

        rows: list[UserSummaryRow] = []
        for user in users:
            aggregation = aggregations.get(user.id)
            rows.append(
                UserSummaryRow(
                    id=user.id,
                    display_name=user.display_name,
                    email=user.email,
                    status=user.status,
                    roles=(
                        tuple(sorted(aggregation.roles))
                        if aggregation is not None
                        else ()
                    ),
                    org_ids=(
                        _sorted_uuids(aggregation.org_ids)
                        if aggregation is not None
                        else ()
                    ),
                    dept_ids=(
                        _sorted_uuids(aggregation.dept_ids)
                        if aggregation is not None
                        else ()
                    ),
                )
            )
        return rows, total_count

    async def user_in_scope(self, principal: Principal, user_id: UUID) -> bool:
        """以最小字段重新查询目标用户是否在调用者数据范围内。"""

        statement = select(AppUser.id).where(AppUser.id == user_id)
        scope_condition = build_scope_filter(principal)
        if scope_condition is not None:
            statement = statement.where(scope_condition)
        result = await self._session.scalar(statement)
        return result is not None

    async def _aggregate_assignments(
        self, user_ids: list[UUID]
    ) -> dict[UUID, _UserAggregation]:
        if not user_ids:
            return {}
        statement = (
            select(
                UserRole.user_id,
                UserRole.org_id,
                UserRole.dept_id,
                Role.code,
            )
            .select_from(UserRole)
            .join(Role, Role.id == UserRole.role_id)
            .outerjoin(Organization, Organization.id == UserRole.org_id)
            .outerjoin(Department, Department.id == UserRole.dept_id)
            .where(
                UserRole.user_id.in_(user_ids),
                UserRole.status == ACTIVE,
                Role.status == ACTIVE,
                or_(Organization.id.is_(None), Organization.status == ACTIVE),
                or_(Department.id.is_(None), Department.status == ACTIVE),
            )
        )
        aggregations: dict[UUID, _UserAggregation] = {}
        for user_id, org_id, dept_id, role_code in (
            await self._session.execute(statement)
        ).all():
            aggregation = aggregations.setdefault(
                user_id, _UserAggregation(roles=set(), org_ids=set(), dept_ids=set())
            )
            aggregation.roles.add(role_code)
            # 展示用归属聚合：任何启用授权携带的非空组织/部门都计入，与授权范围无关。
            if org_id is not None:
                aggregation.org_ids.add(org_id)
            if dept_id is not None:
                aggregation.dept_ids.add(dept_id)
        return aggregations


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
