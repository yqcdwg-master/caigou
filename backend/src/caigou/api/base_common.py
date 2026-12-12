"""SPEC-03 API 共享：权限依赖、排序/If-Match 解析、审计与错误映射。"""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Mapping
from typing import Annotated, Any
from uuid import UUID

from fastapi import Depends, Request
from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel
from sqlalchemy.ext.asyncio import AsyncSession

from caigou.api.auth import (
    build_security_audit_event,
    get_current_principal,
    get_security_audit_sink,
    request_client_ip,
    request_trace_id,
)
from caigou.api.errors import ApiError
from caigou.db.session import get_session
from caigou.platform.base.repository import BaseDataRow, BaseRepository
from caigou.platform.base.service import (
    BaseService,
    DataScopeDeniedError,
    DuplicateCodeError,
    DuplicateRateError,
    ResourceNotFoundError,
    VersionConflictError,
)
from caigou.platform.iam.principal import Principal
from caigou.platform.iam.security_audit import (
    ACTION_ACTION_DENIED,
    ACTION_SCOPE_DENIED,
    REASON_CLIENT_SCOPE_OVERRIDE,
    REASON_MISSING_PERMISSION,
    REASON_OUT_OF_SCOPE,
    SecurityAuditSink,
    record_security_audit,
)


class CamelModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


class PageResponse(CamelModel):
    number: int
    size: int
    total_elements: int
    total_pages: int


def page_response(
    *,
    number: int,
    size: int,
    total_elements: int,
    total_pages: int,
) -> PageResponse:
    return PageResponse(
        number=number,
        size=size,
        total_elements=total_elements,
        total_pages=total_pages,
    )


def etag(version: int) -> str:
    return f'"{version}"'


def parse_if_match(request: Request) -> int:
    """解析 ``If-Match``；缺失或格式非法返回 428。"""

    raw = request.headers.get("If-Match")
    if raw is None:
        raise precondition_required()
    value = raw.strip()
    if len(value) >= 2 and value[0] == '"' and value[-1] == '"':
        value = value[1:-1].strip()
    if not value.isdigit():
        raise precondition_required()
    return int(value)


def precondition_required() -> ApiError:
    return ApiError(
        status_code=428,
        code="PRECONDITION_REQUIRED",
        title="缺少版本前置条件",
        detail="修改请求必须携带 If-Match 版本号。",
    )


def parse_sort(
    raw: str,
    *,
    allowed: Mapping[str, Any],
    default_field: str,
) -> tuple[str, bool]:
    parts = raw.split(",")
    if len(parts) > 2:
        raise invalid_sort(raw, allowed)
    field = parts[0].strip()
    direction = parts[1].strip().lower() if len(parts) == 2 else "asc"
    if not field or field not in allowed or direction not in {"asc", "desc"}:
        raise invalid_sort(raw, allowed)
    return field, direction == "desc"


def invalid_sort(raw: str, allowed: Mapping[str, Any]) -> ApiError:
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
                    + "/".join(sorted(allowed))
                    + f": {raw!r}"
                ),
            }
        ],
    )


def get_base_service(
    session: Annotated[AsyncSession, Depends(get_session)],
    request: Request,
) -> BaseService:
    return BaseService(
        session,
        BaseRepository(session),
        trace_id=request_trace_id(request),
        ip_address=request_client_ip(request),
    )


Guard = Callable[..., Awaitable[Principal]]


def action_guard(
    permission: str,
    *,
    aggregate_type: str,
    detail: str,
) -> Guard:
    """构造权限依赖；缺失动作返回 403 并写独立安全审计。"""

    async def guard(
        request: Request,
        principal: Annotated[Principal, Depends(get_current_principal)],
        sink: Annotated[SecurityAuditSink, Depends(get_security_audit_sink)],
    ) -> Principal:
        if permission not in principal.permissions:
            await record_security_audit(
                sink,
                build_security_audit_event(
                    request,
                    action=ACTION_ACTION_DENIED,
                    reason=REASON_MISSING_PERMISSION,
                    actor_id=principal.user_id,
                    aggregate_id=principal.user_id,
                    aggregate_type=aggregate_type,
                    after_json={"permission": permission},
                ),
            )
            raise ApiError(
                status_code=403,
                code="ACCESS_DENIED",
                title="缺少访问权限",
                detail=detail,
            )
        return principal

    return guard


