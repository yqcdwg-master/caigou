"""供应商导入：纯内存结构校验、逐行错误与批次数据对象。

校验在写事务之前完成；任何结构性错误都返回整批 422 且零写入。
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from caigou.platform.base.values import (
    EMAIL_PATTERN,
    PHONE_PATTERN,
    SUPPLIER_STATUS_VALUES,
    normalize_contact_match_key,
)


MAX_SUPPLIERS = 1000
MAX_CONTACTS = 20
MAX_EXTERNAL_ID = 128
MAX_CODE = 64
MAX_NAME = 200
MAX_CREDIT_CODE = 64
MAX_EMAIL = 320
MAX_PHONE = 50
MAX_SOURCE_ROWS = 10_000


@dataclass(frozen=True, slots=True)
class ImportContact:
    name: str
    email: str | None
    phone: str | None
    is_primary: bool
    match_key: str


@dataclass(frozen=True, slots=True)
class ImportSupplier:
    index: int
    external_id: str
    code: str
    name: str
    status: str
    unified_credit_code: str | None
    contacts: tuple[ImportContact, ...]


@dataclass(frozen=True, slots=True)
class ImportPayload:
    synced_at: datetime
    suppliers: tuple[ImportSupplier, ...]


@dataclass(frozen=True, slots=True)
class RowError:
    field: str
    code: str
    message: str


class ImportValidationError(Exception):
    """整批结构校验失败；携带字段错误与逐行错误。"""

    def __init__(self, errors: list[RowError]) -> None:
        super().__init__("IMPORT_VALIDATION_FAILED")
        self.errors = tuple(errors)

    def field_errors(self) -> list[dict[str, str]]:
        return [
            {"field": error.field, "code": error.code, "message": error.message}
            for error in self.errors
        ]

    def invalid_rows(self) -> list[dict[str, Any]]:
        grouped: dict[int, dict[str, Any]] = {}
        for error in self.errors:
            index = _row_index(error.field)
            if index is None:
                continue
            row = grouped.setdefault(
                index,
                {
                    "index": index,
                    "externalId": _row_external_id(error.field, self._raw),
                    "errors": [],
                },
            )
            row["errors"].append(
                {
                    "field": error.field.removeprefix(f"suppliers[{index}]."),
                    "code": error.code,
                    "message": error.message,
                }
            )
        return [grouped[index] for index in sorted(grouped)]

    _raw: tuple[dict[str, Any], ...] = ()

    def with_raw(self, raw: list[dict[str, Any]]) -> ImportValidationError:
        self._raw = tuple(raw)
        return self


def _row_index(field: str) -> int | None:
    if not field.startswith("suppliers["):
        return None
    remainder = field[len("suppliers[") :]
    end = remainder.find("]")
    if end <= 0:
        return None
    try:
        return int(remainder[:end])
    except ValueError:
        return None


def _row_external_id(field: str, raw: tuple[dict[str, Any], ...]) -> str | None:
    index = _row_index(field)
    if index is None or index >= len(raw):
        return None
    value = raw[index].get("externalId")
    return value if isinstance(value, str) and value.strip() else None


def _error(
    errors: list[RowError], field: str, code: str, message: str
) -> None:
    errors.append(RowError(field=field, code=code, message=message))


def _text(
    value: Any,
    *,
    errors: list[RowError],
    field: str,
    required: bool,
    max_length: int,
) -> str | None:
    if value is None:
        if required:
            _error(errors, field, "REQUIRED", "不能为空")
        return None
    if not isinstance(value, str):
        _error(errors, field, "INVALID_TYPE", "必须是字符串")
        return None
    text = value.strip()
    if not text:
        if required:
            _error(errors, field, "REQUIRED", "不能为空")
        return None
    if len(text) > max_length:
        _error(errors, field, "TOO_LONG", f"长度不能超过 {max_length}")
        return None
    return text


def validate_import_payload(body: Any) -> ImportPayload:
    """校验导入请求体；收集所有可定位到行的错误后一次性抛出。"""

    errors: list[RowError] = []
    if not isinstance(body, dict):
        _error(errors, "body", "INVALID_TYPE", "请求体必须是 JSON 对象")
        raise ImportValidationError(errors)

    raw_synced_at = body.get("syncedAt")
    synced_at: datetime | None = None
    if raw_synced_at is None:
        _error(errors, "syncedAt", "REQUIRED", "syncedAt 不能为空")
    elif not isinstance(raw_synced_at, str):
        _error(errors, "syncedAt", "INVALID_TYPE", "syncedAt 必须是 ISO 8601 字符串")
    else:
        try:
            parsed = datetime.fromisoformat(raw_synced_at.strip())
        except ValueError:
            _error(errors, "syncedAt", "INVALID_DATETIME", "syncedAt 不是合法的时间")
        else:
            if parsed.tzinfo is None:
                _error(
                    errors,
                    "syncedAt",
                    "INVALID_DATETIME",
                    "syncedAt 必须包含时区",
                )
            else:
                synced_at = parsed

    raw_suppliers = body.get("suppliers")
    if raw_suppliers is None:
        _error(errors, "suppliers", "REQUIRED", "suppliers 不能为空")
        raise ImportValidationError(errors).with_raw([])
    if not isinstance(raw_suppliers, list):
        _error(errors, "suppliers", "INVALID_TYPE", "suppliers 必须是数组")
        raise ImportValidationError(errors).with_raw([])
    if not 1 <= len(raw_suppliers) <= MAX_SUPPLIERS:
        _error(
            errors,
            "suppliers",
            "INVALID_SIZE",
            f"suppliers 数量必须在 1 到 {MAX_SUPPLIERS} 之间",
        )
        raise ImportValidationError(errors).with_raw(
            [item if isinstance(item, dict) else {} for item in raw_suppliers]
        )

    raw_dicts = [item if isinstance(item, dict) else {} for item in raw_suppliers]
    seen_external_ids: dict[str, int] = {}
    suppliers: list[ImportSupplier] = []

    for index, raw in enumerate(raw_suppliers):
        prefix = f"suppliers[{index}]"
        if not isinstance(raw, dict):
            _error(errors, prefix, "INVALID_TYPE", "每个供应商必须是 JSON 对象")
            continue
        row_errors: list[RowError] = []

        external_id = _text(
            raw.get("externalId"),
            errors=row_errors,
            field=f"{prefix}.externalId",
            required=True,
            max_length=MAX_EXTERNAL_ID,
        )
        code = _text(
            raw.get("code"),
            errors=row_errors,
            field=f"{prefix}.code",
            required=True,
            max_length=MAX_CODE,
        )
        name = _text(
            raw.get("name"),
            errors=row_errors,
            field=f"{prefix}.name",
            required=True,
            max_length=MAX_NAME,
        )
        credit_code = _text(
            raw.get("unifiedCreditCode"),
            errors=row_errors,
            field=f"{prefix}.unifiedCreditCode",
            required=False,
            max_length=MAX_CREDIT_CODE,
        )

        status = raw.get("status")
        if not isinstance(status, str) or status.strip() not in SUPPLIER_STATUS_VALUES:
            _error(
                row_errors,
                f"{prefix}.status",
                "INVALID_ENUM",
                "status 必须是 ACTIVE、INACTIVE 或 BLACKLISTED",
            )
            status_value = None
        else:
            status_value = status.strip()

        if external_id is not None:
            if external_id in seen_external_ids:
                _error(
                    row_errors,
                    f"{prefix}.externalId",
                    "DUPLICATE_EXTERNAL_ID",
                    "同一批次内 externalId 不能重复",
                )
            else:
                seen_external_ids[external_id] = index

        contacts = _validate_contacts(raw.get("contacts"), prefix, row_errors)
        errors.extend(row_errors)

        if (
            external_id is not None
            and code is not None
            and name is not None
            and status_value is not None
        ):
            suppliers.append(
                ImportSupplier(
                    index=index,
                    external_id=external_id,
                    code=code,
                    name=name,
                    status=status_value,
                    unified_credit_code=credit_code,
                    contacts=contacts,
                )
            )

    if errors:
        raise ImportValidationError(errors).with_raw(raw_dicts)

    assert synced_at is not None
    return ImportPayload(synced_at=synced_at, suppliers=tuple(suppliers))


def _validate_contacts(
    raw_contacts: Any, prefix: str, errors: list[RowError]
) -> tuple[ImportContact, ...]:
    if raw_contacts is None:
        return ()
    if not isinstance(raw_contacts, list):
        _error(errors, f"{prefix}.contacts", "INVALID_TYPE", "contacts 必须是数组")
        return ()
    if len(raw_contacts) > MAX_CONTACTS:
        _error(
            errors,
            f"{prefix}.contacts",
            "TOO_MANY",
            f"每个供应商最多 {MAX_CONTACTS} 个联系人",
        )
        return ()

    contacts: list[ImportContact] = []
    seen_keys: dict[str, int] = {}
    primary_indexes: list[int] = []

    for contact_index, raw in enumerate(raw_contacts):
        contact_prefix = f"{prefix}.contacts[{contact_index}]"
        if not isinstance(raw, dict):
            _error(errors, contact_prefix, "INVALID_TYPE", "联系人必须是 JSON 对象")
            continue

        contact_name = _text(
            raw.get("name"),
            errors=errors,
            field=f"{contact_prefix}.name",
            required=True,
            max_length=MAX_NAME,
        )
        email = _text(
            raw.get("email"),
            errors=errors,
            field=f"{contact_prefix}.email",
            required=False,
            max_length=MAX_EMAIL,
        )
        if email is not None and EMAIL_PATTERN.fullmatch(email) is None:
            _error(
                errors,
                f"{contact_prefix}.email",
                "INVALID_EMAIL",
                "email 不是合法的邮箱地址",
            )
            email = None
        phone = _text(
            raw.get("phone"),
            errors=errors,
            field=f"{contact_prefix}.phone",
            required=False,
            max_length=MAX_PHONE,
        )
        if phone is not None and PHONE_PATTERN.fullmatch(phone) is None:
            _error(
                errors,
                f"{contact_prefix}.phone",
                "INVALID_PHONE",
                "phone 只能包含数字、空格、+、-、(、)",
            )
            phone = None

        raw_primary = raw.get("isPrimary", False)
        if not isinstance(raw_primary, bool):
            _error(
                errors,
                f"{contact_prefix}.isPrimary",
                "INVALID_TYPE",
                "isPrimary 必须是布尔值",
            )
            is_primary = False
        else:
            is_primary = raw_primary
        if is_primary:
            primary_indexes.append(contact_index)

        if contact_name is None:
            continue
        match_key = normalize_contact_match_key(contact_name, email)
        if match_key in seen_keys:
            _error(
                errors,
                f"{contact_prefix}.email",
                "DUPLICATE_CONTACT",
                "同一供应商内联系人匹配键重复",
            )
        else:
            seen_keys[match_key] = contact_index
        contacts.append(
            ImportContact(
                name=contact_name,
                email=email,
                phone=phone,
                is_primary=is_primary,
                match_key=match_key,
            )
        )

    if len(primary_indexes) > 1:
        for contact_index in primary_indexes[1:]:
            _error(
                errors,
                f"{prefix}.contacts[{contact_index}].isPrimary",
                "MULTIPLE_PRIMARY",
                "每个供应商最多一个主联系人",
            )

    return tuple(contacts)


def import_warnings(suppliers: tuple[ImportSupplier, ...]) -> list[str]:
    """对启用供应商缺少联系人/主联系人给出非阻断警告。"""

    warnings: list[str] = []
    for supplier in suppliers:
        if supplier.status != "ACTIVE":
            continue
        if not supplier.contacts:
            warnings.append(
                f"第 {supplier.index + 1} 行（{supplier.external_id}）：供应商无联系人"
            )
        elif not any(contact.is_primary for contact in supplier.contacts):
            warnings.append(
                f"第 {supplier.index + 1} 行（{supplier.external_id}）：供应商无主联系人"
            )
    return warnings
