"""审计查询与 CSV 导出 API。"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from caigou.api.auth import (
    get_security_audit_sink,
    request_client_ip,
    request_trace_id,
)
from caigou.api.base_common import CamelModel, action_guard
from caigou.api.errors import ApiError
from caigou.core.config import get_settings
from caigou.db.session import get_session
from caigou.platform.audit.permissions import AUDIT_EXPORT, AUDIT_READ
from caigou.platform.audit.repository import AuditRepository
from caigou.platform.audit.service import (
    AGGREGATE_AUDIT,
    AuditEventView,
    AuditQueryInput,
    AuditRequestContext,
    AuditService,
    AuditValidationError,
    ExportTooLargeError,
)
from caigou.platform.iam.principal import Principal
from caigou.platform.iam.security_audit import SecurityAuditSink


router = APIRouter(tags=["audit"])

require_audit_read = action_guard(
    AUDIT_READ,
    aggregate_type=AGGREGATE_AUDIT,
    detail="当前账号无权查询审计事件。",
)
require_audit_export = action_guard(
    AUDIT_EXPORT,
    aggregate_type=AGGREGATE_AUDIT,
    detail="当前账号无权导出审计事件。",
)


class AuditEventResponse(CamelModel):
    id: UUID
    trace_id: str
    actor_id: UUID | None
    action: str
    aggregate_type: str
    aggregate_id: UUID
    before_json: dict[str, Any] | None
    after_json: dict[str, Any] | None
    reason: str | None
    ip_address: str | None
    occurred_at: str

    @classmethod
    def from_view(cls, view: AuditEventView) -> AuditEventResponse:
        return cls(
            id=view.id,
            trace_id=view.trace_id,
            actor_id=view.actor_id,
            action=view.action,
            aggregate_type=view.aggregate_type,
            aggregate_id=view.aggregate_id,
            before_json=view.before_json,
            after_json=view.after_json,
            reason=view.reason,
            ip_address=view.ip_address,
            occurred_at=view.occurred_at.isoformat(),
        )


class AuditPageResponse(CamelModel):
    next_cursor: str | None


class AuditListResponse(CamelModel):
    data: list[AuditEventResponse]
    page: AuditPageResponse


def get_audit_service(
    session: Annotated[AsyncSession, Depends(get_session)],
    sink: Annotated[SecurityAuditSink, Depends(get_security_audit_sink)],
) -> AuditService:
    settings = get_settings()
    return AuditService(
        AuditRepository(session),
        sink,
        default_limit=settings.audit_query_default_limit,
        max_limit=settings.audit_query_max_limit,
        export_max_rows=settings.audit_export_max_rows,
    )


def _context(request: Request) -> AuditRequestContext:
    return AuditRequestContext(
        trace_id=request_trace_id(request),
        ip_address=request_client_ip(request),
        path=request.url.path,
    )


def _query_input(
    *,
    aggregate_type: str | None,
    aggregate_id: UUID | None,
    actor_id: UUID | None,
    action: str | None,
    occurred_from: datetime | None,
    occurred_to: datetime | None,
    limit: int | None,
    cursor: str | None,
) -> AuditQueryInput:
    return AuditQueryInput(
        aggregate_type=aggregate_type,
        aggregate_id=aggregate_id,
        actor_id=actor_id,
        action=action,
        occurred_from=occurred_from,
        occurred_to=occurred_to,
        limit=limit,
        cursor=cursor,
    )


@router.get(
    "/audit-events",
    response_model=AuditListResponse,
    response_model_by_alias=True,
)
async def list_audit_events(
    principal: Annotated[Principal, Depends(require_audit_read)],
    service: Annotated[AuditService, Depends(get_audit_service)],
    aggregate_type: Annotated[str | None, Query(alias="aggregateType")] = None,
    aggregate_id: Annotated[UUID | None, Query(alias="aggregateId")] = None,
    actor_id: Annotated[UUID | None, Query(alias="actorId")] = None,
    action: Annotated[str | None, Query()] = None,
    occurred_from: Annotated[datetime | None, Query(alias="occurredFrom")] = None,
    occurred_to: Annotated[datetime | None, Query(alias="occurredTo")] = None,
    limit: Annotated[int | None, Query()] = None,
    cursor: Annotated[str | None, Query()] = None,
) -> AuditListResponse:
    try:
        views, next_cursor = await service.list_events(
            _query_input(
                aggregate_type=aggregate_type,
                aggregate_id=aggregate_id,
                actor_id=actor_id,
                action=action,
                occurred_from=occurred_from,
                occurred_to=occurred_to,
                limit=limit,
                cursor=cursor,
            )
        )
    except AuditValidationError as exc:
        raise _validation_problem(exc) from exc
    return AuditListResponse(
        data=[AuditEventResponse.from_view(view) for view in views],
        page=AuditPageResponse(next_cursor=next_cursor),
    )


@router.get("/audit-events/export")
async def export_audit_events(
    request: Request,
    principal: Annotated[Principal, Depends(require_audit_export)],
    service: Annotated[AuditService, Depends(get_audit_service)],
    aggregate_type: Annotated[str | None, Query(alias="aggregateType")] = None,
    aggregate_id: Annotated[UUID | None, Query(alias="aggregateId")] = None,
    actor_id: Annotated[UUID | None, Query(alias="actorId")] = None,
    action: Annotated[str | None, Query()] = None,
    occurred_from: Annotated[datetime | None, Query(alias="occurredFrom")] = None,
    occurred_to: Annotated[datetime | None, Query(alias="occurredTo")] = None,
) -> Response:
    try:
        content, _count = await service.export_csv(
            _query_input(
                aggregate_type=aggregate_type,
                aggregate_id=aggregate_id,
                actor_id=actor_id,
                action=action,
                occurred_from=occurred_from,
                occurred_to=occurred_to,
                limit=None,
                cursor=None,
            ),
            principal,
            _context(request),
        )
    except AuditValidationError as exc:
        raise _validation_problem(exc) from exc
    except ExportTooLargeError as exc:
        raise ApiError(
            status_code=422,
            code="EXPORT_TOO_LARGE",
            title="导出记录过多",
            detail=(
                f"命中 {exc.row_count} 条，超过单次导出上限 {exc.max_rows} 条；"
                "请缩小筛选范围。"
            ),
        ) from exc
    timestamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    filename = f"audit-events-{timestamp}.csv"
    return Response(
        content=content,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": (
                "attachment; filename*=UTF-8''" + filename
            ),
            "X-Content-Type-Options": "nosniff",
        },
    )


def _validation_problem(exc: AuditValidationError) -> ApiError:
    code = "INVALID_CURSOR" if exc.field == "cursor" else "VALIDATION_FAILED"
    return ApiError(
        status_code=422,
        code=code,
        title="查询条件不合法",
        detail=exc.message,
        field_errors=[{"field": exc.field, "message": exc.message}],
    )
