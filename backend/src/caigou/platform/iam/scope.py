"""IAM 数据范围策略。

范围谓词把 :class:`Principal` 的授权范围翻译成 SQLAlchemy 布尔表达式，列表查询必须在
SQL 层应用 ``EXISTS`` 子查询，不得先读全量再在应用层过滤。

本 Spec 只注册 ``SELF``、``DEPT``、``ORG``、``ALL_AUDIT``。``CATEGORY``、``ASSIGNED``
只保留接入点：它们需要后续业务 Spec 提供业务表和授权表后再注册，本模块不伪造表或字段。
如果某个启用授权依赖了未注册的范围，必须显式报错，不能静默放行或静默返回空。
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Protocol, runtime_checkable
from uuid import UUID

from sqlalchemy import ColumnElement, exists, false, or_, select, true
from sqlalchemy.orm import InstrumentedAttribute

from caigou.platform.iam.models import (
    AppUser,
    Department,
    Organization,
    Role,
    UserRole,
)
from caigou.platform.iam.principal import Principal


ACTIVE = "ACTIVE"

SELF = "SELF"
DEPT = "DEPT"
ORG = "ORG"
ALL_AUDIT = "ALL_AUDIT"
# 仅保留接入点，本 Spec 不注册对应谓词，也不依赖业务表。
CATEGORY = "CATEGORY"
ASSIGNED = "ASSIGNED"

DIRECTORY_SCOPE_TYPES: tuple[str, ...] = (SELF, DEPT, ORG, ALL_AUDIT)


class ScopePolicyError(Exception):
    """数据范围策略错误基类。"""


class UnregisteredScopeError(ScopePolicyError):
    """授权依赖了未注册的范围类型。"""

    def __init__(self, scope_type: str) -> None:
        super().__init__(f"未注册的数据范围类型: {scope_type!r}")
        self.scope_type = scope_type


class DuplicateScopeError(ScopePolicyError):
    """同一范围类型被重复注册。"""


@runtime_checkable
class ScopeTarget(Protocol):
    """对象级检查所需的最小目标信息。

    ``org_ids`` / ``dept_ids`` 是目标用户**已生效**的授权范围集合，不是归属列表。
    """

    user_id: UUID
    org_ids: frozenset[UUID]
    dept_ids: frozenset[UUID]


class ScopePredicate(Protocol):
    """范围谓词提供者。

    ``sql_filter`` 返回针对 ``iam.app_user`` 的布尔表达式；``can_access`` 用于对象级检查。

    ``ALL_AUDIT`` 只对读生效：``allows_write`` 恒为 ``False``，写路径必须显式排除它。
    """

    scope_type: str
    allows_write: bool

    def sql_filter(self, principal: Principal) -> ColumnElement[bool]: ...

    def can_access(self, principal: Principal, target: ScopeTarget) -> bool: ...


class _SelfScope:
    scope_type = SELF
    allows_write = True

    def sql_filter(self, principal: Principal) -> ColumnElement[bool]:
        return AppUser.id == principal.user_id

    def can_access(self, principal: Principal, target: ScopeTarget) -> bool:
        return target.user_id == principal.user_id


def _grant_exists(
    principal: Principal,
    *,
    column: InstrumentedAttribute[UUID | None],
    values: frozenset[UUID],
    join_model: type[Organization] | type[Department],
) -> ColumnElement[bool]:
    if not values:
        return false()
    statement = (
        select(UserRole.id)
        .select_from(UserRole)
        .join(Role, Role.id == UserRole.role_id)
        .join(join_model, join_model.id == column)
        .where(
            UserRole.user_id == AppUser.id,
            UserRole.status == ACTIVE,
            Role.status == ACTIVE,
            column.in_(sorted(values)),
            join_model.status == ACTIVE,
        )
    )
    return exists(statement)


class _OrgScope:
    scope_type = ORG
    allows_write = True

    def sql_filter(self, principal: Principal) -> ColumnElement[bool]:
        # 只要目标用户存在启用授权且 ``org_id`` 在调用者组织范围内即可见；DEPT 授权
        # 同样携带 ``org_id``，因此也会命中。
        return _grant_exists(
            principal,
            column=UserRole.org_id,
            values=principal.org_ids,
            join_model=Organization,
        )

    def can_access(self, principal: Principal, target: ScopeTarget) -> bool:
        return bool(principal.org_ids & target.org_ids)


class _DeptScope:
    scope_type = DEPT
    allows_write = True

    def sql_filter(self, principal: Principal) -> ColumnElement[bool]:
        return _grant_exists(
            principal,
            column=UserRole.dept_id,
            values=principal.dept_ids,
            join_model=Department,
        )

    def can_access(self, principal: Principal, target: ScopeTarget) -> bool:
        return bool(principal.dept_ids & target.dept_ids)


class _AllAuditScope:
    scope_type = ALL_AUDIT
    # 全量只读，绝不能因“可读全量”推导出“可写全量”。
    allows_write = False

    def sql_filter(self, principal: Principal) -> ColumnElement[bool]:
        # 由 :func:`build_scope_filter` 短路为无过滤；单独调用时返回恒真谓词。
        return true()

    def can_access(self, principal: Principal, target: ScopeTarget) -> bool:
        return True


class ScopeRegistry:
    """按 ``scope_type`` 注册范围谓词提供者。"""

    def __init__(self) -> None:
        self._predicates: dict[str, ScopePredicate] = {}

    def register(self, predicate: ScopePredicate) -> None:
        if predicate.scope_type in self._predicates:
            raise DuplicateScopeError(
                f"数据范围类型重复注册: {predicate.scope_type!r}"
            )
        self._predicates[predicate.scope_type] = predicate

    def get(self, scope_type: str) -> ScopePredicate | None:
        return self._predicates.get(scope_type)

    def require(self, scope_type: str) -> ScopePredicate:
        predicate = self.get(scope_type)
        if predicate is None:
            raise UnregisteredScopeError(scope_type)
        return predicate

    def registered_types(self) -> frozenset[str]:
        return frozenset(self._predicates)


def _build_default_registry() -> ScopeRegistry:
    registry = ScopeRegistry()
    registry.register(_SelfScope())
    registry.register(_DeptScope())
    registry.register(_OrgScope())
    registry.register(_AllAuditScope())
    # CATEGORY / ASSIGNED 依赖后续业务表，本 Spec 不注册。
    return registry


DEFAULT_SCOPE_REGISTRY = _build_default_registry()


def register_scope_predicate(predicate: ScopePredicate) -> None:
    """向进程级注册表注册范围谓词，供后续业务 Spec 扩展。"""

    DEFAULT_SCOPE_REGISTRY.register(predicate)


def registered_scope_types() -> frozenset[str]:
    return DEFAULT_SCOPE_REGISTRY.registered_types()


def _resolve_predicates(
    principal: Principal,
    registry: ScopeRegistry,
) -> list[ScopePredicate]:
    scopes: Iterable[str] = sorted(principal.scope_types)
    # 先校验全部范围均已注册，未注册即显式报错。
    return [registry.require(scope_type) for scope_type in scopes]


def build_scope_filter(
    principal: Principal,
    registry: ScopeRegistry = DEFAULT_SCOPE_REGISTRY,
) -> ColumnElement[bool] | None:
    """构造针对 ``iam.app_user`` 的 SQL 范围谓词。

    返回 ``None`` 表示 ``ALL_AUDIT`` 短路为无过滤；空范围返回恒等价于 ``false`` 的谓词。
    多个范围取并集。
    """

    predicates = _resolve_predicates(principal, registry)
    if not predicates:
        return false()
    if any(predicate.scope_type == ALL_AUDIT for predicate in predicates):
        return None
    return or_(*(predicate.sql_filter(principal) for predicate in predicates))


def can_access(
    principal: Principal,
    target: ScopeTarget,
    registry: ScopeRegistry = DEFAULT_SCOPE_REGISTRY,
) -> bool:
    """对象级范围检查；``ALL_AUDIT`` 只在此处表示可读全量。"""

    predicates = _resolve_predicates(principal, registry)
    if not predicates:
        return False
    return any(predicate.can_access(principal, target) for predicate in predicates)
