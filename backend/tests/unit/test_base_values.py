from __future__ import annotations

from decimal import Decimal

import pytest

from caigou.platform.base.values import (
    BaseDataStatus,
    GoodsOrService,
    SupplierStatus,
    ValueValidationError,
    format_rate,
    normalize_contact_match_key,
    parse_decimal_string,
    source_digest,
    validate_code,
    validate_currency_code,
)


def test_supplier_status_invite_and_award_rules() -> None:
    assert SupplierStatus.ACTIVE.can_invite() is True
    assert SupplierStatus.ACTIVE.can_award() is True
    for status in (SupplierStatus.INACTIVE, SupplierStatus.BLACKLISTED):
        assert status.can_invite() is False
        assert status.can_award() is False


def test_status_enums_expose_expected_values() -> None:
    assert {status.value for status in SupplierStatus} == {
        "ACTIVE",
        "INACTIVE",
        "BLACKLISTED",
    }
    assert {status.value for status in BaseDataStatus} == {"ACTIVE", "INACTIVE"}
    assert {item.value for item in GoodsOrService} == {"GOODS", "SERVICE"}


def test_contact_match_key_prefers_email_then_name() -> None:
    assert normalize_contact_match_key("张三", " Zhang@Example.COM ") == (
        "EMAIL:zhang@example.com"
    )
    assert normalize_contact_match_key("  张  三 ", None) == "NAME:张 三"


def test_source_digest_is_stable_and_trims() -> None:
    assert source_digest(" 来源 ") == source_digest("来源")
    assert len(source_digest("来源")) == 64


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("7.1234", Decimal("7.1234")),
        ("0.0000000001", Decimal("0.0000000001")),
        ("1234567890.1234567890", Decimal("1234567890.1234567890")),
    ],
)
def test_parse_decimal_string_accepts_valid_values(
    raw: str, expected: Decimal
) -> None:
    assert parse_decimal_string(raw) == expected


@pytest.mark.parametrize(
    "raw",
    [
        "1e-3",
        "NaN",
        "Infinity",
        "-1",
        "0",
        "",
        "1.12345678901",
        "12345678901",
    ],
)
def test_parse_decimal_string_rejects_invalid_values(raw: str) -> None:
    with pytest.raises(ValueValidationError):
        parse_decimal_string(raw)


def test_format_rate_uses_ten_scale() -> None:
    assert format_rate(Decimal("7.1234")) == "7.1234000000"
    assert format_rate(Decimal("0.0000000001")) == "0.0000000001"


def test_validate_code_trims_and_enforces_length() -> None:
    assert validate_code("  abc-1  ") == "abc-1"
    with pytest.raises(ValueValidationError):
        validate_code("   ")
    with pytest.raises(ValueValidationError):
        validate_code("x" * 65)


def test_validate_currency_code_requires_iso_4217() -> None:
    assert validate_currency_code("CNY") == "CNY"
    for raw in ("cny", "CN", "CNYX", ""):
        with pytest.raises(ValueValidationError):
            validate_currency_code(raw)
