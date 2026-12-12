"""认证身份映射、Principal 构建与 ``/me`` 装配。

本模块不依赖 FastAPI；业务代码只接触 :class:`Principal` 和本模块的视图对象。
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from caigou.platform.iam.auth import AuthProvider
from caigou.platform.iam.principal import Principal
from caigou.platform.iam.repository import (
    Assignment,
    IamRepository,
    UserListQuery,
)


ACTIVE = "ACTIVE"


class IamServiceError(Exception):
    """IAM 服务层错误基类。"""


class ResourceNotFoundError(IamServiceError):
    """目标对象不存在或超出调用者数据范围，响应必须统一为不可感知。

    ``out_of_scope`` 仅用于内部审计判定，绝不进入响应；对象不存在时为
    ``False``，避免把不存在误记为越权尝试。
    """

    def __init__(self, *, out_of_scope: bool = False) -> None:
        super().__init__("RESOURCE_NOT_FOUND")
        self.out_of_scope = out_of_scope


class UserNotProvisionedError(IamServiceError):
    """令牌有效，但系统内没有对应的 ``iam.app_user``。"""

    def __init__(self, subject: str) -> None:
        super().__init__("USER_NOT_PROVISIONED")
        self.subject = subject


class UserDisabledError(IamServiceError):
    """令牌有效，但用户已被停用。"""

    def __init__(self, user_id: UUID) -> None:
        super().__init__("USER_DISABLED")
        self.user_id = user_id


@dataclass(frozen=True, slots=True)
class UserView:
    id: UUID
    subject: str
    display_name: str
    email: str
    status: str


@dataclass(frozen=True, slots=True)
class OrganizationView:
    id: UUID
    code: str
    name: str


@dataclass(frozen=True, slots=True)
class DepartmentView:
    id: UUID
    code: str
    name: str


@dataclass(frozen=True, slots=True)
class RoleView:
    code: str
    name: str


@dataclass(frozen=True, slots=True)
class ScopeView:
    scope_type: str
    org_id: UUID | None
    dept_id: UUID | None


@dataclass(frozen=True, slots=True)
class MeView:
    user: UserView
    organizations: tuple[OrganizationView, ...]
    departments: tuple[DepartmentView, ...]
    roles: tuple[RoleView, ...]
    scopes: tuple[ScopeView, ...]
    allowed_actions: tuple[str, ...]


def _effective(assignments: list[Assignment]) -> list[Assignment]:
    return [assignment for assignment in assignments if assignment.is_effective]


async def authenticate(
    provider: AuthProvider,
    repository: IamRepository,
    token: str,
) -> Principal:
    """校验令牌并把外部身份映射为系统内 Principal。"""

    identity = await provider.verify(token)
    user = await repository.get_user_by_subject(identity.subject)
    if user is None:
        raise UserNotProvisionedError(identity.subject)
    if user.status != ACTIVE:
        raise UserDisabledError(user.id)

    assignments = _effective(await repository.list_assignments(user.id))
    permissions = await repository.list_permissions(
        {assignment.role_id for assignment in assignments}
    )

    org_ids: set[UUID] = set()
    dept_ids: set[UUID] = set()
    for assignment in assignments:
        if assignment.scope_type == "ORG" and assignment.org_id is not None:
            org_ids.add(assignment.org_id)
        elif assignment.scope_type == "DEPT" and assignment.dept_id is not None:
            dept_ids.add(assignment.dept_id)
        # SELF 授权即使记录 org_id/dept_id，也不加入范围集合。

    return Principal(
        user_id=user.id,
        subject=user.subject,
        display_name=user.display_name,
        email=user.email,
        status=user.status,
        org_ids=frozenset(org_ids),
        dept_ids=frozenset(dept_ids),
        roles=frozenset(assignment.role_code for assignment in assignments),
        permissions=permissions,
        scope_types=frozenset(assignment.scope_type for assignment in assignments),
    )


async def build_me(repository: IamRepository, principal: Principal) -> MeView:
    """装配 ``GET /me``；只返回启用角色和启用授权。"""

    user = await repository.get_user_by_id(principal.user_id)
    if user is None:
        raise UserNotProvisionedError(principal.subject)
    if user.status != ACTIVE:
        raise UserDisabledError(user.id)

    assignments = _effective(await repository.list_assignments(user.id))

    organizations: dict[UUID, OrganizationView] = {}
    departments: dict[UUID, DepartmentView] = {}
    roles: dict[str, RoleView] = {}
    scopes: dict[tuple[str, UUID | None, UUID | None], ScopeView] = {}

    for assignment in assignments:
        if assignment.org is not None:
            organizations.setdefault(
                assignment.org.id,
                OrganizationView(
                    id=assignment.org.id,
                    code=assignment.org.code,
                    name=assignment.org.name,
                ),
            )
        if assignment.dept is not None:
            departments.setdefault(
                assignment.dept.id,
                DepartmentView(
                    id=assignment.dept.id,
                    code=assignment.dept.code,
                    name=assignment.dept.name,
                ),
            )
        roles.setdefault(
            assignment.role_code,
            RoleView(code=assignment.role_code, name=assignment.role_name),
        )
        scopes.setdefault(
            (assignment.scope_type, assignment.org_id, assignment.dept_id),
            ScopeView(
                scope_type=assignment.scope_type,
                org_id=assignment.org_id,
                dept_id=assignment.dept_id,
            ),
        )

    return MeView(
        user=UserView(
            id=user.id,
            subject=user.subject,
            display_name=user.display_name,
            email=user.email,
            status=user.status,
        ),
        organizations=tuple(
            sorted(organizations.values(), key=lambda item: (item.code, str(item.id)))
        ),
        departments=tuple(
            sorted(departments.values(), key=lambda item: (item.code, str(item.id)))
        ),
        roles=tuple(sorted(roles.values(), key=lambda item: item.code)),
        scopes=tuple(
            sorted(
                scopes.values(),
                key=lambda item: (
                    item.scope_type,
                    str(item.org_id or ""),
                    str(item.dept_id or ""),
                ),
            )
        ),
        allowed_actions=tuple(sorted(principal.permissions)),
    )


@dataclass(frozen=True, slots=True)
class UserSummaryView:
    id: UUID
    display_name: str
    email: str
    status: str
    roles: tuple[str, ...]
    org_ids: tuple[UUID, ...]
    dept_ids: tuple[UUID, ...]


@dataclass(frozen=True, slots=True)
class PageView:
    number: int
    size: int
    total_elements: int
    total_pages: int


@dataclass(frozen=True, slots=True)
class UserPageView:
    data: tuple[UserSummaryView, ...]
    page: PageView


@dataclass(frozen=True, slots=True)
class AssignmentView:
    role_code: str
    role_name: str
    scope_type: str
    org_id: UUID | None
    org_code: str | None
    dept_id: UUID | None
    dept_code: str | None
    status: str


@dataclass(frozen=True, slots=True)
class UserDetailView:
    id: UUID
    subject: str
    display_name: str
    email: str
    status: str
    created_at: datetime
    updated_at: datetime
    assignments: tuple[AssignmentView, ...]


def _total_pages(total_elements: int, size: int) -> int:
    if total_elements <= 0 or size <= 0:
        return 0
    return (total_elements + size - 1) // size


async def list_users(
    repository: IamRepository,
    principal: Principal,
    query: UserListQuery,
) -> UserPageView:
    """按调用者数据范围查询 IAM 用户列表。"""

    rows, total = await repository.search_users(principal, query)
    return UserPageView(
        data=tuple(
            UserSummaryView(
                id=row.id,
                display_name=row.display_name,
                email=row.email,
                status=row.status,
                roles=row.roles,
                org_ids=row.org_ids,
                dept_ids=row.dept_ids,
            )
            for row in rows
        ),
        page=PageView(
            number=query.page,
            size=query.size,
            total_elements=total,
            total_pages=_total_pages(total, query.size),
        ),
    )


async def get_user_detail(
    repository: IamRepository,
    principal: Principal,
    user_id: UUID,
) -> UserDetailView:
    """返回用户详情；不存在或越范围统一抛 :class:`ResourceNotFoundError`。"""

    if not await repository.user_in_scope(principal, user_id):
        # 统一再查一次存在性：越权与对象不存在都执行相同的两次查询，
        # 避免通过耗时差异枚举对象是否存在；仅存在且越权才记为越权审计。
        exists = await repository.get_user_by_id(user_id) is not None
        raise ResourceNotFoundError(out_of_scope=exists)
    user = await repository.get_user_by_id(user_id)
    if user is None:
        raise ResourceNotFoundError(out_of_scope=False)

    assignments = _effective(await repository.list_assignments(user_id))
    assignment_views = sorted(
        (
            AssignmentView(
                role_code=assignment.role_code,
                role_name=assignment.role_name,
                scope_type=assignment.scope_type,
                org_id=assignment.org_id,
                org_code=(
                    assignment.org.code if assignment.org is not None else None
                ),
                dept_id=assignment.dept_id,
                dept_code=(
                    assignment.dept.code if assignment.dept is not None else None
                ),
                status=ACTIVE,
            )
            for assignment in assignments
        ),
        key=lambda item: (
            item.role_code,
            item.scope_type,
            str(item.org_id or ""),
            str(item.dept_id or ""),
        ),
    )

    return UserDetailView(
        id=user.id,
        subject=user.subject,
        display_name=user.display_name,
        email=user.email,
        status=user.status,
        created_at=user.created_at,
        updated_at=user.updated_at,
        assignments=tuple(assignment_views),
    )
