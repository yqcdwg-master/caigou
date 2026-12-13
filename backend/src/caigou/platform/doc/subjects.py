"""业务对象授权策略注册表。

附件模块不知道采购申请、材料、报价等业务对象的权限规则；业务 Spec 在自身模块
导入时注册 :class:`SubjectAuthorizer`。未注册类型默认拒绝。
"""

from __future__ import annotations

import uuid
from typing import Protocol

from caigou.platform.iam.principal import Principal


class SubjectAuthorizer(Protocol):
    async def can_read(
        self, principal: Principal, subject_type: str, subject_id: uuid.UUID
    ) -> bool: ...

    async def can_write(
        self, principal: Principal, subject_type: str, subject_id: uuid.UUID
    ) -> bool: ...

    async def is_immutable(
        self, subject_type: str, subject_id: uuid.UUID
    ) -> bool: ...


class DenyAllSubjectAuthorizer:
    async def can_read(
        self, principal: Principal, subject_type: str, subject_id: uuid.UUID
    ) -> bool:
        return False

    async def can_write(
        self, principal: Principal, subject_type: str, subject_id: uuid.UUID
    ) -> bool:
        return False

    async def is_immutable(
        self, subject_type: str, subject_id: uuid.UUID
    ) -> bool:
        return False


class SubjectAuthorizerRegistryError(ValueError):
    """业务对象授权策略注册错误。"""


_DENY_ALL = DenyAllSubjectAuthorizer()
_registry: dict[str, SubjectAuthorizer] = {}


def register_subject_authorizer(
    subject_type: str, authorizer: SubjectAuthorizer
) -> None:
    normalized = subject_type.strip()
    if not normalized:
        raise SubjectAuthorizerRegistryError("subject_type 不能为空")
    if len(normalized) > 80:
        raise SubjectAuthorizerRegistryError("subject_type 长度不能超过 80")
    if normalized in _registry:
        raise SubjectAuthorizerRegistryError(
            f"业务对象授权策略重复注册: {normalized!r}"
        )
    _registry[normalized] = authorizer


def get_subject_authorizer(subject_type: str) -> SubjectAuthorizer:
    return _registry.get(subject_type.strip(), _DENY_ALL)


def registered_subject_types() -> frozenset[str]:
    return frozenset(_registry)
