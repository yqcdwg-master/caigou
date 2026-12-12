"""IAM 用户受控查询 API：数据范围在 SQL 层过滤，负例统一 problem+json。"""

from __future__ import annotations

from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel

from caigou.api.auth import (
    build_security_audit_event,
    get_current_principal,
    get_iam_repository,
    get_security_audit_sink,
)
from caigou.api.errors import ApiError
from caigou.platform.iam.permissions import IAM_USER_READ
from caigou.platform.iam.principal import Principal
from caigou.platform.iam.repository import IamRepository, UserListQuery
from caigou.platform.iam.security_audit import (
    ACTION_ACTION_DENIED,
    ACTION_SCOPE_DENIED,
    REASON_CLIENT_SCOPE_OVERRIDE,
    REASON_MISSING_PERMISSION,
    REASON_OUT_OF_SCOPE,
    SecurityAuditSink,
    record_security_audit,
)
from caigou.platform.iam.service import (
    AssignmentView,
    ResourceNotFoundError,
    UserDetailView,
    UserPageView,
    UserSummaryView,
    get_user_detail,
    list_users,
)


router = APIRouter(tags=["iam"])


class CamelModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


_DEFAULT_SORT = "displayName,asc"
_SORT_DIRECTIONS = frozenset({"asc", "desc"})
_SCOPE_OVERRIDE_PARAMS = ("orgId", "deptId")


async def get_iam_user_reader(
    request: Request,
    principal: Annotated[Principal, Depends(get_current_principal)],
    sink: Annotated[SecurityAuditSink, Depends(get_security_audit_sink)],
) -> Principal:
    """要求动作权限 ``iam_user:read``；不以角色名推断权限。"""

    if IAM_USER_READ not in principal.permissions:
        await record_security_audit(
            sink,
            build_security_audit_event(
                request,
                action=ACTION_ACTION_DENIED,
                reason=REASON_MISSING_PERMISSION,
                actor_id=principal.user_id,
                aggregate_id=principal.user_id,
            ),
        )
        raise ApiError(
            status_code=403,
            code="ACCESS_DENIED",
            title="缺少访问权限",
            detail="当前账号无权访问 IAM 用户目录。",
        )
    return principal


async def reject_scope_overrides(
    request: Request,
    principal: Annotated[Principal, Depends(get_current_principal)],
    sink: Annotated[SecurityAuditSink, Depends(get_security_audit_sink)],
) -> None:
    """识别显式范围覆盖参数；出现即拒绝，即使值为空。"""

    present = [
        name for name in _SCOPE_OVERRIDE_PARAMS if name in request.query_params
    ]
    if present:
        await record_security_audit(
            sink,
            build_security_audit_event(
                request,
                action=ACTION_SCOPE_DENIED,
                reason=REASON_CLIENT_SCOPE_OVERRIDE,
                actor_id=principal.user_id,
                aggregate_id=principal.user_id,
                after_json={"params": present},
            ),
        )
        raise ApiError(
            status_code=403,
            code="DATA_SCOPE_DENIED",
            title="数据范围不可覆盖",
            detail="不允许通过请求参数指定组织或部门范围。",
            details={"params": present},
        )


def _parse_sort(raw: str) -> tuple[str, bool]:
    parts = raw.split(",")
    if len(parts) > 2:
        raise _invalid_sort(raw)
    field = parts[0].strip()
    direction = parts[1].strip().lower() if len(parts) == 2 else "asc"
    if not field:
        raise _invalid_sort(raw)
    if field not in {"displayName", "email", "status", "createdAt"}:
        raise _invalid_sort(raw)
    if direction not in _SORT_DIRECTIONS:
        raise _invalid_sort(raw)
    return field, direction == "desc"


def _invalid_sort(raw: str) -> ApiError:
    return ApiError(
        status_code=422,
        code="VALIDATION_FAILED",
        title="请求参数校验失败",
        detail="请修正标记的字段后重试。",
        field_errors=[
            {
                "field": "sort",
                "message": (
                    "排序必须为 field,asc|desc，且 field 属于 "
                    f"displayName/email/status/createdAt: {raw!r}"
                ),
            }
        ],
    )


