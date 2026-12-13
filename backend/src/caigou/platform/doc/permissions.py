"""SPEC-04 附件权限注册与角色基线扩展。"""

from __future__ import annotations

from caigou.platform.iam.permissions import (
    register_permission,
    register_role_permissions,
)


ATTACHMENT_CREATE = "attachment:create"
ATTACHMENT_READ = "attachment:read"
ATTACHMENT_LINK = "attachment:link"
ATTACHMENT_DOWNLOAD = "attachment:download"
ATTACHMENT_REVOKE = "attachment:revoke"

SPEC_04_PERMISSIONS = (
    register_permission(ATTACHMENT_CREATE, "SPEC-04", "创建附件上传意图"),
    register_permission(ATTACHMENT_READ, "SPEC-04", "读取附件元数据"),
    register_permission(ATTACHMENT_LINK, "SPEC-04", "绑定附件到业务对象"),
    register_permission(ATTACHMENT_DOWNLOAD, "SPEC-04", "获取附件短期下载地址"),
    register_permission(ATTACHMENT_REVOKE, "SPEC-04", "撤销附件访问"),
)

# 管理员默认不访问业务数据；不授予 ADMIN 附件权限。
SPEC_04_ROLE_PERMISSIONS: dict[str, tuple[str, ...]] = {
    "APPLICANT": (
        ATTACHMENT_CREATE,
        ATTACHMENT_READ,
        ATTACHMENT_LINK,
        ATTACHMENT_DOWNLOAD,
    ),
    "BUYER": (
        ATTACHMENT_CREATE,
        ATTACHMENT_READ,
        ATTACHMENT_LINK,
        ATTACHMENT_DOWNLOAD,
    ),
    "PURCHASE_MANAGER": (ATTACHMENT_READ, ATTACHMENT_DOWNLOAD),
    "RECEIVER": (
        ATTACHMENT_CREATE,
        ATTACHMENT_READ,
        ATTACHMENT_LINK,
        ATTACHMENT_DOWNLOAD,
    ),
    "FINANCE_CLERK": (ATTACHMENT_READ, ATTACHMENT_DOWNLOAD),
    "AUDITOR": (ATTACHMENT_READ,),
    "ADMIN": (ATTACHMENT_REVOKE,),
}


def _register_role_extensions() -> None:
    for role_code, codes in SPEC_04_ROLE_PERMISSIONS.items():
        register_role_permissions(role_code, codes)


_register_role_extensions()
