from __future__ import annotations

from typing import Any

import pytest

from caigou.platform.base.importing import (
    ImportValidationError,
    import_warnings,
    validate_import_payload,
)


def _body(**supplier_overrides: Any) -> dict[str, Any]:
    supplier: dict[str, Any] = {
        "externalId": "EXT-0001",
        "code": "SUP-0001",
        "name": "示例供应商",
        "status": "ACTIVE",
        "contacts": [
            {
                "name": "张三",
                "email": "zhang@example.com",
                "phone": "13800000000",
                "isPrimary": True,
            }
        ],
    }
    supplier.update(supplier_overrides)
    return {"syncedAt": "2026-12-12T10:30:00+08:00", "suppliers": [supplier]}


def test_valid_payload_builds_import_objects() -> None:
    payload = validate_import_payload(_body())

    assert len(payload.suppliers) == 1
    supplier = payload.suppliers[0]
    assert supplier.external_id == "EXT-0001"
    assert supplier.contacts[0].match_key == "EMAIL:zhang@example.com"
    assert payload.synced_at.tzinfo is not None


def test_structural_errors_collect_all_rows_and_fields() -> None:
    body = {
        "syncedAt": "2026-12-12T10:30:00+08:00",
        "suppliers": [
            {"externalId": "", "code": "SUP-1", "name": "A", "status": "ACTIVE"},
            {
                "externalId": "EXT-2",
                "code": "SUP-2",
                "name": "B",
                "status": "LOCKED",
            },
        ],
    }

    with pytest.raises(ImportValidationError) as exc_info:
        validate_import_payload(body)

    errors = exc_info.value.field_errors()
    assert {error["field"] for error in errors} >= {
        "suppliers[0].externalId",
        "suppliers[1].status",
    }
    rows = exc_info.value.invalid_rows()
    assert [row["index"] for row in rows] == [0, 1]
    assert rows[0]["externalId"] is None
    assert rows[1]["externalId"] == "EXT-2"


def test_duplicate_external_id_is_structural_error() -> None:
    body = _body()
    duplicate = dict(body["suppliers"][0])
    body["suppliers"].append(duplicate)

    with pytest.raises(ImportValidationError) as exc_info:
        validate_import_payload(body)

    assert any(
        error["code"] == "DUPLICATE_EXTERNAL_ID"
        for error in exc_info.value.field_errors()
    )


def test_duplicate_contact_match_key_is_structural_error() -> None:
    body = _body(
        contacts=[
            {"name": "张三", "email": "same@example.com"},
            {"name": "李四", "email": "same@example.com"},
        ]
    )

    with pytest.raises(ImportValidationError) as exc_info:
        validate_import_payload(body)

    assert any(
        error["code"] == "DUPLICATE_CONTACT"
        for error in exc_info.value.field_errors()
    )


def test_multiple_primary_contacts_is_structural_error() -> None:
    body = _body(
        contacts=[
            {"name": "张三", "email": "a@example.com", "isPrimary": True},
            {"name": "李四", "email": "b@example.com", "isPrimary": True},
        ]
    )

    with pytest.raises(ImportValidationError) as exc_info:
        validate_import_payload(body)

    assert any(
        error["code"] == "MULTIPLE_PRIMARY"
        for error in exc_info.value.field_errors()
    )


def test_invalid_contact_formats_are_reported() -> None:
    body = _body(
        contacts=[
            {"name": "张三", "email": "not-an-email", "phone": "abc"},
        ]
    )

    with pytest.raises(ImportValidationError) as exc_info:
        validate_import_payload(body)

    codes = {error["code"] for error in exc_info.value.field_errors()}
    assert {"INVALID_EMAIL", "INVALID_PHONE"} <= codes


def test_missing_synced_at_and_empty_suppliers_rejected() -> None:
    with pytest.raises(ImportValidationError):
        validate_import_payload({"suppliers": []})
    with pytest.raises(ImportValidationError):
        validate_import_payload({"syncedAt": "2026-12-12T10:30:00", "suppliers": []})


def test_warnings_for_active_supplier_without_contact_or_primary() -> None:
    payload = validate_import_payload(
        {
            "syncedAt": "2026-12-12T10:30:00+08:00",
            "suppliers": [
                {
                    "externalId": "EXT-1",
                    "code": "SUP-1",
                    "name": "无联系人",
                    "status": "ACTIVE",
                },
                {
                    "externalId": "EXT-2",
                    "code": "SUP-2",
                    "name": "无主联系人",
                    "status": "ACTIVE",
                    "contacts": [{"name": "张三"}],
                },
                {
                    "externalId": "EXT-3",
                    "code": "SUP-3",
                    "name": "停用",
                    "status": "INACTIVE",
                },
            ],
        }
    )

    warnings = import_warnings(payload.suppliers)
    assert len(warnings) == 2
    assert any("无联系人" in warning for warning in warnings)
    assert any("无主联系人" in warning for warning in warnings)
