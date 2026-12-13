"""供应商名单查询与导入 API。"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Body, Depends, Query, Request, Response

from caigou.api.auth import get_current_principal, get_security_audit_sink
from caigou.api.base_common import (
    CamelModel,
    PageResponse,
    action_guard,
    etag,
    get_base_service,
    page_response,
    parse_sort,
    raise_resource_not_found,
    record_scope_denied,
)
from caigou.api.errors import ApiError
from caigou.platform.base.importing import ImportValidationError
from caigou.platform.base.permissions import SUPPLIER_IMPORT, SUPPLIER_READ
from caigou.platform.base.repository import (
    SUPPLIER_SORT_FIELDS,
    SupplierQuery,
    SupplierRow,
)
from caigou.platform.base.service import (
    BaseService,
    ContactView,
    ResourceNotFoundError,
    SupplierDetailView,
)
from caigou.platform.iam.principal import Principal
from caigou.platform.iam.security_audit import (
    AGGREGATE_SUPPLIER,
    REASON_CLIENT_SCOPE_OVERRIDE,
    SecurityAuditSink,
)


router = APIRouter(tags=["suppliers"])

require_supplier_read = action_guard(
    SUPPLIER_READ,
    aggregate_type=AGGREGATE_SUPPLIER,
    detail="当前账号无权读取供应商名单。",
)
require_supplier_import = action_guard(
    SUPPLIER_IMPORT,
    aggregate_type=AGGREGATE_SUPPLIER,
    detail="当前账号无权导入供应商名单。",
)


async def reject_supplier_scope_params(
    request: Request,
    principal: Annotated[Principal, Depends(get_current_principal)],
    sink: Annotated[SecurityAuditSink, Depends(get_security_audit_sink)],
) -> None:
    """供应商全局共享，请求出现组织/部门参数即拒绝。"""

    present = [name for name in ("orgId", "deptId") if name in request.query_params]
    if not present:
        return
    await record_scope_denied(
        request,
        principal,
        sink,
        aggregate_type=AGGREGATE_SUPPLIER,
        reason=REASON_CLIENT_SCOPE_OVERRIDE,
        after_json={"params": present},
    )
    raise ApiError(
        status_code=403,
        code="DATA_SCOPE_DENIED",
        title="数据范围不可覆盖",
        detail="供应商名单全局共享，不接受组织或部门参数。",
        details={"params": present},
    )


def _iso(value: datetime) -> str:
    return value.isoformat()


class SupplierSummaryResponse(CamelModel):
    id: UUID
    external_id: str
    code: str
    name: str
    unified_credit_code: str | None
    status: str
    synced_at: str
    updated_at: str
    version: int

    @classmethod
    def from_row(cls, row: SupplierRow) -> SupplierSummaryResponse:
        return cls(
            id=row.id,
            external_id=row.external_id,
            code=row.code,
            name=row.name,
            unified_credit_code=row.unified_credit_code,
            status=row.status,
            synced_at=_iso(row.synced_at),
            updated_at=_iso(row.updated_at),
            version=row.version,
        )


class SupplierListResponse(CamelModel):
    data: list[SupplierSummaryResponse]
    page: PageResponse


class ContactResponse(CamelModel):
    id: UUID
    name: str
    email: str | None
    phone: str | None
    is_primary: bool

    @classmethod
    def from_row(cls, row: ContactView) -> ContactResponse:
        return cls(
            id=row.id,
            name=row.name,
            email=row.email,
            phone=row.phone,
            is_primary=row.is_primary,
        )


class SupplierDetailResponse(SupplierSummaryResponse):
    contacts: list[ContactResponse]
    created_at: str

    @classmethod
    def from_view(cls, view: SupplierDetailView) -> SupplierDetailResponse:
        row = view.supplier
        return cls(
            id=row.id,
            external_id=row.external_id,
            code=row.code,
            name=row.name,
            unified_credit_code=row.unified_credit_code,
            status=row.status,
            synced_at=_iso(row.synced_at),
            updated_at=_iso(row.updated_at),
            version=row.version,
            contacts=[
                ContactResponse.from_row(contact) for contact in view.contacts
            ],
            created_at=_iso(row.created_at),
        )


class ImportResponse(CamelModel):
    batch_id: UUID
    imported: int
    updated: int
    skipped_stale: int
    warnings: list[str]


@router.get(
    "/suppliers",
    response_model=SupplierListResponse,
    response_model_by_alias=True,
)
async def list_suppliers(
    principal: Annotated[Principal, Depends(require_supplier_read)],
    service: Annotated[BaseService, Depends(get_base_service)],
    _scope_guard: Annotated[None, Depends(reject_supplier_scope_params)],
    page: Annotated[int, Query(ge=0)] = 0,
    size: Annotated[int, Query(ge=1, le=100)] = 20,
    keyword: Annotated[str | None, Query(min_length=1, max_length=100)] = None,
    status: Annotated[
        Literal["ACTIVE", "INACTIVE", "BLACKLISTED"] | None, Query()
    ] = None,
    sort: Annotated[str, Query()] = "name,asc",
) -> SupplierListResponse:
    field, desc = parse_sort(sort, allowed=SUPPLIER_SORT_FIELDS, default_field="name")
    rows, page_view = await service.list_suppliers(
        principal,
        SupplierQuery(
            page=page,
            size=size,
            keyword=keyword,
            status=status,
            sort_field=field,
            sort_desc=desc,
        ),
    )
    return SupplierListResponse(
        data=[SupplierSummaryResponse.from_row(row) for row in rows],
        page=page_response(
            number=page_view.number,
            size=page_view.size,
            total_elements=page_view.total_elements,
            total_pages=page_view.total_pages,
        ),
    )


@router.get(
    "/suppliers/{supplier_id}",
    response_model=SupplierDetailResponse,
    response_model_by_alias=True,
)
async def read_supplier(
    supplier_id: UUID,
    request: Request,
    response: Response,
    principal: Annotated[Principal, Depends(require_supplier_read)],
    sink: Annotated[SecurityAuditSink, Depends(get_security_audit_sink)],
    service: Annotated[BaseService, Depends(get_base_service)],
) -> SupplierDetailResponse:
    try:
        view = await service.get_supplier(principal, supplier_id)
    except ResourceNotFoundError as exc:
        await raise_resource_not_found(
            exc,
            request,
            principal,
            sink,
            aggregate_type=AGGREGATE_SUPPLIER,
            aggregate_id=supplier_id,
        )
        raise
    response.headers["ETag"] = etag(view.supplier.version)
    return SupplierDetailResponse.from_view(view)


@router.post(
    "/suppliers/import",
    response_model=ImportResponse,
    response_model_by_alias=True,
)
async def import_suppliers(
    body: Annotated[Any, Body()],
    principal: Annotated[Principal, Depends(require_supplier_import)],
    service: Annotated[BaseService, Depends(get_base_service)],
) -> ImportResponse:
    try:
        result = await service.import_suppliers(principal, body)
    except ImportValidationError as exc:
        raise ApiError(
            status_code=422,
            code="VALIDATION_FAILED",
            title="请求参数校验失败",
            detail="供应商导入存在结构性错误，整批未写入。",
            field_errors=exc.field_errors(),
            details={"invalidRows": exc.invalid_rows()},
        ) from exc
    return ImportResponse(
        batch_id=result.batch_id,
        imported=result.imported,
        updated=result.updated,
        skipped_stale=result.skipped_stale,
        warnings=list(result.warnings),
    )
