from __future__ import annotations

import pytest

from caigou.platform.audit import permissions as audit_permissions  # noqa: F401
from caigou.platform.base import permissions as base_permissions
from caigou.platform.doc import permissions as doc_permissions  # noqa: F401
from caigou.platform.iam.permissions import (
    InvalidPermissionCodeError,
    PermissionRegistryError,
    UnregisteredPermissionError,
    baseline_role_permissions,
    get_permission,
    register_role_permissions,
)


SPEC_03_CODES = {
    "supplier:read",
    "supplier:import",
    "base_data:read",
    "base_data:manage",
    "fx_rate:read",
    "fx_rate:register",
}


def test_spec_03_permissions_are_registered() -> None:
    for code in SPEC_03_CODES:
        definition = get_permission(code)
        assert definition is not None
        assert definition.owner_spec == "SPEC-03"


def test_role_matrix_matches_approved_design() -> None:
    mapping = baseline_role_permissions()

    assert set(mapping["BUYER"]) == {
        "supplier:read",
        "supplier:import",
        "base_data:read",
        "fx_rate:read",
        "fx_rate:register",
        "attachment:create",
        "attachment:read",
        "attachment:link",
        "attachment:download",
    }
    assert set(mapping["PURCHASE_MANAGER"]) == {
        "supplier:read",
        "base_data:read",
        "fx_rate:read",
        "attachment:read",
        "attachment:download",
    }
    assert set(mapping["AUDITOR"]) == {
        "iam_user:read",
        "supplier:read",
        "base_data:read",
        "fx_rate:read",
        "attachment:read",
        "audit:read",
        "audit:export",
    }
    assert set(mapping["ADMIN"]) == {
        "iam_user:read",
        "iam_user:manage",
        "iam_role:read",
        "iam_role:manage",
        "base_data:read",
        "base_data:manage",
        "attachment:revoke",
    }
    assert set(mapping["INTEGRATION"]) == {"supplier:import"}
    assert set(mapping["APPLICANT"]) == {
        "attachment:create",
        "attachment:read",
        "attachment:link",
        "attachment:download",
    }
    assert set(mapping["RECEIVER"]) == {
        "attachment:create",
        "attachment:read",
        "attachment:link",
        "attachment:download",
    }
    assert set(mapping["FINANCE_CLERK"]) == {
        "attachment:read",
        "attachment:download",
    }


def test_repeated_role_extension_is_idempotent() -> None:
    first = register_role_permissions("BUYER", ["supplier:read"])
    second = register_role_permissions("BUYER", ["supplier:read"])

    assert first == second
    assert first.count("supplier:read") == 1


def test_unknown_role_is_rejected() -> None:
    with pytest.raises(PermissionRegistryError):
        register_role_permissions("UNKNOWN", ["supplier:read"])


def test_unregistered_permission_code_is_rejected() -> None:
    with pytest.raises(UnregisteredPermissionError):
        register_role_permissions("BUYER", ["ghost:read"])

    with pytest.raises(InvalidPermissionCodeError):
        register_role_permissions("BUYER", ["Bad Code"])


def test_permission_definitions_are_immutable_tuple() -> None:
    assert isinstance(base_permissions.SPEC_03_PERMISSIONS, tuple)
    assert len(base_permissions.SPEC_03_PERMISSIONS) == 6
