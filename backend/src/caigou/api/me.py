"""``GET /api/v1/me``：返回当前用户、组织、部门、角色、范围与可用动作。"""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel

from caigou.api.auth import (
    build_security_audit_event,
    get_current_principal,
    get_iam_repository,
    get_security_audit_sink,
)
from caigou.api.errors import ApiError
from caigou.platform.iam.principal import Principal
from caigou.platform.iam.repository import IamRepository
from caigou.platform.iam.security_audit import (
    ACTION_USER_DISABLED,
    ACTION_USER_NOT_PROVISIONED,
    NIL_UUID,
    REASON_USER_DISABLED,
    REASON_USER_NOT_PROVISIONED,
    SecurityAuditSink,
    record_security_audit,
)
from caigou.platform.iam.service import (
    DepartmentView,
    MeView,
    OrganizationView,
    RoleView,
    ScopeView,
    UserDisabledError,
    UserNotProvisionedError,
    UserView,
    build_me,
)


router = APIRouter(tags=["me"])


class CamelModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


class MeUserResponse(CamelModel):
    id: UUID
    subject: str
    display_name: str
    email: str
    status: str

    @classmethod
    def from_view(cls, view: UserView) -> MeUserResponse:
        return cls(
            id=view.id,
            subject=view.subject,
            display_name=view.display_name,
            email=view.email,
            status=view.status,
        )


class OrganizationResponse(CamelModel):
    id: UUID
    code: str
    name: str

    @classmethod
    def from_view(cls, view: OrganizationView) -> OrganizationResponse:
        return cls(id=view.id, code=view.code, name=view.name)


class DepartmentResponse(CamelModel):
    id: UUID
    code: str
    name: str

    @classmethod
    def from_view(cls, view: DepartmentView) -> DepartmentResponse:
        return cls(id=view.id, code=view.code, name=view.name)


class RoleResponse(CamelModel):
    code: str
    name: str

    @classmethod
    def from_view(cls, view: RoleView) -> RoleResponse:
        return cls(code=view.code, name=view.name)


class ScopeResponse(CamelModel):
    type: str
    org_id: UUID | None
    dept_id: UUID | None

    @classmethod
    def from_view(cls, view: ScopeView) -> ScopeResponse:
        return cls(
            type=view.scope_type,
            org_id=view.org_id,
            dept_id=view.dept_id,
        )


class MeResponse(CamelModel):
    user: MeUserResponse
    organizations: list[OrganizationResponse]
    departments: list[DepartmentResponse]
    roles: list[RoleResponse]
    scopes: list[ScopeResponse]
    allowed_actions: list[str]

    @classmethod
    def from_view(cls, view: MeView) -> MeResponse:
        return cls(
            user=MeUserResponse.from_view(view.user),
            organizations=[
                OrganizationResponse.from_view(item) for item in view.organizations
            ],
            departments=[
                DepartmentResponse.from_view(item) for item in view.departments
            ],
            roles=[RoleResponse.from_view(item) for item in view.roles],
            scopes=[ScopeResponse.from_view(item) for item in view.scopes],
            allowed_actions=list(view.allowed_actions),
        )


@router.get("/me", response_model=MeResponse, response_model_by_alias=True)
async def read_me(
    request: Request,
    principal: Annotated[Principal, Depends(get_current_principal)],
    repository: Annotated[IamRepository, Depends(get_iam_repository)],
    sink: Annotated[SecurityAuditSink, Depends(get_security_audit_sink)],
) -> MeResponse:
    try:
        view = await build_me(repository, principal)
    except UserDisabledError as exc:
        await record_security_audit(
            sink,
            build_security_audit_event(
                request,
                action=ACTION_USER_DISABLED,
                reason=REASON_USER_DISABLED,
                actor_id=exc.user_id,
                aggregate_id=exc.user_id,
            ),
        )
        raise ApiError(
            status_code=403,
            code="USER_DISABLED",
            title="用户已停用",
            detail="当前账号不可用，请联系管理员。",
        ) from exc
    except UserNotProvisionedError as exc:
        await record_security_audit(
            sink,
            build_security_audit_event(
                request,
                action=ACTION_USER_NOT_PROVISIONED,
                reason=REASON_USER_NOT_PROVISIONED,
                actor_id=NIL_UUID,
                aggregate_id=NIL_UUID,
            ),
        )
        raise ApiError(
            status_code=403,
            code="USER_NOT_PROVISIONED",
            title="用户未开通",
            detail="当前账号尚未开通系统访问权限，请联系管理员。",
        ) from exc
    return MeResponse.from_view(view)
