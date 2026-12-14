"""SPEC-05-01 幂等键纯函数单元测试。"""

from __future__ import annotations

import pytest

from caigou.platform.ops.idempotency.errors import InvalidIdempotencyKey
from caigou.platform.ops.idempotency.service import (
    hash_request_body,
    normalize_path,
    operation_for,
    validate_idempotency_key,
)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("/api/v1/probe", "/api/v1/probe"),
        ("/api/v1/probe/", "/api/v1/probe"),
        ("/api//v1///probe/", "/api/v1/probe"),
        ("api/v1/probe", "/api/v1/probe"),
        ("/", "/"),
        ("", "/"),
    ],
)
def test_normalize_path(raw: str, expected: str) -> None:
    assert normalize_path(raw) == expected


def test_operation_for_uppercases_method() -> None:
    assert operation_for("post", "/api/v1/probe/") == "POST /api/v1/probe"


def test_operation_for_truncates_long_path() -> None:
    operation = operation_for("GET", "/" + "a" * 300)
    assert len(operation) == 160


def test_hash_request_body_is_stable() -> None:
    assert hash_request_body(b'{"a":1}') == hash_request_body(b'{"a":1}')
    assert hash_request_body(b'{"a":1}') != hash_request_body(b'{"a":2}')
    assert len(hash_request_body(b"")) == 64


def test_validate_idempotency_key_accepts_uuid() -> None:
    key = "0f47ac10-8e5c-4d4e-b7f7-7b3d7f1f8a11"
    assert validate_idempotency_key(key) == key


def test_validate_idempotency_key_strips_whitespace() -> None:
    assert validate_idempotency_key("  abcdefgh  ") == "abcdefgh"


@pytest.mark.parametrize(
    "value",
    ["", "short", "a" * 129, "has space", "中文键值abcdef"],
)
def test_validate_idempotency_key_rejects_invalid(value: str) -> None:
    with pytest.raises(InvalidIdempotencyKey):
        validate_idempotency_key(value)
