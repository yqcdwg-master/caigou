"""SPEC-04 附件权限注册与角色基线扩展。"""

from __future__ import annotations

from caigou.platform.iam.permissions import (
    register_permission,
    register_role_permissions,
)


ATTACHMENT_CREATE = "attachment:create"
ATTACHMENT_READ = "attachment:read"

SPEC_04_PERMISSIONS = (
    register_permission(ATTACHMENT_CREATE, "SPEC-04", "创建附件上传意图"),
    register_permission(ATTACHMENT_READ, "SPEC-04", "读取附件元数据"),
)

# 管理员默认不访问业务数据；不授予 ADMIN 附件权限。
SPEC_04_ROLE_PERMISSIONS: dict[str, tuple[str, ...]] = {
    "APPLICANT": (ATTACHMENT_CREATE, ATTACHMENT_READ),
    "BUYER": (ATTACHMENT_CREATE, ATTACHMENT_READ),
    "PURCHASE_MANAGER": (ATTACHMENT_READ,),
    "RECEIVER": (ATTACHMENT_CREATE, ATTACHMENT_READ),
    "FINANCE_CLERK": (ATTACHMENT_READ,),
    "AUDITOR": (ATTACHMENT_READ,),
}


def _register_role_extensions() -> None:
    for role_code, codes in SPEC_04_ROLE_PERMISSIONS.items():
        register_role_permissions(role_code, codes)


_register_role_extensions()