class UserSummaryResponse(CamelModel):
    id: UUID
    display_name: str
    email: str
    status: str
    roles: list[str]
    org_ids: list[UUID]
    dept_ids: list[UUID]

    @classmethod
    def from_view(cls, view: UserSummaryView) -> UserSummaryResponse:
        return cls(
            id=view.id,
            display_name=view.display_name,
            email=view.email,
            status=view.status,
            roles=list(view.roles),
            org_ids=list(view.org_ids),
            dept_ids=list(view.dept_ids),
        )


class PageResponse(CamelModel):
    number: int
    size: int
    total_elements: int
    total_pages: int


class UserListResponse(CamelModel):
    data: list[UserSummaryResponse]
    page: PageResponse

    @classmethod
    def from_view(cls, view: UserPageView) -> UserListResponse:
        return cls(
            data=[UserSummaryResponse.from_view(item) for item in view.data],
            page=PageResponse(
                number=view.page.number,
                size=view.page.size,
                total_elements=view.page.total_elements,
                total_pages=view.page.total_pages,
            ),
        )


class AssignmentResponse(CamelModel):
    role_code: str
    role_name: str
    scope_type: str
    org_id: UUID | None
    org_code: str | None
    dept_id: UUID | None
    dept_code: str | None
    status: str

    @classmethod
    def from_view(cls, view: AssignmentView) -> AssignmentResponse:
        return cls(
            role_code=view.role_code,
            role_name=view.role_name,
            scope_type=view.scope_type,
            org_id=view.org_id,
            org_code=view.org_code,
            dept_id=view.dept_id,
            dept_code=view.dept_code,
            status=view.status,
        )


class UserDetailResponse(CamelModel):
    id: UUID
    subject: str
    display_name: str
    email: str
    status: str
    created_at: str
    updated_at: str
    assignments: list[AssignmentResponse]

    @classmethod
    def from_view(cls, view: UserDetailView) -> UserDetailResponse:
        return cls(
            id=view.id,
            subject=view.subject,
            display_name=view.display_name,
            email=view.email,
            status=view.status,
            created_at=view.created_at.isoformat(),
            updated_at=view.updated_at.isoformat(),
            assignments=[
                AssignmentResponse.from_view(item) for item in view.assignments
            ],
        )


@router.get(
    "/iam/users",
    response_model=UserListResponse,
    response_model_by_alias=True,
)
async def read_iam_users(
    principal: Annotated[Principal, Depends(get_iam_user_reader)],
    repository: Annotated[IamRepository, Depends(get_iam_repository)],
    _scope_guard: Annotated[None, Depends(reject_scope_overrides)],
    page: Annotated[int, Query(ge=0)] = 0,
    size: Annotated[int, Query(ge=1, le=100)] = 20,
    status: Annotated[Literal["ACTIVE", "DISABLED"] | None, Query()] = None,
    q: Annotated[str | None, Query(min_length=1, max_length=100)] = None,
    sort: Annotated[str, Query()] = _DEFAULT_SORT,
) -> UserListResponse:
    sort_field, sort_desc = _parse_sort(sort)
    query = UserListQuery(
        page=page,
        size=size,
        status=status,
        q=q,
        sort_field=sort_field,
        sort_desc=sort_desc,
    )
    view = await list_users(repository, principal, query)
    return UserListResponse.from_view(view)


@router.get(
    "/iam/users/{user_id}",
    response_model=UserDetailResponse,
    response_model_by_alias=True,
)
async def read_iam_user(
    user_id: UUID,
    request: Request,
    principal: Annotated[Principal, Depends(get_iam_user_reader)],
    repository: Annotated[IamRepository, Depends(get_iam_repository)],
    sink: Annotated[SecurityAuditSink, Depends(get_security_audit_sink)],
) -> UserDetailResponse:
    try:
        view = await get_user_detail(repository, principal, user_id)
    except ResourceNotFoundError as exc:
        # 仅“对象存在但越权”写审计；不存在保持静默，响应两者完全一致。
        if exc.out_of_scope:
            await record_security_audit(
                sink,
                build_security_audit_event(
                    request,
                    action=ACTION_SCOPE_DENIED,
                    reason=REASON_OUT_OF_SCOPE,
                    actor_id=principal.user_id,
                    aggregate_id=user_id,
                ),
            )
        raise ApiError(
            status_code=404,
            code="RESOURCE_NOT_FOUND",
            title="资源不存在",
            detail="未找到指定资源。",
        ) from exc
    return UserDetailResponse.from_view(view)
