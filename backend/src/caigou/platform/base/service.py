"""基础数据与供应商应用服务：用例、数据范围、事务与业务审计。

业务审计与业务写入使用同一事务；拒绝访问审计由 API 层使用独立短事务写入。
"""

from __future__ import annotations

import hashlib
import uuid
from contextlib import nullcontext
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any, cast
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from caigou.platform.base.importing import (
    ImportPayload,
    ImportSupplier,
    import_warnings,
    validate_import_payload,
)
from caigou.platform.base.models import (
    Category,
    Currency,
    DeliveryLocation,
    FxRateReference,
    Supplier,
    SupplierContact,
    Uom,
)
from caigou.platform.base.repository import (
    BaseDataQuery,
    BaseDataRow,
    BaseRepository,
    FxRateQuery,
    FxRateRow,
    SupplierQuery,
    SupplierRow,
    fx_rate_row,
)
from caigou.platform.base.values import (
    BASE_DATA_STATUS_VALUES,
    GOODS_OR_SERVICE_VALUES,
    SUPPLIER_STATUS_VALUES,
    ValueValidationError,
    format_rate,
    normalize_contact_match_key,
    parse_decimal_string,
    source_digest,
    validate_currency_code,
)
from caigou.platform.iam.principal import Principal
from caigou.platform.iam.security_audit import AuditEvent


ALL_AUDIT = "ALL_AUDIT"

ACTION_SUPPLIER_IMPORTED = "SUPPLIER_IMPORTED"
ACTION_SUPPLIER_CREATED = "SUPPLIER_CREATED"
ACTION_SUPPLIER_UPDATED = "SUPPLIER_UPDATED"
ACTION_SUPPLIER_STATUS_CHANGED = "SUPPLIER_STATUS_CHANGED"
AGGREGATE_SUPPLIER_IMPORT = "SUPPLIER_IMPORT"
AGGREGATE_SUPPLIER = "SUPPLIER"

ACTION_BASE_DATA_CREATED = "BASE_DATA_CREATED"
ACTION_BASE_DATA_UPDATED = "BASE_DATA_UPDATED"
ACTION_BASE_DATA_STATUS_CHANGED = "BASE_DATA_STATUS_CHANGED"
ACTION_FX_RATE_REGISTERED = "FX_RATE_REGISTERED"

BASE_DATA_AGGREGATE_TYPES = {
    "categories": "CATEGORY",
    "uoms": "UOM",
    "currencies": "CURRENCY",
    "delivery-locations": "DELIVERY_LOCATION",
}

ORG_SCOPED_TYPES = frozenset({"categories", "delivery-locations"})


class BaseServiceError(Exception):
    """基础数据服务错误基类。"""


class ResourceNotFoundError(BaseServiceError):
    def __init__(self, *, out_of_scope: bool = False) -> None:
        super().__init__("RESOURCE_NOT_FOUND")
        self.out_of_scope = out_of_scope


class VersionConflictError(BaseServiceError):
    def __init__(self, current: BaseDataRow | FxRateRow) -> None:
        super().__init__("VERSION_CONFLICT")
        self.current = current


class DuplicateCodeError(BaseServiceError):
    def __init__(self, type_key: str, code: str, org_id: UUID | None) -> None:
        super().__init__("DUPLICATE_CODE")
        self.type_key = type_key
        self.code = code
        self.org_id = org_id


class DataScopeDeniedError(BaseServiceError):
    def __init__(self, *, org_id: UUID | None = None) -> None:
        super().__init__("DATA_SCOPE_DENIED")
        self.org_id = org_id


