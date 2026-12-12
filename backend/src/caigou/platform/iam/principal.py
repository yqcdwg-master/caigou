"""认证适配器与业务层之间的不可变身份对象。

业务代码只依赖 :class:`Principal`，不得接触 JWT、claims 或任何 OIDC SDK 类型。
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType
from uuid import UUID


IMMUTABLE_EMPTY_CLAIMS: Mapping[str, object] = MappingProxyType({})


@dataclass(frozen=True, slots=True)
class VerifiedIdentity:
    """认证适配器校验令牌后返回的已验签身份。"""

    subject: str
    issuer: str
    audience: str
    email: str | None
    display_name: str | None
    # 仅用于适配器内部审计摘要；不得写入日志或响应。
    claims: Mapping[str, object] = field(default_factory=lambda: IMMUTABLE_EMPTY_CLAIMS)


@dataclass(frozen=True, slots=True)
class Principal:
    """系统内当前用户；``org_ids`` / ``dept_ids`` 仅表示授权范围。"""

    user_id: UUID
    subject: str
    display_name: str
    email: str
    status: str
    org_ids: frozenset[UUID]
    dept_ids: frozenset[UUID]
    roles: frozenset[str]
    permissions: frozenset[str]
    scope_types: frozenset[str]


def immutable_claims(claims: Mapping[str, object]) -> Mapping[str, object]:
    """返回只读 claims 映射，避免下游意外修改令牌内容。"""

    return MappingProxyType(dict(claims))
