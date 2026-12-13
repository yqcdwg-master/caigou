"""SPEC-04 审计查询权限注册。"""

from __future__ import annotations

from caigou.platform.iam.permissions import (
    register_permission,
    register_role_permissions,
)


AUDIT_READ = "audit:read"
AUDIT_EXPORT = "audit:export"

SPEC_04_AUDIT_PERMISSIONS = (
    register_permission(AUDIT_READ, "SPEC-04", "查询审计事件"),
    register_permission(AUDIT_EXPORT, "SPEC-04", "导出审计事件"),
)

SPEC_04_AUDIT_ROLE_PERMISSIONS: dict[str, tuple[str, ...]] = {
    "AUDITOR": (AUDIT_READ, AUDIT_EXPORT),
}


def _register_role_extensions() -> None:
    for role_code, codes in SPEC_04_AUDIT_ROLE_PERMISSIONS.items():
        register_role_permissions(role_code, codes)


_register_role_extensions()
