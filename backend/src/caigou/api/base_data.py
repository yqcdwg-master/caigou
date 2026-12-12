"""采购类别、计量单位、币种与交付地点的统一查询/维护 API。"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Body, Depends, Query, Request, Response

from caigou.api.auth import get_security_audit_sink
from caigou.api.base_common import (
    CamelModel,
    PageResponse,
    action_guard,
    etag,
    get_base_service,
    page_response,
    parse_if_match,
    parse_sort,
    raise_data_scope_denied,
    raise_duplicate_code,
    raise_resource_not_found,
    raise_version_conflict,
    record_scope_denied,
)
from caigou.api.errors import ApiError
from caigou.platform.base.permissions import BASE_DATA_MANAGE, BASE_DATA_READ
from caigou.platform.base.repository import (
    SORT_FIELDS,
    BaseDataQuery,
    BaseDataRow,
)
from caigou.platform.base.service import (
    BASE_DATA_AGGREGATE_TYPES,
    BaseService,
    DataScopeDeniedError,
    DuplicateCodeError,
    ResourceNotFoundError,
    ValidationFailure,
    VersionConflictError,
)
from caigou.platform.iam.principal import Principal
from caigou.platform.iam.security_audit import (
    AGGREGATE_BASE_DATA,
    REASON_CLIENT_SCOPE_OVERRIDE,
    SecurityAuditSink,
)


router = APIRouter(tags=["base-data"])

BaseDataType = Literal["categories", "uoms", "currencies", "delivery-locations"]

require_base_data_read = action_guard(
    BASE_DATA_READ,
    aggregate_type=AGGREGATE_BASE_DATA,
    detail="当前账号无权读取基础数据。",
)
require_base_data_manage = action_guard(
    BASE_DATA_MANAGE,
    aggregate_type=AGGREGATE_BASE_DATA,
    detail="当前账号无权维护基础数据。",
)


def _iso(value: datetime) -> str:
    return value.isoformat()


class BaseDataResponse(CamelModel):
    id: UUID
    org_id: UUID | None = None
    org_code: str | None = None
    org_name: str | None = None
    code: str
    name: str
    goods_or_service: str | None = None
    precision: int | None = None
    minor_unit: int | None = None
    address: str | None = None
    status: str
    version: int
    created_at: str
    updated_at: str

    @classmethod
    def from_row(cls, row: BaseDataRow) -> BaseDataResponse:
        return cls(
            id=row.id,
            org_id=row.org_id,
            org_code=row.org_code,
            org_name=row.org_name,
            code=row.code,
            name=row.name,
            goods_or_service=row.goods_or_service,
            precision=row.precision,
            minor_unit=row.minor_unit,
            address=row.address,
            status=row.status,
            version=row.version,
            created_at=_iso(row.created_at),
            updated_at=_iso(row.updated_at),
        )


class BaseDataListResponse(CamelModel):
    data: list[BaseDataResponse]
    page: PageResponse


async def _handle_scope_denied(
    exc: DataScopeDeniedError,
    request: Request,
    principal: Principal,
    sink: SecurityAuditSink,
) -> None:
    await record_scope_denied(
        request,
        principal,
        sink,
        aggregate_type=AGGREGATE_BASE_DATA,
        reason=REASON_CLIENT_SCOPE_OVERRIDE,
        after_json={
            "orgId": str(exc.org_id) if exc.org_id is not None else None
        },
    )
    raise raise_data_scope_denied(exc)


def _validation_error(exc: ValidationFailure) -> ApiError:
    return ApiError(
        status_code=422,
        code="VALIDATION_FAILED",
        title="请求参数校验失败",
        detail=exc.detail,
        field_errors=exc.field_errors,
        details=exc.details,
    )


@router.get(
    "/base-data/{type}",
    response_model=BaseDataListResponse,
    response_model_by_alias=True,
    response_model_exclude_none=True,
)
async def list_base_data(
    type: BaseDataType,
    request: Request,
    principal: Annotated[Principal, Depends(require_base_data_read)],
    sink: Annotated[SecurityAuditSink, Depends(get_security_audit_sink)],
    service: Annotated[BaseService, Depends(get_base_service)],
    page: Annotated[int, Query(ge=0)] = 0,
    size: Annotated[int, Query(ge=1, le=100)] = 20,
    status: Annotated[Literal["ACTIVE", "INACTIVE", "ALL"], Query()] = "ACTIVE",
    keyword: Annotated[str | None, Query(min_length=1, max_length=100)] = None,
    sort: Annotated[str, Query()] = "code,asc",
    org_id: Annotated[UUID | None, Query(alias="orgId")] = None,
    goods_or_service: Annotated[
        Literal["GOODS", "SERVICE"] | None, Query(alias="goodsOrService")
    ] = None,
) -> BaseDataListResponse:
    if goods_or_service is not None and type != "categories":
        raise ApiError(
            status_code=422,
            code="VALIDATION_FAILED",
            title="请求参数校验失败",
            detail="请修正标记的字段后重试。",
            field_errors=[
                {
                    "field": "goodsOrService",
                    "message": "只有 categories 支持 goodsOrService 参数",
                }
            ],
        )
    field, desc = parse_sort(sort, allowed=SORT_FIELDS[type], default_field="code")
    try:
        rows, page_view = await service.list_base_data(
            principal,
            type,
            BaseDataQuery(
                page=page,
                size=size,
                status=status,
                keyword=keyword,
                sort_field=field,
                sort_desc=desc,
                goods_or_service=goods_or_service,
            ),
            org_id,
        )
    except DataScopeDeniedError as exc:
        await _handle_scope_denied(exc, request, principal, sink)
        raise
    except ValidationFailure as exc:
        raise _validation_error(exc) from exc
    return BaseDataListResponse(
        data=[BaseDataResponse.from_row(row) for row in rows],
        page=page_response(
            number=page_view.number,
            size=page_view.size,
            total_elements=page_view.total_elements,
            total_pages=page_view.total_pages,
        ),
    )


@router.get(
    "/base-data/{type}/{entity_id}",
    response_model=BaseDataResponse,
    response_model_by_alias=True,
    response_model_exclude_none=True,
)
async def read_base_data(
    type: BaseDataType,
    entity_id: UUID,
    request: Request,
    response: Response,
    principal: Annotated[Principal, Depends(require_base_data_read)],
    sink: Annotated[SecurityAuditSink, Depends(get_security_audit_sink)],
    service: Annotated[BaseService, Depends(get_base_service)],
) -> BaseDataResponse:
    try:
        row = await service.get_base_data(principal, type, entity_id)
    except ResourceNotFoundError as exc:
        await raise_resource_not_found(
            exc,
            request,
            principal,
            sink,
            aggregate_type=BASE_DATA_AGGREGATE_TYPES[type],
            aggregate_id=entity_id,
        )
        raise
    response.headers["ETag"] = etag(row.version)
    return BaseDataResponse.from_row(row)


@router.post(
    "/base-data/{type}",
    status_code=201,
    response_model=BaseDataResponse,
    response_model_by_alias=True,
    response_model_exclude_none=True,
)
async def create_base_data(
    type: BaseDataType,
    body: Annotated[Any, Body()],
    request: Request,
    response: Response,
    principal: Annotated[Principal, Depends(require_base_data_manage)],
    sink: Annotated[SecurityAuditSink, Depends(get_security_audit_sink)],
    service: Annotated[BaseService, Depends(get_base_service)],
) -> BaseDataResponse:
    try:
        row = await service.create_base_data(principal, type, body)
    except DataScopeDeniedError as exc:
        await _handle_scope_denied(exc, request, principal, sink)
        raise
    except DuplicateCodeError as exc:
        raise raise_duplicate_code(
            exc, aggregate_type=BASE_DATA_AGGREGATE_TYPES[type]
        ) from exc
    except ValidationFailure as exc:
        raise _validation_error(exc) from exc
    response.headers["ETag"] = etag(row.version)
    response.headers["Location"] = f"/api/v1/base-data/{type}/{row.id}"
    return BaseDataResponse.from_row(row)


@router.put(
    "/base-data/{type}/{entity_id}",
    response_model=BaseDataResponse,
    response_model_by_alias=True,
    response_model_exclude_none=True,
)
async def update_base_data(
    type: BaseDataType,
    entity_id: UUID,
    body: Annotated[Any, Body()],
    request: Request,
    response: Response,
    principal: Annotated[Principal, Depends(require_base_data_manage)],
    sink: Annotated[SecurityAuditSink, Depends(get_security_audit_sink)],
    service: Annotated[BaseService, Depends(get_base_service)],
) -> BaseDataResponse:
    expected_version = parse_if_match(request)
    try:
        row = await service.update_base_data(
            principal, type, entity_id, body, expected_version
        )
    except ResourceNotFoundError as exc:
        await raise_resource_not_found(
            exc,
            request,
            principal,
            sink,
            aggregate_type=BASE_DATA_AGGREGATE_TYPES[type],
            aggregate_id=entity_id,
        )
        raise
    except VersionConflictError as exc:
        raise raise_version_conflict(exc) from exc
    except ValidationFailure as exc:
        raise _validation_error(exc) from exc
    response.headers["ETag"] = etag(row.version)
    return BaseDataResponse.from_row(row)


@router.post(
    "/base-data/{type}/{entity_id}/actions/{action}",
    response_model=BaseDataResponse,
    response_model_by_alias=True,
    response_model_exclude_none=True,
)
async def change_base_data_status(
    type: BaseDataType,
    entity_id: UUID,
    action: Literal["activate", "deactivate"],
    request: Request,
    response: Response,
    principal: Annotated[Principal, Depends(require_base_data_manage)],
    sink: Annotated[SecurityAuditSink, Depends(get_security_audit_sink)],
    service: Annotated[BaseService, Depends(get_base_service)],
) -> BaseDataResponse:
    expected_version = parse_if_match(request)
    try:
        row = await service.change_base_data_status(
            principal, type, entity_id, action, expected_version
        )
    except ResourceNotFoundError as exc:
        await raise_resource_not_found(
            exc,
            request,
            principal,
            sink,
            aggregate_type=BASE_DATA_AGGREGATE_TYPES[type],
            aggregate_id=entity_id,
        )
        raise
    except VersionConflictError as exc:
        raise raise_version_conflict(exc) from exc
    response.headers["ETag"] = etag(row.version)
    return BaseDataResponse.from_row(row)
