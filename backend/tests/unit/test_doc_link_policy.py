"""业务对象授权策略注册表单元测试。"""

from __future__ import annotations

import uuid

import pytest

from caigou.platform.doc.subjects import (
    DenyAllSubjectAuthorizer,
    SubjectAuthorizerRegistryError,
    get_subject_authorizer,
    register_subject_authorizer,
    registered_subject_types,
)
from caigou.platform.iam.principal import Principal


PRINCIPAL = Principal(
    user_id=uuid.UUID("00000000-0000-0000-0000-0000000000e1"),
    subject="dev-buyer",
    display_name="采购员",
    email="buyer@example.com",
    status="ACTIVE",
    org_ids=frozenset(),
    dept_ids=frozenset(),
    roles=frozenset({"BUYER"}),
    permissions=frozenset(),
    scope_types=frozenset({"ORG"}),
)


class AllowAllAuthorizer:
    async def can_read(
        self, principal: Principal, subject_type: str, subject_id: uuid.UUID
    ) -> bool:
        return True

    async def can_write(
        self, principal: Principal, subject_type: str, subject_id: uuid.UUID
    ) -> bool:
        return True

    async def is_immutable(
        self, subject_type: str, subject_id: uuid.UUID
    ) -> bool:
        return False


async def test_unregistered_subject_type_is_denied() -> None:
    authorizer = get_subject_authorizer("UNREGISTERED")
    assert isinstance(authorizer, DenyAllSubjectAuthorizer)
    assert not await authorizer.can_read(PRINCIPAL, "UNREGISTERED", uuid.uuid4())
    assert not await authorizer.can_write(PRINCIPAL, "UNREGISTERED", uuid.uuid4())
    assert not await authorizer.is_immutable("UNREGISTERED", uuid.uuid4())


async def test_register_and_resolve_authorizer() -> None:
    subject_type = f"UNIT_{uuid.uuid4().hex[:8]}"
    register_subject_authorizer(subject_type, AllowAllAuthorizer())
    assert subject_type in registered_subject_types()
    authorizer = get_subject_authorizer(subject_type)
    assert await authorizer.can_read(PRINCIPAL, subject_type, uuid.uuid4())
    assert await authorizer.can_write(PRINCIPAL, subject_type, uuid.uuid4())


def test_duplicate_and_invalid_registration_rejected() -> None:
    subject_type = f"UNIT_{uuid.uuid4().hex[:8]}"
    register_subject_authorizer(subject_type, AllowAllAuthorizer())
    with pytest.raises(SubjectAuthorizerRegistryError):
        register_subject_authorizer(subject_type, AllowAllAuthorizer())
    with pytest.raises(SubjectAuthorizerRegistryError):
        register_subject_authorizer("  ", AllowAllAuthorizer())
