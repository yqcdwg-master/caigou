from __future__ import annotations

from dataclasses import FrozenInstanceError

import pytest

from caigou.platform.audit import permissions as audit_permissions  # noqa: F401
from caigou.platform.base import permissions as _base_permissions  # noqa: F401
from caigou.platform.doc import permissions as doc_permissions  # noqa: F401
from caigou.platform.iam.permissions import (
    BASELINE_PERMISSIONS,
    DuplicatePermissionError,
    InvalidPermissionCodeError,
    PermissionDefinition,
    PermissionRegistry,
    UnregisteredPermissionError,
    baseline_role_permissions,
    ensure_registered_permissions,
    get_permission,
    registered_permission_codes,
)


VALID_CODES = [
    "iam_user:read",
    "pr:create",
    "case_item2:approve_2",
    "a:b",
]

INVALID_CODES = [
    "",
    "iam_user",
    "iam_user:",
    ":read",
    "IAM_USER:READ",
    "iam-user:read",
    "iam user:read",
    "1iam_user:read",
    "iam_user:1read",
    "iam_user:read:extra",
    "iam_user:read ",
    "i" * 119 + ":x",
]


@pytest.mark.parametrize("code", VALID_CODES)
def test_register_accepts_valid_codes(code: str) -> None:
    registry = PermissionRegistry()

    definition = registry.register(code, "SPEC-02", "测试权限")

    expected = PermissionDefinition(
        code=code, owner_spec="SPEC-02", description="测试权限"
    )
    assert definition == expected
    assert registry.get(code) == definition
    assert registry.require(code) == definition
    assert registry.codes() == frozenset({code})


@pytest.mark.parametrize("code", INVALID_CODES)
def test_register_rejects_invalid_codes(code: str) -> None:
    registry = PermissionRegistry()

    with pytest.raises(InvalidPermissionCodeError):
        registry.register(code, "SPEC-02", "测试权限")


def test_permission_definition_is_immutable() -> None:
    definition = PermissionDefinition("iam_user:read", "SPEC-02", "读取 IAM 用户")

    with pytest.raises(FrozenInstanceError):
        definition.code = "iam_user:manage"  # type: ignore[misc]


def test_duplicate_registration_raises() -> None:
    registry = PermissionRegistry()
    registry.register("iam_user:read", "SPEC-02", "读取 IAM 用户")

    with pytest.raises(DuplicatePermissionError):
        registry.register("iam_user:read", "SPEC-05", "重复注册")


def test_ensure_registered_reports_missing_codes() -> None:
    registry = PermissionRegistry()
    registry.register("iam_user:read", "SPEC-02", "读取 IAM 用户")

    registry.ensure_registered(["iam_user:read"])

    with pytest.raises(UnregisteredPermissionError) as exc_info:
        registry.ensure_registered(["iam_user:read", "pr:create"])
    assert "pr:create" in str(exc_info.value)


def test_module_registry_contains_spec_02_and_registered_extensions() -> None:
    spec_02_codes = {
        "iam_user:read",
        "iam_user:manage",
        "iam_role:read",
        "iam_role:manage",
    }
    spec_03_codes = {
        "supplier:read",
        "supplier:import",
        "base_data:read",
        "base_data:manage",
        "fx_rate:read",
        "fx_rate:register",
    }

    assert spec_02_codes <= registered_permission_codes()
    assert spec_03_codes <= registered_permission_codes()
    assert {definition.code for definition in BASELINE_PERMISSIONS} == spec_02_codes
    for code in spec_02_codes:
        definition = get_permission(code)
        assert definition is not None
        assert definition.owner_spec == "SPEC-02"
    for code in spec_03_codes:
        definition = get_permission(code)
        assert definition is not None
        assert definition.owner_spec == "SPEC-03"


def test_baseline_role_permission_mapping_merges_registered_extensions() -> None:
    mapping = baseline_role_permissions()

    assert mapping["APPLICANT"] == (
        "attachment:create",
        "attachment:read",
        "attachment:link",
        "attachment:download",
    )
    assert mapping["RECEIVER"] == (
        "attachment:create",
        "attachment:read",
        "attachment:link",
        "attachment:download",
    )
    assert mapping["FINANCE_CLERK"] == (
        "attachment:read",
        "attachment:download",
    )
    assert mapping["BUYER"] == (
        "supplier:read",
        "supplier:import",
        "base_data:read",
        "fx_rate:read",
        "fx_rate:register",
        "attachment:create",
        "attachment:read",
        "attachment:link",
        "attachment:download",
    )
    assert mapping["PURCHASE_MANAGER"] == (
        "supplier:read",
        "base_data:read",
        "fx_rate:read",
        "attachment:read",
        "attachment:download",
    )
    assert mapping["AUDITOR"] == (
        "iam_user:read",
        "supplier:read",
        "base_data:read",
        "fx_rate:read",
        "attachment:read",
        "audit:read",
        "audit:export",
    )
    assert mapping["ADMIN"] == (
        "iam_user:read",
        "iam_user:manage",
        "iam_role:read",
        "iam_role:manage",
        "base_data:read",
        "base_data:manage",
        "attachment:revoke",
    )
    assert mapping["INTEGRATION"] == ("supplier:import",)


def test_baseline_role_permission_mapping_is_immutable() -> None:
    mapping = baseline_role_permissions()

    with pytest.raises(TypeError):
        mapping["ADMIN"] = ()  # type: ignore[index]


def test_baseline_codes_are_registered() -> None:
    ensure_registered_permissions(
        code for codes in baseline_role_permissions().values() for code in codes
    )
