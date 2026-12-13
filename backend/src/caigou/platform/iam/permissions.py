"""权限注册表与 SPEC-02 基线权限。

权限编码是代码中的唯一事实来源；数据库 ``iam.role_permission`` 只保存角色到权限的
授权关系。后续业务 Spec 在导入自身模块时调用 :func:`register_permission` 扩展注册表，
重复编码或非法编码必须在启动/引导阶段直接失败。
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from types import MappingProxyType


PERMISSION_CODE_PATTERN = re.compile(r"^[a-z][a-z0-9_]*:[a-z][a-z0-9_]*$")
PERMISSION_CODE_MAX_LENGTH = 120


class PermissionRegistryError(ValueError):
    """权限注册表错误的基类。"""


class InvalidPermissionCodeError(PermissionRegistryError):
    """权限编码不符合 ``<resource>:<action>`` 格式。"""


class DuplicatePermissionError(PermissionRegistryError):
    """同一权限编码被重复注册。"""


class UnregisteredPermissionError(PermissionRegistryError):
    """引用了未注册的权限编码。"""


def validate_permission_code(code: str) -> None:
    """校验权限编码格式，非法时抛出 :class:`InvalidPermissionCodeError`。"""

    if len(code) > PERMISSION_CODE_MAX_LENGTH:
        raise InvalidPermissionCodeError(
            f"权限编码长度不能超过 {PERMISSION_CODE_MAX_LENGTH}: {code!r}"
        )
    if PERMISSION_CODE_PATTERN.fullmatch(code) is None:
        raise InvalidPermissionCodeError(
            f"权限编码必须匹配 {PERMISSION_CODE_PATTERN.pattern}: {code!r}"
        )


@dataclass(frozen=True, slots=True)
class PermissionDefinition:
    """不可变的权限定义。"""

    code: str
    owner_spec: str
    description: str

    def __post_init__(self) -> None:
        validate_permission_code(self.code)
        if not self.owner_spec:
            raise PermissionRegistryError(f"权限 {self.code!r} 缺少 owner_spec")
        if not self.description:
            raise PermissionRegistryError(f"权限 {self.code!r} 缺少 description")


class PermissionRegistry:
    """进程内权限注册表。

    独立实例主要用于单元测试；生产代码使用模块级 :data:`_registry`。
    """

    def __init__(self) -> None:
        self._definitions: dict[str, PermissionDefinition] = {}

    def register(self, code: str, owner_spec: str, description: str) -> PermissionDefinition:
        if code in self._definitions:
            raise DuplicatePermissionError(f"权限编码重复注册: {code!r}")
        definition = PermissionDefinition(
            code=code,
            owner_spec=owner_spec,
            description=description,
        )
        self._definitions[code] = definition
        return definition

    def get(self, code: str) -> PermissionDefinition | None:
        return self._definitions.get(code)

    def require(self, code: str) -> PermissionDefinition:
        definition = self.get(code)
        if definition is None:
            raise UnregisteredPermissionError(f"未注册的权限编码: {code!r}")
        return definition

    def ensure_registered(self, codes: Iterable[str]) -> None:
        missing = sorted(set(codes).difference(self._definitions))
        if missing:
            raise UnregisteredPermissionError(
                "存在未注册的权限编码: " + ", ".join(missing)
            )

    def definitions(self) -> tuple[PermissionDefinition, ...]:
        return tuple(self._definitions[code] for code in sorted(self._definitions))

    def codes(self) -> frozenset[str]:
        return frozenset(self._definitions)


_registry = PermissionRegistry()


def register_permission(code: str, owner_spec: str, description: str) -> PermissionDefinition:
    """向进程级注册表注册权限；重复或非法编码直接抛错。"""

    return _registry.register(code, owner_spec, description)


def get_permission(code: str) -> PermissionDefinition | None:
    return _registry.get(code)


def require_permission(code: str) -> PermissionDefinition:
    return _registry.require(code)


def ensure_registered_permissions(codes: Iterable[str]) -> None:
    _registry.ensure_registered(codes)


def registered_permission_definitions() -> tuple[PermissionDefinition, ...]:
    return _registry.definitions()


def registered_permission_codes() -> frozenset[str]:
    return _registry.codes()


# SPEC-02 基线权限；业务权限由后续 Spec 自行注册，本模块不提前声明。
IAM_USER_READ = "iam_user:read"
IAM_USER_MANAGE = "iam_user:manage"
IAM_ROLE_READ = "iam_role:read"
IAM_ROLE_MANAGE = "iam_role:manage"

BASELINE_PERMISSIONS: tuple[PermissionDefinition, ...] = (
    register_permission(IAM_USER_READ, "SPEC-02", "读取 IAM 用户目录"),
    register_permission(IAM_USER_MANAGE, "SPEC-02", "管理 IAM 用户（预留）"),
    register_permission(IAM_ROLE_READ, "SPEC-02", "读取角色与授权关系"),
    register_permission(IAM_ROLE_MANAGE, "SPEC-02", "管理角色与授权（预留）"),
)


# 严格按 SPEC-02 §5.5：业务角色不获得任何 IAM 读权限。
BASELINE_ROLE_PERMISSIONS: Mapping[str, tuple[str, ...]] = MappingProxyType(
    {
        "APPLICANT": (),
        "BUYER": (),
        "PURCHASE_MANAGER": (),
        "RECEIVER": (),
        "FINANCE_CLERK": (),
        "AUDITOR": (IAM_USER_READ,),
        "ADMIN": (
            IAM_USER_READ,
            IAM_USER_MANAGE,
            IAM_ROLE_READ,
            IAM_ROLE_MANAGE,
        ),
        "INTEGRATION": (),
    }
)


# 后续 Spec 的角色授权扩展；键必须来自 SPEC-02 基线角色。
_role_permission_extensions: dict[str, tuple[str, ...]] = {}


def register_role_permissions(
    role_code: str, codes: Iterable[str]
) -> tuple[str, ...]:
    """向基线角色追加权限编码；重复编码幂等合并，非法输入直接失败。"""

    if role_code not in BASELINE_ROLE_PERMISSIONS:
        raise PermissionRegistryError(f"未知角色编码: {role_code!r}")
    normalized = tuple(dict.fromkeys(codes))
    for code in normalized:
        validate_permission_code(code)
    ensure_registered_permissions(normalized)
    merged = tuple(
        dict.fromkeys((*_role_permission_extensions.get(role_code, ()), *normalized))
    )
    _role_permission_extensions[role_code] = merged
    return merged


def baseline_role_permissions() -> Mapping[str, tuple[str, ...]]:
    """返回“SPEC-02 基线 + 已注册扩展”的不可变角色权限映射。"""

    return MappingProxyType(
        {
            role_code: tuple(
                dict.fromkeys(
                    (*codes, *_role_permission_extensions.get(role_code, ()))
                )
            )
            for role_code, codes in BASELINE_ROLE_PERMISSIONS.items()
        }
    )


def _validate_baseline_role_permissions() -> None:
    for codes in BASELINE_ROLE_PERMISSIONS.values():
        ensure_registered_permissions(codes)


_validate_baseline_role_permissions()