async def record_scope_denied(
    request: Request,
    principal: Principal,
    sink: SecurityAuditSink,
    *,
    aggregate_type: str,
    aggregate_id: UUID | None = None,
    reason: str = REASON_CLIENT_SCOPE_OVERRIDE,
    after_json: dict[str, object] | None = None,
) -> None:
    await record_security_audit(
        sink,
        build_security_audit_event(
            request,
            action=ACTION_SCOPE_DENIED,
            reason=reason,
            actor_id=principal.user_id,
            aggregate_id=aggregate_id or principal.user_id,
            aggregate_type=aggregate_type,
            after_json=after_json,
        ),
    )


async def raise_resource_not_found(
    exc: ResourceNotFoundError,
    request: Request,
    principal: Principal,
    sink: SecurityAuditSink,
    *,
    aggregate_type: str,
    aggregate_id: UUID,
) -> None:
    if exc.out_of_scope:
        await record_scope_denied(
            request,
            principal,
            sink,
            aggregate_type=aggregate_type,
            aggregate_id=aggregate_id,
            reason=REASON_OUT_OF_SCOPE,
        )
    raise ApiError(
        status_code=404,
        code="RESOURCE_NOT_FOUND",
        title="资源不存在",
        detail="未找到指定资源。",
    ) from exc


def raise_data_scope_denied(exc: DataScopeDeniedError) -> ApiError:
    return ApiError(
        status_code=403,
        code="DATA_SCOPE_DENIED",
        title="数据范围不可覆盖",
        detail="请求的组织超出当前账号授权范围。",
        details={"orgId": str(exc.org_id) if exc.org_id is not None else None},
    )


def raise_duplicate_code(
    exc: DuplicateCodeError, *, aggregate_type: str
) -> ApiError:
    return ApiError(
        status_code=409,
        code="DUPLICATE_CODE",
        title="编码已存在",
        detail="同一范围内的编码必须唯一。",
        details={
            "type": exc.type_key,
            "code": exc.code,
            "orgId": str(exc.org_id) if exc.org_id is not None else None,
            "aggregateType": aggregate_type,
        },
    )


def raise_duplicate_rate(exc: DuplicateRateError) -> ApiError:
    return ApiError(
        status_code=409,
        code="DUPLICATE_RATE_REFERENCE",
        title="汇率依据已存在",
        detail="同一币种对、日期和来源的汇率已登记。",
        details={"existingId": str(exc.existing_id)},
    )


def base_data_summary(row: BaseDataRow) -> dict[str, Any]:
    return {
        "id": str(row.id),
        "orgId": str(row.org_id) if row.org_id is not None else None,
        "code": row.code,
        "name": row.name,
        "status": row.status,
        "version": row.version,
    }


def raise_version_conflict(exc: VersionConflictError) -> ApiError:
    current = exc.current
    if isinstance(current, BaseDataRow):
        return ApiError(
            status_code=409,
            code="VERSION_CONFLICT",
            title="版本冲突",
            detail="数据已被他人修改，请刷新后重试。",
            details={
                "currentVersion": current.version,
                "current": base_data_summary(current),
            },
        )
    return ApiError(
        status_code=409,
        code="VERSION_CONFLICT",
        title="版本冲突",
        detail="数据已被他人修改，请刷新后重试。",
        details={"currentVersion": current.version},
    )


__all__ = [
    "CamelModel",
    "PageResponse",
    "action_guard",
    "base_data_summary",
    "etag",
    "get_base_service",
    "invalid_sort",
    "page_response",
    "parse_if_match",
    "parse_sort",
    "precondition_required",
    "raise_data_scope_denied",
    "raise_duplicate_code",
    "raise_duplicate_rate",
    "raise_resource_not_found",
    "raise_version_conflict",
    "record_scope_denied",
]
