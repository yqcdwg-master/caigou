"""``base`` 查询与导入仓储。

所有列表过滤与组织范围谓词都在 SQL 层拼接；服务层不先取全量再过滤。
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Any, cast
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import InstrumentedAttribute

from caigou.platform.base.models import (
    Category,
    Currency,
    DeliveryLocation,
    FxRateReference,
    Supplier,
    SupplierContact,
    Uom,
)
from caigou.platform.iam.models import Department, Organization


BASE_DATA_TYPES = ("categories", "uoms", "currencies", "delivery-locations")

SORT_FIELDS: Mapping[str, Mapping[str, InstrumentedAttribute[Any]]] = {
    "categories": {
        "code": Category.code,
        "name": Category.name,
        "status": Category.status,
        "updatedAt": Category.updated_at,
    },
    "uoms": {
        "code": Uom.code,
        "name": Uom.name,
        "status": Uom.status,
        "updatedAt": Uom.updated_at,
    },
    "currencies": {
        "code": Currency.code,
        "name": Currency.name,
        "status": Currency.status,
        "updatedAt": Currency.updated_at,
    },
    "delivery-locations": {
        "code": DeliveryLocation.code,
        "name": DeliveryLocation.name,
        "status": DeliveryLocation.status,
        "updatedAt": DeliveryLocation.updated_at,
    },
}

FX_RATE_SORT_FIELDS: Mapping[str, InstrumentedAttribute[Any]] = {
    "rateDate": FxRateReference.rate_date,
    "createdAt": FxRateReference.created_at,
    "baseCurrency": FxRateReference.base_currency,
    "quoteCurrency": FxRateReference.quote_currency,
}

SUPPLIER_SORT_FIELDS: Mapping[str, InstrumentedAttribute[Any]] = {
    "name": Supplier.name,
    "code": Supplier.code,
    "externalId": Supplier.external_id,
    "status": Supplier.status,
    "syncedAt": Supplier.synced_at,
    "updatedAt": Supplier.updated_at,
}


@dataclass(frozen=True, slots=True)
class SupplierQuery:
    page: int = 0
    size: int = 20
    keyword: str | None = None
    status: str | None = None
    sort_field: str = "name"
    sort_desc: bool = False


@dataclass(frozen=True, slots=True)
class SupplierRow:
    id: UUID
    external_id: str
    code: str
    name: str
    unified_credit_code: str | None
    status: str
    synced_at: datetime
    version: int
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True, slots=True)
class ContactRow:
    id: UUID
    name: str
    email: str | None
    phone: str | None
    match_key: str
    is_primary: bool
    is_current: bool
    version: int


@dataclass(frozen=True, slots=True)
class OrganizationRef:
    id: UUID
    code: str
    name: str


@dataclass(frozen=True, slots=True)
class BaseDataRow:
    id: UUID
    code: str
    name: str
    status: str
    version: int
    created_at: datetime
    updated_at: datetime
    org_id: UUID | None = None
    org_code: str | None = None
    org_name: str | None = None
    goods_or_service: str | None = None
    precision: int | None = None
    minor_unit: int | None = None
    address: str | None = None


@dataclass(frozen=True, slots=True)
class FxRateQuery:
    page: int = 0
    size: int = 20
    base_currency: str | None = None
    quote_currency: str | None = None
    rate_date_from: date | None = None
    rate_date_to: date | None = None
    sort_field: str = "rateDate"
    sort_desc: bool = True


@dataclass(frozen=True, slots=True)
class FxRateRow:
    id: UUID
    base_currency: str
    quote_currency: str
    rate: Decimal
    rate_date: date
    source: str
    attachment_id: UUID | None
    version: int
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True, slots=True)
class BaseDataQuery:
    page: int = 0
    size: int = 20
    status: str = "ACTIVE"
    keyword: str | None = None
    sort_field: str = "code"
    sort_desc: bool = False
    org_ids: frozenset[UUID] | None = None
    goods_or_service: str | None = None


def _like_pattern(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


class BaseRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    # ------------------------------------------------------------------
    # 组织与部门
    # ------------------------------------------------------------------
    async def get_organization(self, org_id: UUID) -> OrganizationRef | None:
        organization = await self._session.get(Organization, org_id)
        if organization is None:
            return None
        return OrganizationRef(
            id=organization.id, code=organization.code, name=organization.name
        )

    async def department_org_ids(self, dept_ids: frozenset[UUID]) -> frozenset[UUID]:
        if not dept_ids:
            return frozenset()
        rows = await self._session.execute(
            select(Department.org_id).where(Department.id.in_(dept_ids))
        )
        return frozenset(rows.scalars().all())

    # ------------------------------------------------------------------
    # 供应商
    # ------------------------------------------------------------------
    async def search_suppliers(
        self, query: SupplierQuery
    ) -> tuple[list[SupplierRow], int]:
        filters = []
        if query.status is not None:
            filters.append(Supplier.status == query.status)
        if query.keyword is not None:
            pattern = _like_pattern(query.keyword)
            filters.append(
                or_(
                    Supplier.name.ilike(pattern, escape="\\"),
                    Supplier.code.ilike(pattern, escape="\\"),
                    Supplier.external_id.ilike(pattern, escape="\\"),
                    Supplier.unified_credit_code.ilike(pattern, escape="\\"),
                )
            )

        total = int(
            await self._session.scalar(
                select(func.count()).select_from(Supplier).where(*filters)
            )
            or 0
        )
        column = SUPPLIER_SORT_FIELDS[query.sort_field]
        order = column.desc() if query.sort_desc else column.asc()
        statement = (
            select(Supplier)
            .where(*filters)
            .order_by(order, Supplier.id.asc())
            .offset(query.page * query.size)
            .limit(query.size)
        )
        suppliers = (await self._session.execute(statement)).scalars().all()
        return [_supplier_row(supplier) for supplier in suppliers], total

    async def get_supplier(self, supplier_id: UUID) -> SupplierRow | None:
        supplier = await self._session.get(Supplier, supplier_id)
        return _supplier_row(supplier) if supplier is not None else None

    async def get_supplier_entity(self, supplier_id: UUID) -> Supplier | None:
        return await self._session.get(Supplier, supplier_id)

    async def list_contacts(
        self, supplier_ids: list[UUID], *, current_only: bool
    ) -> dict[UUID, list[ContactRow]]:
        if not supplier_ids:
            return {}
        statement = select(SupplierContact).where(
            SupplierContact.supplier_id.in_(supplier_ids)
        )
        if current_only:
            statement = statement.where(SupplierContact.is_current.is_(True))
        statement = statement.order_by(
            SupplierContact.supplier_id,
            SupplierContact.is_primary.desc(),
            SupplierContact.name,
            SupplierContact.id,
        )
        grouped: dict[UUID, list[ContactRow]] = {}
        for contact in (await self._session.execute(statement)).scalars().all():
            grouped.setdefault(contact.supplier_id, []).append(_contact_row(contact))
        return grouped

    async def lock_suppliers(self, external_ids: list[str]) -> dict[str, Supplier]:
        if not external_ids:
            return {}
        statement = (
            select(Supplier)
            .where(Supplier.external_id.in_(external_ids))
            .order_by(Supplier.external_id)
            .with_for_update()
        )
        rows = (await self._session.execute(statement)).scalars().all()
        return {supplier.external_id: supplier for supplier in rows}

    async def lock_supplier_contacts(
        self, supplier_ids: list[UUID]
    ) -> dict[UUID, list[SupplierContact]]:
        if not supplier_ids:
            return {}
        statement = (
            select(SupplierContact)
            .where(SupplierContact.supplier_id.in_(supplier_ids))
            .order_by(SupplierContact.supplier_id, SupplierContact.match_key)
            .with_for_update()
        )
        grouped: dict[UUID, list[SupplierContact]] = {}
        for contact in (await self._session.execute(statement)).scalars().all():
            grouped.setdefault(contact.supplier_id, []).append(contact)
        return grouped

    # ------------------------------------------------------------------
    # 基础数据
    # ------------------------------------------------------------------
    async def list_base_data(
        self, type_key: str, query: BaseDataQuery
    ) -> tuple[list[BaseDataRow], int]:
        model, org_scoped = _base_model(type_key)
        filters = []
        if query.status in {"ACTIVE", "INACTIVE"}:
            filters.append(model.status == query.status)
        if query.keyword is not None:
            pattern = _like_pattern(query.keyword)
            filters.append(
                or_(
                    model.code.ilike(pattern, escape="\\"),
                    model.name.ilike(pattern, escape="\\"),
                )
            )
        if org_scoped:
            if query.org_ids is not None:
                filters.append(model.org_id.in_(query.org_ids))
            if type_key == "categories" and query.goods_or_service is not None:
                filters.append(Category.goods_or_service == query.goods_or_service)

        total = int(
            await self._session.scalar(
                select(func.count()).select_from(model).where(*filters)
            )
            or 0
        )
        column = SORT_FIELDS[type_key][query.sort_field]
        order = column.desc() if query.sort_desc else column.asc()
        statement = (
            select(model)
            .where(*filters)
            .order_by(order, model.id.asc())
            .offset(query.page * query.size)
            .limit(query.size)
        )
        if org_scoped:
            statement = statement.join(
                Organization, Organization.id == model.org_id
            ).add_columns(Organization.code, Organization.name)
            rows = (await self._session.execute(statement)).all()
            data = [
                _base_row(
                    entity,
                    org_code=cast(str | None, org_code),
                    org_name=cast(str | None, org_name),
                )
                for entity, org_code, org_name in rows
            ]
        else:
            entities: list[Any] = list(
                (await self._session.execute(statement)).scalars().all()
            )
            data = [_base_row(entity) for entity in entities]
        return data, total

    async def get_base_data(self, type_key: str, entity_id: UUID) -> BaseDataRow | None:
        model, org_scoped = _base_model(type_key)
        if org_scoped:
            statement = (
                select(model)
                .join(Organization, Organization.id == model.org_id)
                .add_columns(Organization.code, Organization.name)
                .where(model.id == entity_id)
            )
            row = (await self._session.execute(statement)).first()
            if row is None:
                return None
            entity, org_code, org_name = row
            return _base_row(
                entity,
                org_code=cast(str | None, org_code),
                org_name=cast(str | None, org_name),
            )
        entity = await self._session.get(model, entity_id)
        return _base_row(entity) if entity is not None else None

    async def get_base_entity(self, type_key: str, entity_id: UUID) -> Any:
        model, _ = _base_model(type_key)
        return await self._session.get(model, entity_id)

    async def lock_base_entity(self, type_key: str, entity_id: UUID) -> Any:
        """以 ``SELECT ... FOR UPDATE`` 重新读取实体。

        调用方必须先完成对象级范围检查再调用本方法。在 PostgreSQL
        ``READ COMMITTED`` 下，若并发事务已先锁定并提交该行，这里的锁定读取
        会等待其结束并返回最新已提交版本，从而让版本校验发现冲突。
        """

        model, _ = _base_model(type_key)
        statement = (
            select(model)
            .where(model.id == entity_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        return await self._session.scalar(statement)

    async def get_currency_by_code(self, code: str) -> Currency | None:
        return await self._session.scalar(
            select(Currency).where(Currency.code == code)
        )

    async def base_data_code_exists(
        self, type_key: str, code: str, *, org_id: UUID | None = None
    ) -> bool:
        model, org_scoped = _base_model(type_key)
        statement = select(model.id).where(model.code == code)
        if org_scoped:
            statement = statement.where(model.org_id == org_id)
        return await self._session.scalar(statement) is not None

    # ------------------------------------------------------------------
    # 手工汇率
    # ------------------------------------------------------------------
    async def search_fx_rates(
        self, query: FxRateQuery
    ) -> tuple[list[FxRateRow], int]:
        filters = []
        if query.base_currency is not None:
            filters.append(FxRateReference.base_currency == query.base_currency)
        if query.quote_currency is not None:
            filters.append(FxRateReference.quote_currency == query.quote_currency)
        if query.rate_date_from is not None:
            filters.append(FxRateReference.rate_date >= query.rate_date_from)
        if query.rate_date_to is not None:
            filters.append(FxRateReference.rate_date <= query.rate_date_to)

        total = int(
            await self._session.scalar(
                select(func.count()).select_from(FxRateReference).where(*filters)
            )
            or 0
        )
        column = FX_RATE_SORT_FIELDS[query.sort_field]
        order = column.desc() if query.sort_desc else column.asc()
        statement = (
            select(FxRateReference)
            .where(*filters)
            .order_by(order, FxRateReference.id.asc())
            .offset(query.page * query.size)
            .limit(query.size)
        )
        rows = (await self._session.execute(statement)).scalars().all()
        return [fx_rate_row(row) for row in rows], total

    async def get_fx_rate(self, rate_id: UUID) -> FxRateReference | None:
        return await self._session.get(FxRateReference, rate_id)

    async def find_fx_rate(
        self,
        *,
        base_currency: str,
        quote_currency: str,
        rate_date: date,
        source_digest: str,
    ) -> FxRateReference | None:
        return await self._session.scalar(
            select(FxRateReference).where(
                FxRateReference.base_currency == base_currency,
                FxRateReference.quote_currency == quote_currency,
                FxRateReference.rate_date == rate_date,
                FxRateReference.source_digest == source_digest,
            )
        )


def _base_model(type_key: str) -> tuple[Any, bool]:
    if type_key == "categories":
        return Category, True
    if type_key == "uoms":
        return Uom, False
    if type_key == "currencies":
        return Currency, False
    if type_key == "delivery-locations":
        return DeliveryLocation, True
    raise ValueError(f"未知基础数据类型: {type_key!r}")


def _supplier_row(supplier: Supplier) -> SupplierRow:
    return SupplierRow(
        id=supplier.id,
        external_id=supplier.external_id,
        code=supplier.code,
        name=supplier.name,
        unified_credit_code=supplier.unified_credit_code,
        status=supplier.status,
        synced_at=supplier.synced_at,
        version=supplier.version,
        created_at=supplier.created_at,
        updated_at=supplier.updated_at,
    )


def _contact_row(contact: SupplierContact) -> ContactRow:
    return ContactRow(
        id=contact.id,
        name=contact.name,
        email=contact.email,
        phone=contact.phone,
        match_key=contact.match_key,
        is_primary=contact.is_primary,
        is_current=contact.is_current,
        version=contact.version,
    )


def fx_rate_row(row: FxRateReference) -> FxRateRow:
    return FxRateRow(
        id=row.id,
        base_currency=row.base_currency,
        quote_currency=row.quote_currency,
        rate=row.rate,
        rate_date=row.rate_date,
        source=row.source,
        attachment_id=row.attachment_id,
        version=row.version,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def _base_row(
    entity: Any, *, org_code: str | None = None, org_name: str | None = None
) -> BaseDataRow:
    return BaseDataRow(
        id=entity.id,
        code=entity.code,
        name=entity.name,
        status=entity.status,
        version=entity.version,
        created_at=entity.created_at,
        updated_at=entity.updated_at,
        org_id=getattr(entity, "org_id", None),
        org_code=org_code,
        org_name=org_name,
        goods_or_service=getattr(entity, "goods_or_service", None),
        precision=getattr(entity, "precision", None),
        minor_unit=getattr(entity, "minor_unit", None),
        address=getattr(entity, "address", None),
    )