class ValidationFailure(BaseServiceError):
    def __init__(
        self,
        field_errors: list[dict[str, str]],
        *,
        detail: str = "请修正标记的字段后重试。",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__("VALIDATION_FAILED")
        self.field_errors = field_errors
        self.detail = detail
        self.details = details


class DuplicateRateError(BaseServiceError):
    def __init__(self, existing_id: UUID) -> None:
        super().__init__("DUPLICATE_RATE_REFERENCE")
        self.existing_id = existing_id


@dataclass(frozen=True, slots=True)
class ContactView:
    id: UUID
    name: str
    email: str | None
    phone: str | None
    is_primary: bool


@dataclass(frozen=True, slots=True)
class SupplierDetailView:
    supplier: SupplierRow
    contacts: tuple[ContactView, ...]


@dataclass(frozen=True, slots=True)
class ImportResult:
    batch_id: UUID
    imported: int
    updated: int
    skipped_stale: int
    warnings: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class PageView:
    number: int
    size: int
    total_elements: int
    total_pages: int


def total_pages(total_elements: int, size: int) -> int:
    if total_elements <= 0 or size <= 0:
        return 0
    return (total_elements + size - 1) // size


def _now() -> datetime:
    return datetime.now(UTC)


def _audit(
    session: AsyncSession,
    *,
    trace_id: str,
    actor_id: UUID | None,
    action: str,
    aggregate_type: str,
    aggregate_id: UUID,
    after_json: dict[str, Any] | None = None,
    before_json: dict[str, Any] | None = None,
    ip_address: str | None = None,
) -> None:
    session.add(
        AuditEvent(
            id=uuid.uuid4(),
            trace_id=trace_id,
            actor_id=actor_id,
            action=action,
            aggregate_type=aggregate_type,
            aggregate_id=aggregate_id,
            before_json=before_json,
            after_json=after_json,
            ip_address=ip_address,
        )
    )


class BaseService:
    def __init__(
        self,
        session: AsyncSession,
        repository: BaseRepository,
        *,
        trace_id: str = "",
        ip_address: str | None = None,
    ) -> None:
        self._session = session
        self._repo = repository
        self._trace_id = trace_id
        self._ip_address = ip_address

    # ------------------------------------------------------------------
    # 数据范围
    # ------------------------------------------------------------------
    async def _authorized_org_ids(self, principal: Principal) -> frozenset[UUID]:
        org_ids = set(principal.org_ids)
        org_ids.update(await self._repo.department_org_ids(principal.dept_ids))
        return frozenset(org_ids)

    async def _read_org_ids(self, principal: Principal) -> frozenset[UUID] | None:
        if ALL_AUDIT in principal.scope_types:
            return None
        return await self._authorized_org_ids(principal)

    async def _require_write_org(self, principal: Principal, org_id: UUID) -> None:
        allowed = await self._authorized_org_ids(principal)
        if org_id not in allowed:
            raise DataScopeDeniedError(org_id=org_id)

    # ------------------------------------------------------------------
    # 供应商
    # ------------------------------------------------------------------
    async def list_suppliers(
        self, principal: Principal, query: SupplierQuery
    ) -> tuple[list[SupplierRow], PageView]:
        del principal  # 供应商全局共享，权限已在 API 层校验
        rows, total = await self._repo.search_suppliers(query)
        return rows, PageView(
            number=query.page,
            size=query.size,
            total_elements=total,
            total_pages=total_pages(total, query.size),
        )

    async def get_supplier(
        self, principal: Principal, supplier_id: UUID
    ) -> SupplierDetailView:
        del principal
        supplier = await self._repo.get_supplier(supplier_id)
        if supplier is None:
            raise ResourceNotFoundError(out_of_scope=False)
        contacts = await self._repo.list_contacts([supplier_id], current_only=True)
        return SupplierDetailView(
            supplier=supplier,
            contacts=tuple(
                ContactView(
                    id=contact.id,
                    name=contact.name,
                    email=contact.email,
                    phone=contact.phone,
                    is_primary=contact.is_primary,
                )
                for contact in contacts.get(supplier_id, [])
            ),
        )

    async def import_suppliers(
        self, principal: Principal, body: Any
    ) -> ImportResult:
        # 结构校验必须在任何数据库写入之前完成。
        payload = validate_import_payload(body)
        batch_id = uuid.uuid4()
        warnings = list(import_warnings(payload.suppliers))
        imported = 0
        updated = 0
        skipped = 0

        # 认证依赖可能已在同一会话上开启事务；此时复用该事务并在末尾提交，
        # 避免 AsyncSession.begin() 因事务已存在而报错，同时保证导入整体原子性。
        already_in_transaction = self._session.in_transaction()
        transaction = (
            nullcontext() if already_in_transaction else self._session.begin()
        )
        async with transaction:
            existing = await self._repo.lock_suppliers(
                [supplier.external_id for supplier in payload.suppliers]
            )
            processed: list[tuple[ImportSupplier, UUID]] = []

            for target in sorted(payload.suppliers, key=lambda item: item.external_id):
                entity = existing.get(target.external_id)
                if entity is not None and payload.synced_at < entity.synced_at:
                    skipped += 1
                    warnings.append(
                        f"第 {target.index + 1} 行（{target.external_id}）："
                        "快照早于库存同步时间，已跳过"
                    )
                    continue

                if entity is None:
                    supplier_id = await self._insert_supplier(target, payload, principal)
                    if supplier_id is None:
                        entity = await self._lock_single_supplier(target.external_id)
                        if entity is None:  # pragma: no cover - 并发异常保护
                            raise BaseServiceError("供应商并发写入后无法读取")
                        self._apply_supplier_update(entity, target, payload, principal)
                        updated += 1
                        supplier_id = entity.id
                    else:
                        imported += 1
                        _audit(
                            self._session,
                            trace_id=self._trace_id,
                            actor_id=principal.user_id,
                            action=ACTION_SUPPLIER_CREATED,
                            aggregate_type=AGGREGATE_SUPPLIER,
                            aggregate_id=supplier_id,
                            after_json={
                                "externalId": target.external_id,
                                "code": target.code,
                                "name": target.name,
                                "status": target.status,
                            },
                            ip_address=self._ip_address,
                        )
                else:
                    previous_status = entity.status
                    changed = self._apply_supplier_update(
                        entity, target, payload, principal
                    )
                    supplier_id = entity.id
                    updated += 1
                    if previous_status != target.status:
                        action = ACTION_SUPPLIER_STATUS_CHANGED
                        after: dict[str, Any] = {
                            "beforeStatus": previous_status,
                            "afterStatus": target.status,
                            "syncedAt": payload.synced_at.isoformat(),
                        }
                    else:
                        action = ACTION_SUPPLIER_UPDATED
                        after = {"changedFields": changed or ["syncedAt"]}
                    _audit(
                        self._session,
                        trace_id=self._trace_id,
                        actor_id=principal.user_id,
                        action=action,
                        aggregate_type=AGGREGATE_SUPPLIER,
                        aggregate_id=supplier_id,
                        after_json=after,
                        ip_address=self._ip_address,
                    )

                processed.append((target, supplier_id))

            await self._sync_contacts(processed)
            digest = hashlib.sha256(
                "\n".join(
                    sorted(supplier.external_id for supplier in payload.suppliers)
                ).encode("utf-8")
            ).hexdigest()
            _audit(
                self._session,
                trace_id=self._trace_id,
                actor_id=principal.user_id,
                action=ACTION_SUPPLIER_IMPORTED,
                aggregate_type=AGGREGATE_SUPPLIER_IMPORT,
                aggregate_id=batch_id,
                after_json={
                    "batchId": str(batch_id),
                    "imported": imported,
                    "updated": updated,
                    "skippedStale": skipped,
                    "supplierCount": len(payload.suppliers),
                    "syncedAt": payload.synced_at.isoformat(),
                    "externalIdsSha256": digest,
                },
                ip_address=self._ip_address,
            )

        if already_in_transaction:
            await self._session.commit()

        return ImportResult(
            batch_id=batch_id,
            imported=imported,
            updated=updated,
            skipped_stale=skipped,
            warnings=tuple(warnings),
        )

    async def _insert_supplier(
        self,
        target: ImportSupplier,
        payload: ImportPayload,
        principal: Principal,
    ) -> UUID | None:
        statement = (
            pg_insert(Supplier)
            .values(
                id=uuid.uuid4(),
                external_id=target.external_id,
                code=target.code,
                name=target.name,
                unified_credit_code=target.unified_credit_code,
                status=target.status,
                synced_at=payload.synced_at,
                version=1,
                created_by=principal.user_id,
                updated_by=principal.user_id,
            )
            .on_conflict_do_nothing(index_elements=[Supplier.external_id])
            .returning(Supplier.id)
        )
        return cast(UUID | None, await self._session.scalar(statement))

    async def _lock_single_supplier(self, external_id: str) -> Supplier | None:
        return await self._session.scalar(
            select(Supplier)
            .where(Supplier.external_id == external_id)
            .with_for_update()
        )

    def _apply_supplier_update(
        self,
        entity: Supplier,
        target: ImportSupplier,
        payload: ImportPayload,
        principal: Principal,
    ) -> list[str]:
        changed: list[str] = []
        for field in ("code", "name", "status", "unified_credit_code"):
            incoming = getattr(target, field)
            if getattr(entity, field) != incoming:
                setattr(entity, field, incoming)
                changed.append(_camel(field))
        entity.synced_at = payload.synced_at
        entity.version += 1
        entity.updated_at = _now()
        entity.updated_by = principal.user_id
        return changed

    async def _sync_contacts(
        self, processed: list[tuple[ImportSupplier, UUID]]
    ) -> None:
        if not processed:
            return
        supplier_ids = [supplier_id for _, supplier_id in processed]
        existing = await self._repo.lock_supplier_contacts(supplier_ids)
        for target, supplier_id in processed:
            rows = {row.match_key: row for row in existing.get(supplier_id, [])}
            incoming_keys = {contact.match_key for contact in target.contacts}

            # 先清除主联系人标记并停用本批未出现的联系人，避免部分唯一索引冲突。
            for existing_row in rows.values():
                if existing_row.is_primary:
                    existing_row.is_primary = False
                if (
                    existing_row.match_key not in incoming_keys
                    and existing_row.is_current
                ):
                    existing_row.is_current = False
            await self._session.flush()

            for contact in target.contacts:
                contact_row = rows.get(contact.match_key)
                if contact_row is None:
                    self._session.add(
                        SupplierContact(
                            id=uuid.uuid4(),
                            supplier_id=supplier_id,
                            name=contact.name,
                            email=contact.email,
                            phone=contact.phone,
                            match_key=contact.match_key,
                            is_primary=contact.is_primary,
                            is_current=True,
                            version=1,
                        )
                    )
                    continue
                changed = False
                for field, value in (
                    ("name", contact.name),
                    ("email", contact.email),
                    ("phone", contact.phone),
                ):
                    if getattr(contact_row, field) != value:
                        setattr(contact_row, field, value)
                        changed = True
                if not contact_row.is_current:
                    contact_row.is_current = True
                    changed = True
                if contact_row.is_primary != contact.is_primary:
                    contact_row.is_primary = contact.is_primary
                    changed = True
                if changed:
                    contact_row.version += 1
            await self._session.flush()

    # ------------------------------------------------------------------
    # 基础数据
    # ------------------------------------------------------------------
    async def list_base_data(
        self,
        principal: Principal,
        type_key: str,
        query: BaseDataQuery,
        org_id: UUID | None,
    ) -> tuple[list[BaseDataRow], PageView]:
        if type_key not in ORG_SCOPED_TYPES and org_id is not None:
            raise ValidationFailure(
                [
                    {
                        "field": "orgId",
                        "code": "UNSUPPORTED_PARAMETER",
                        "message": f"{type_key} 不支持组织范围参数",
                    }
                ]
            )
        if type_key in ORG_SCOPED_TYPES:
            allowed = await self._read_org_ids(principal)
            if org_id is not None:
                if allowed is not None and org_id not in allowed:
                    raise DataScopeDeniedError(org_id=org_id)
                scoped: frozenset[UUID] | None = frozenset({org_id})
            else:
                scoped = allowed
            query = _with_org_ids(query, scoped)
        rows, total = await self._repo.list_base_data(type_key, query)
        return rows, PageView(
            number=query.page,
            size=query.size,
            total_elements=total,
            total_pages=total_pages(total, query.size),
        )

    async def get_base_data(
        self, principal: Principal, type_key: str, entity_id: UUID
    ) -> BaseDataRow:
        row = await self._repo.get_base_data(type_key, entity_id)
        if row is None:
            raise ResourceNotFoundError(out_of_scope=False)
        await self._check_object_read_scope(principal, type_key, row)
        return row

    async def _check_object_read_scope(
        self, principal: Principal, type_key: str, row: BaseDataRow
    ) -> None:
        if type_key not in ORG_SCOPED_TYPES:
            return
        allowed = await self._read_org_ids(principal)
        if allowed is not None and row.org_id not in allowed:
            raise ResourceNotFoundError(out_of_scope=True)

    async def create_base_data(
        self, principal: Principal, type_key: str, body: Any
    ) -> BaseDataRow:
        fields = _validate_base_data_fields(type_key, body, creating=True)
        org_id = fields.pop("org_id", None)
        if type_key in ORG_SCOPED_TYPES:
            if org_id is None:
                raise ValidationFailure(
                    [
                        {
                            "field": "orgId",
                            "code": "REQUIRED",
                            "message": "orgId 不能为空",
                        }
                    ]
                )
            await self._require_write_org(principal, org_id)
            if await self._repo.get_organization(org_id) is None:
                raise ValidationFailure(
                    [
                        {
                            "field": "orgId",
                            "code": "NOT_FOUND",
                            "message": "组织不存在",
                        }
                    ]
                )

        code = fields["code"]
        if await self._repo.base_data_code_exists(
            type_key, code, org_id=org_id if type_key in ORG_SCOPED_TYPES else None
        ):
            raise DuplicateCodeError(type_key, code, org_id)

        entity = _new_base_entity(type_key, fields, org_id, principal)
        self._session.add(entity)
        try:
            await self._session.flush()
        except IntegrityError as exc:
            await self._session.rollback()
            raise DuplicateCodeError(type_key, code, org_id) from exc

        _audit(
            self._session,
            trace_id=self._trace_id,
            actor_id=principal.user_id,
            action=ACTION_BASE_DATA_CREATED,
            aggregate_type=BASE_DATA_AGGREGATE_TYPES[type_key],
            aggregate_id=entity.id,
            after_json=_audit_payload(type_key, entity),
            ip_address=self._ip_address,
        )
        await self._session.commit()
        return await self._base_row_after_write(type_key, entity.id)

    async def update_base_data(
        self,
        principal: Principal,
        type_key: str,
        entity_id: UUID,
        body: Any,
        expected_version: int,
    ) -> BaseDataRow:
        entity = await self._repo.get_base_entity(type_key, entity_id)
        if entity is None:
            raise ResourceNotFoundError(out_of_scope=False)
        if type_key in ORG_SCOPED_TYPES:
            allowed = await self._authorized_org_ids(principal)
            if entity.org_id not in allowed:
                raise ResourceNotFoundError(out_of_scope=True)

        # 组织范围检查通过后再锁定行，避免越权请求持有写锁；锁定读取会在
        # READ COMMITTED 下等待先提交者并重新读取其最新版本，使版本校验可靠。
        entity = await self._repo.lock_base_entity(type_key, entity_id)
        if entity is None:  # pragma: no cover - 本期无删除操作
            raise ResourceNotFoundError(out_of_scope=False)
        if entity.version != expected_version:
            current = await self._base_row_after_write(type_key, entity_id)
            raise VersionConflictError(current)

        fields = _validate_base_data_fields(type_key, body, creating=False)
        before = _audit_payload(type_key, entity)
        changed: list[str] = []
        for field, value in fields.items():
            attribute = field
            if field == "goods_or_service":
                attribute = "goods_or_service"
            if getattr(entity, attribute) != value:
                setattr(entity, attribute, value)
                changed.append(_camel(field))
        if not changed:
            raise ValidationFailure(
                [
                    {
                        "field": "body",
                        "code": "NO_CHANGES",
                        "message": "没有可更新的字段",
                    }
                ]
            )

        entity.version += 1
        entity.updated_at = _now()
        entity.updated_by = principal.user_id
        _audit(
            self._session,
            trace_id=self._trace_id,
            actor_id=principal.user_id,
            action=ACTION_BASE_DATA_UPDATED,
            aggregate_type=BASE_DATA_AGGREGATE_TYPES[type_key],
            aggregate_id=entity.id,
            before_json=before,
            after_json={
                "changedFields": changed,
                **_audit_payload(type_key, entity),
            },
            ip_address=self._ip_address,
        )
        await self._session.commit()
        return await self._base_row_after_write(type_key, entity.id)

    async def change_base_data_status(
        self,
        principal: Principal,
        type_key: str,
        entity_id: UUID,
        action: str,
        expected_version: int,
    ) -> BaseDataRow:
        entity = await self._repo.get_base_entity(type_key, entity_id)
        if entity is None:
            raise ResourceNotFoundError(out_of_scope=False)
        if type_key in ORG_SCOPED_TYPES:
            allowed = await self._authorized_org_ids(principal)
            if entity.org_id not in allowed:
                raise ResourceNotFoundError(out_of_scope=True)

        # 与编辑相同：先通过对象级范围检查，再锁定行并校验最新版本。
        entity = await self._repo.lock_base_entity(type_key, entity_id)
        if entity is None:  # pragma: no cover - 本期无删除操作
            raise ResourceNotFoundError(out_of_scope=False)
        if entity.version != expected_version:
            current = await self._base_row_after_write(type_key, entity_id)
            raise VersionConflictError(current)

        target_status = "ACTIVE" if action == "activate" else "INACTIVE"
        before_status = entity.status
        entity.status = target_status
        entity.version += 1
        entity.updated_at = _now()
        entity.updated_by = principal.user_id
        _audit(
            self._session,
            trace_id=self._trace_id,
            actor_id=principal.user_id,
            action=ACTION_BASE_DATA_STATUS_CHANGED,
            aggregate_type=BASE_DATA_AGGREGATE_TYPES[type_key],
            aggregate_id=entity.id,
            before_json={"status": before_status},
            after_json={"beforeStatus": before_status, "afterStatus": target_status},
            ip_address=self._ip_address,
        )
        await self._session.commit()
        return await self._base_row_after_write(type_key, entity.id)

    async def _base_row_after_write(
        self, type_key: str, entity_id: UUID
    ) -> BaseDataRow:
        row = await self._repo.get_base_data(type_key, entity_id)
        if row is None:  # pragma: no cover - 写入后必然可读
            raise ResourceNotFoundError()
        return row

    # ------------------------------------------------------------------
    # 手工汇率
    # ------------------------------------------------------------------
    async def list_fx_rates(
        self, principal: Principal, query: FxRateQuery
    ) -> tuple[list[FxRateRow], PageView]:
        del principal
        rows, total = await self._repo.search_fx_rates(query)
        return rows, PageView(
            number=query.page,
            size=query.size,
            total_elements=total,
            total_pages=total_pages(total, query.size),
        )

    async def get_fx_rate(self, principal: Principal, rate_id: UUID) -> FxRateRow:
        del principal
        rate = await self._repo.get_fx_rate(rate_id)
        if rate is None:
            raise ResourceNotFoundError(out_of_scope=False)
        return fx_rate_row(rate)

    async def register_fx_rate(
        self, principal: Principal, body: Any
    ) -> FxRateRow:
        fields = _validate_fx_rate_fields(body)
        base_currency = fields["base_currency"]
        quote_currency = fields["quote_currency"]
        for currency_code, field_name in (
            (base_currency, "baseCurrency"),
            (quote_currency, "quoteCurrency"),
        ):
            currency = await self._repo.get_currency_by_code(currency_code)
            if currency is None or currency.status != "ACTIVE":
                raise ValidationFailure(
                    [
                        {
                            "field": field_name,
                            "code": "INVALID_CURRENCY",
                            "message": "币种必须存在且处于启用状态",
                        }
                    ]
                )

        existing = await self._repo.find_fx_rate(
            base_currency=base_currency,
            quote_currency=quote_currency,
            rate_date=fields["rate_date"],
            source_digest=fields["source_digest"],
        )
        if existing is not None:
            raise DuplicateRateError(existing.id)

        entity = FxRateReference(
            id=uuid.uuid4(),
            base_currency=base_currency,
            quote_currency=quote_currency,
            rate=fields["rate"],
            rate_date=fields["rate_date"],
            source=fields["source"],
            source_digest=fields["source_digest"],
            attachment_id=None,
            version=1,
            created_by=principal.user_id,
            updated_by=principal.user_id,
        )
        self._session.add(entity)
        try:
            await self._session.flush()
        except IntegrityError as exc:
            await self._session.rollback()
            # 并发注册时回滚后重新查询，尽量返回真实的已存在记录 ID。
            conflict = await self._repo.find_fx_rate(
                base_currency=base_currency,
                quote_currency=quote_currency,
                rate_date=fields["rate_date"],
                source_digest=fields["source_digest"],
            )
            raise DuplicateRateError(
                conflict.id if conflict is not None else uuid.uuid4()
            ) from exc

        _audit(
            self._session,
            trace_id=self._trace_id,
            actor_id=principal.user_id,
            action=ACTION_FX_RATE_REGISTERED,
            aggregate_type="FX_RATE_REFERENCE",
            aggregate_id=entity.id,
            after_json={
                "baseCurrency": base_currency,
                "quoteCurrency": quote_currency,
                "rate": format_rate(fields["rate"]),
                "rateDate": fields["rate_date"].isoformat(),
                "source": fields["source"],
            },
            ip_address=self._ip_address,
        )
        await self._session.commit()
        return fx_rate_row(entity)


def _camel(name: str) -> str:
    parts = name.split("_")
    return parts[0] + "".join(part.title() for part in parts[1:])


def _with_org_ids(
    query: BaseDataQuery, org_ids: frozenset[UUID] | None
) -> BaseDataQuery:
    return BaseDataQuery(
        page=query.page,
        size=query.size,
        status=query.status,
        keyword=query.keyword,
        sort_field=query.sort_field,
        sort_desc=query.sort_desc,
        org_ids=org_ids,
        goods_or_service=query.goods_or_service,
    )


def _field_error(field: str, code: str, message: str) -> dict[str, str]:
    return {"field": field, "code": code, "message": message}


def _require_text(
    body: dict[str, Any],
    field: str,
    *,
    max_length: int,
    errors: list[dict[str, str]],
) -> str | None:
    value = body.get(field)
    if value is None:
        errors.append(_field_error(field, "REQUIRED", "不能为空"))
        return None
    if not isinstance(value, str):
        errors.append(_field_error(field, "INVALID_TYPE", "必须是字符串"))
        return None
    text = value.strip()
    if not text:
        errors.append(_field_error(field, "REQUIRED", "不能为空"))
        return None
    if len(text) > max_length:
        errors.append(
            _field_error(field, "TOO_LONG", f"长度不能超过 {max_length}")
        )
        return None
    return text


def _optional_int(
    body: dict[str, Any],
    field: str,
    *,
    minimum: int,
    maximum: int,
    errors: list[dict[str, str]],
) -> int | None:
    value = body.get(field)
    if value is None:
        errors.append(_field_error(field, "REQUIRED", "不能为空"))
        return None
    if isinstance(value, bool) or not isinstance(value, int):
        errors.append(_field_error(field, "INVALID_TYPE", "必须是整数"))
        return None
    if not minimum <= value <= maximum:
        errors.append(
            _field_error(
                field, "OUT_OF_RANGE", f"必须在 {minimum} 到 {maximum} 之间"
            )
        )
        return None
    return int(value)


def _validate_base_data_fields(
    type_key: str, body: Any, *, creating: bool
) -> dict[str, Any]:
    if not isinstance(body, dict):
        raise ValidationFailure(
            [_field_error("body", "INVALID_TYPE", "请求体必须是 JSON 对象")]
        )
    errors: list[dict[str, str]] = []
    fields: dict[str, Any] = {}

    if type_key in ORG_SCOPED_TYPES:
        raw_org = body.get("orgId")
        if raw_org is not None:
            try:
                fields["org_id"] = UUID(str(raw_org))
            except ValueError:
                errors.append(_field_error("orgId", "INVALID_UUID", "orgId 非法"))
        elif creating:
            errors.append(_field_error("orgId", "REQUIRED", "orgId 不能为空"))

    if creating:
        code = _require_text(body, "code", max_length=_code_max(type_key), errors=errors)
        if code is not None:
            fields["code"] = code
    else:
        body.pop("code", None)
        body.pop("orgId", None)

    name = _require_text(body, "name", max_length=_name_max(type_key), errors=errors)
    if name is not None:
        fields["name"] = name

    if type_key == "categories":
        value = body.get("goodsOrService")
        if value is None and creating:
            errors.append(
                _field_error("goodsOrService", "REQUIRED", "不能为空")
            )
        elif value is not None:
            if not isinstance(value, str) or value not in GOODS_OR_SERVICE_VALUES:
                errors.append(
                    _field_error(
                        "goodsOrService",
                        "INVALID_ENUM",
                        "goodsOrService 必须是 GOODS 或 SERVICE",
                    )
                )
            else:
                fields["goods_or_service"] = value
    elif type_key == "uoms":
        precision = _optional_int(
            body, "precision", minimum=0, maximum=6, errors=errors
        )
        if precision is not None:
            fields["precision"] = precision
    elif type_key == "currencies":
        raw_code = body.get("code")
        if creating:
            if raw_code is None:
                errors.append(_field_error("code", "REQUIRED", "不能为空"))
            else:
                try:
                    fields["code"] = validate_currency_code(str(raw_code))
                except ValueValidationError as exc:
                    errors.append(
                        _field_error("code", "INVALID_CODE", str(exc))
                    )
        minor_unit = _optional_int(
            body, "minorUnit", minimum=0, maximum=4, errors=errors
        )
        if minor_unit is not None:
            fields["minor_unit"] = minor_unit
    elif type_key == "delivery-locations":
        address = _require_text(
            body, "address", max_length=500, errors=errors
        )
        if address is not None:
            fields["address"] = address
    else:  # pragma: no cover - API 层已限制
        raise ValidationFailure(
            [_field_error("type", "INVALID_TYPE", "未知基础数据类型")]
        )

    if errors:
        raise ValidationFailure(errors)
    return fields


def _code_max(type_key: str) -> int:
    return 32 if type_key == "uoms" else 64


def _name_max(type_key: str) -> int:
    return 200 if type_key in {"categories", "delivery-locations"} else 100


def _new_base_entity(
    type_key: str,
    fields: dict[str, Any],
    org_id: UUID | None,
    principal: Principal,
) -> Any:
    common = {
        "id": uuid.uuid4(),
        "code": fields["code"],
        "name": fields["name"],
        "status": "ACTIVE",
        "version": 1,
        "created_by": principal.user_id,
        "updated_by": principal.user_id,
    }
    if type_key == "categories":
        return Category(
            **common,
            org_id=org_id,
            goods_or_service=fields["goods_or_service"],
        )
    if type_key == "uoms":
        return Uom(**common, precision=fields["precision"])
    if type_key == "currencies":
        return Currency(**common, minor_unit=fields["minor_unit"])
    return DeliveryLocation(**common, org_id=org_id, address=fields["address"])


def _audit_payload(type_key: str, entity: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "code": entity.code,
        "name": entity.name,
        "status": entity.status,
        "orgId": str(entity.org_id) if getattr(entity, "org_id", None) else None,
    }
    if type_key == "categories":
        payload["goodsOrService"] = entity.goods_or_service
    elif type_key == "uoms":
        payload["precision"] = entity.precision
    elif type_key == "currencies":
        payload["minorUnit"] = entity.minor_unit
    elif type_key == "delivery-locations":
        payload["address"] = entity.address
    return payload


def _validate_fx_rate_fields(body: Any) -> dict[str, Any]:
    if not isinstance(body, dict):
        raise ValidationFailure(
            [_field_error("body", "INVALID_TYPE", "请求体必须是 JSON 对象")]
        )
    if "attachmentId" in body:
        raise ValidationFailure(
            [
                _field_error(
                    "attachmentId",
                    "ATTACHMENT_NOT_SUPPORTED",
                    "本期不支持汇率依据附件",
                )
            ]
        )

    errors: list[dict[str, str]] = []
    base_currency = body.get("baseCurrency")
    quote_currency = body.get("quoteCurrency")
    validated_currencies: dict[str, str] = {}
    for raw, field in (
        (base_currency, "baseCurrency"),
        (quote_currency, "quoteCurrency"),
    ):
        if not isinstance(raw, str) or not raw.strip():
            errors.append(_field_error(field, "REQUIRED", "不能为空"))
            continue
        try:
            validated_currencies[field] = validate_currency_code(
                raw, field=field
            )
        except ValueValidationError as exc:
            errors.append(_field_error(field, "INVALID_CODE", str(exc)))
    if (
        "baseCurrency" in validated_currencies
        and "quoteCurrency" in validated_currencies
        and validated_currencies["baseCurrency"]
        == validated_currencies["quoteCurrency"]
    ):
        errors.append(
            _field_error(
                "quoteCurrency",
                "SAME_CURRENCY",
                "基准币种与报价币种不能相同",
            )
        )

    raw_rate = body.get("rate")
    rate: Decimal | None = None
    if not isinstance(raw_rate, str):
        errors.append(_field_error("rate", "INVALID_TYPE", "rate 必须是字符串"))
    else:
        try:
            rate = parse_decimal_string(raw_rate)
        except ValueValidationError as exc:
            errors.append(_field_error("rate", "INVALID_RATE", str(exc)))

    raw_date = body.get("rateDate")
    rate_date: date | None = None
    if not isinstance(raw_date, str) or not raw_date.strip():
        errors.append(_field_error("rateDate", "REQUIRED", "不能为空"))
    else:
        try:
            rate_date = date.fromisoformat(raw_date.strip())
        except ValueError:
            errors.append(
                _field_error("rateDate", "INVALID_DATE", "必须是 YYYY-MM-DD")
            )

    source = _require_text(body, "source", max_length=500, errors=errors)

    if errors:
        raise ValidationFailure(errors)
    assert rate is not None and rate_date is not None and source is not None
    return {
        "base_currency": validated_currencies["baseCurrency"],
        "quote_currency": validated_currencies["quoteCurrency"],
        "rate": rate,
        "rate_date": rate_date,
        "source": source,
        "source_digest": source_digest(source),
    }


def supplier_status_valid(value: str) -> bool:
    return value in SUPPLIER_STATUS_VALUES


def base_data_status_valid(value: str) -> bool:
    return value in BASE_DATA_STATUS_VALUES


def contact_match_key(name: str, email: str | None) -> str:
    return normalize_contact_match_key(name, email)
