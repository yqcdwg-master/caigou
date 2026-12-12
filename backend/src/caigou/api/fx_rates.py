"""手工汇率依据查询与登记 API。"""

from __future__ import annotations

from datetime import date, datetime
from typing import Annotated, Any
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
    parse_sort,
    raise_duplicate_rate,
    raise_resource_not_found,
)
from caigou.api.errors import ApiError
from caigou.platform.base.permissions import FX_RATE_READ, FX_RATE_REGISTER
from caigou.platform.base.repository import FX_RATE_SORT_FIELDS, FxRateQuery, FxRateRow
from caigou.platform.base.service import (
    BaseService,
    DuplicateRateError,
    ResourceNotFoundError,
    ValidationFailure,
)
from caigou.platform.base.values import ValueValidationError, format_rate, validate_currency_code
from caigou.platform.iam.principal import Principal
from caigou.platform.iam.security_audit import (
    AGGREGATE_FX_RATE_REFERENCE,
    SecurityAuditSink,
)


router = APIRouter(tags=["fx-rates"])

require_fx_rate_read = action_guard(
    FX_RATE_READ,
    aggregate_type=AGGREGATE_FX_RATE_REFERENCE,
    detail="当前账号无权查询汇率依据。",
)
require_fx_rate_register = action_guard(
    FX_RATE_REGISTER,
    aggregate_type=AGGREGATE_FX_RATE_REFERENCE,
    detail="当前账号无权登记汇率依据。",
)


def _iso(value: datetime) -> str:
    return value.isoformat()


class FxRateResponse(CamelModel):
    id: UUID
    base_currency: str
    quote_currency: str
    rate: str
    rate_date: str
    source: str
    attachment_id: UUID | None
    version: int
    created_at: str

    @classmethod
    def from_row(cls, row: FxRateRow) -> FxRateResponse:
        return cls(
            id=row.id,
            base_currency=row.base_currency,
            quote_currency=row.quote_currency,
            rate=format_rate(row.rate),
            rate_date=row.rate_date.isoformat(),
            source=row.source,
            attachment_id=None,
            version=row.version,
            created_at=_iso(row.created_at),
        )


class FxRateListResponse(CamelModel):
    data: list[FxRateResponse]
    page: PageResponse


def _validation_error(exc: ValidationFailure) -> ApiError:
    return ApiError(
        status_code=422,
        code="VALIDATION_FAILED",
        title="请求参数校验失败",
        detail=exc.detail,
        field_errors=exc.field_errors,
        details=exc.details,
    )


def _currency_param(raw: str | None, field: str) -> str | None:
    if raw is None:
        return None
    try:
        return validate_currency_code(raw, field=field)
    except ValueValidationError as exc:
        raise ApiError(
            status_code=422,
            code="VALIDATION_FAILED",
            title="请求参数校验失败",
            detail="请修正标记的字段后重试。",
            field_errors=[{"field": field, "message": str(exc)}],
        ) from exc


@router.get(
    "/fx-rates",
    response_model=FxRateListResponse,
    response_model_by_alias=True,
)
async def list_fx_rates(
    principal: Annotated[Principal, Depends(require_fx_rate_read)],
    service: Annotated[BaseService, Depends(get_base_service)],
    page: Annotated[int, Query(ge=0)] = 0,
    size: Annotated[int, Query(ge=1, le=100)] = 20,
    base_currency: Annotated[str | None, Query(alias="baseCurrency")] = None,
    quote_currency: Annotated[str | None, Query(alias="quoteCurrency")] = None,
    rate_date_from: Annotated[date | None, Query(alias="rateDateFrom")] = None,
    rate_date_to: Annotated[date | None, Query(alias="rateDateTo")] = None,
    sort: Annotated[str, Query()] = "rateDate,desc",
) -> FxRateListResponse:
    field, desc = parse_sort(
        sort, allowed=FX_RATE_SORT_FIELDS, default_field="rateDate"
    )
    rows, page_view = await service.list_fx_rates(
        principal,
        FxRateQuery(
            page=page,
            size=size,
            base_currency=_currency_param(base_currency, "baseCurrency"),
            quote_currency=_currency_param(quote_currency, "quoteCurrency"),
            rate_date_from=rate_date_from,
            rate_date_to=rate_date_to,
            sort_field=field,
            sort_desc=desc,
        ),
    )
    return FxRateListResponse(
        data=[FxRateResponse.from_row(row) for row in rows],
        page=page_response(
            number=page_view.number,
            size=page_view.size,
            total_elements=page_view.total_elements,
            total_pages=page_view.total_pages,
        ),
    )


@router.get(
    "/fx-rates/{rate_id}",
    response_model=FxRateResponse,
    response_model_by_alias=True,
)
async def read_fx_rate(
    rate_id: UUID,
    request: Request,
    response: Response,
    principal: Annotated[Principal, Depends(require_fx_rate_read)],
    sink: Annotated[SecurityAuditSink, Depends(get_security_audit_sink)],
    service: Annotated[BaseService, Depends(get_base_service)],
) -> FxRateResponse:
    try:
        row = await service.get_fx_rate(principal, rate_id)
    except ResourceNotFoundError as exc:
        await raise_resource_not_found(
            exc,
            request,
            principal,
            sink,
            aggregate_type=AGGREGATE_FX_RATE_REFERENCE,
            aggregate_id=rate_id,
        )
        raise
    response.headers["ETag"] = etag(row.version)
    return FxRateResponse.from_row(row)


@router.post(
    "/fx-rates",
    status_code=201,
    response_model=FxRateResponse,
    response_model_by_alias=True,
)
async def register_fx_rate(
    body: Annotated[Any, Body()],
    principal: Annotated[Principal, Depends(require_fx_rate_register)],
    service: Annotated[BaseService, Depends(get_base_service)],
) -> FxRateResponse:
    try:
        row = await service.register_fx_rate(principal, body)
    except ValidationFailure as exc:
        raise _validation_error(exc) from exc
    except DuplicateRateError as exc:
        raise raise_duplicate_rate(exc) from exc
    return FxRateResponse.from_row(row)
