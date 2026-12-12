"""SPEC-03 权限注册与角色基线扩展。

模块导入时完成注册；``caigou.platform.base`` 的 ``__init__`` 保证导入
``caigou.main`` 或 ``caigou.cli.bootstrap_iam`` 时注册表已包含本 Spec 权限。
"""

from __future__ import annotations

from caigou.platform.iam.permissions import (
    register_permission,
    register_role_permissions,
)


SUPPLIER_READ = "supplier:read"
SUPPLIER_IMPORT = "supplier:import"
BASE_DATA_READ = "base_data:read"
BASE_DATA_MANAGE = "base_data:manage"
FX_RATE_READ = "fx_rate:read"
FX_RATE_REGISTER = "fx_rate:register"

SPEC_03_PERMISSIONS = (
    register_permission(SUPPLIER_READ, "SPEC-03", "读取供应商名单快照"),
    register_permission(SUPPLIER_IMPORT, "SPEC-03", "导入供应商名单快照"),
    register_permission(BASE_DATA_READ, "SPEC-03", "读取类别、单位、币种和交付地点"),
    register_permission(BASE_DATA_MANAGE, "SPEC-03", "维护类别、单位、币种和交付地点"),
    register_permission(FX_RATE_READ, "SPEC-03", "查询手工汇率依据"),
    register_permission(FX_RATE_REGISTER, "SPEC-03", "登记手工汇率依据"),
)

# 严格按技术方案 §4.2；ADMIN 不自动获得供应商读取。
SPEC_03_ROLE_PERMISSIONS: dict[str, tuple[str, ...]] = {
    "BUYER": (
        SUPPLIER_READ,
        SUPPLIER_IMPORT,
        BASE_DATA_READ,
        FX_RATE_READ,
        FX_RATE_REGISTER,
    ),
    "PURCHASE_MANAGER": (SUPPLIER_READ, BASE_DATA_READ, FX_RATE_READ),
    "AUDITOR": (SUPPLIER_READ, BASE_DATA_READ, FX_RATE_READ),
    "ADMIN": (BASE_DATA_READ, BASE_DATA_MANAGE),
    "INTEGRATION": (SUPPLIER_IMPORT,),
}


def _register_role_extensions() -> None:
    for role_code, codes in SPEC_03_ROLE_PERMISSIONS.items():
        register_role_permissions(role_code, codes)


_register_role_extensions()
