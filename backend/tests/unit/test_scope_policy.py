from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

import pytest
from sqlalchemy import select
from sqlalchemy.dialects import postgresql

from caigou.platform.iam.models import AppUser
from caigou.platform.iam.principal import Principal
from caigou.platform.iam.scope import (
    ALL_AUDIT,
    ASSIGNED,
    CATEGORY,
    DEFAULT_SCOPE_REGISTRY,
    DEPT,
    ORG,
    SELF,
    DuplicateScopeError,
    ScopeRegistry,
    UnregisteredScopeError,
    build_scope_filter,
    can_access,
    registered_scope_types,
)


USER_ID = UUID("00000000-0000-0000-0000-000000000001")
OTHER_ID = UUID("00000000-0000-0000-0000-000000000002")
ORG_A = UUID("00000000-0000-0000-0000-0000000000a1")
ORG_B = UUID("00000000-0000-0000-0000-0000000000a2")
DEPT_A = UUID("00000000-0000-0000-0000-0000000000b1")
DEPT_B = UUID("00000000-0000-0000-0000-0000000000b2")


def _principal(
    *scope_types: str,
    org_ids: frozenset[UUID] = frozenset(),
    dept_ids: frozenset[UUID] = frozenset(),
    user_id: UUID = USER_ID,
) -> Principal:
    return Principal(
        user_id=user_id,
        subject="dev-user",
        display_name="用户",
        email="user@example.com",
        status="ACTIVE",
        org_ids=org_ids,
        dept_ids=dept_ids,
        roles=frozenset(),
        permissions=frozenset({"iam_user:read"}),
        scope_types=frozenset(scope_types),
    )


@dataclass(frozen=True)
class _Target:
    user_id: UUID
    org_ids: frozenset[UUID]
    dept_ids: frozenset[UUID]


def _compile(expression: object) -> str:
    return str(
        expression.compile(  # type: ignore[attr-defined]
            dialect=postgresql.dialect(),
            compile_kwargs={"literal_binds": True},
        )
    ).lower()


def test_self_scope_filters_by_principal_user_id() -> None:
    expression = build_scope_filter(_principal(SELF))
    assert expression is not None
    compiled = _compile(expression)
    assert "app_user.id" in compiled
    assert "exists" not in compiled


def test_dept_scope_uses_exists_subquery() -> None:
    expression = build_scope_filter(
        _principal(DEPT, dept_ids=frozenset({DEPT_A}))
    )
    assert expression is not None
    compiled = _compile(expression)
    assert "exists" in compiled
    assert "user_role" in compiled
    assert "department" in compiled
    assert "status" in compiled


def test_org_scope_uses_exists_subquery() -> None:
    expression = build_scope_filter(_principal(ORG, org_ids=frozenset({ORG_A})))
    assert expression is not None
    compiled = _compile(expression)
    assert "exists" in compiled
    assert "user_role" in compiled
    assert "organization" in compiled

    # 列表查询语句本身必须携带 EXISTS，而不是先全量读取再在应用层过滤。
    list_statement = select(AppUser.id).where(expression)
    assert "exists" in _compile(list_statement)


def test_all_audit_short_circuits_to_no_filter() -> None:
    assert build_scope_filter(_principal(ALL_AUDIT)) is None


def test_empty_scope_returns_false_predicate() -> None:
    expression = build_scope_filter(_principal())
    assert expression is not None
    assert _compile(expression).strip() == "false"


def test_multiple_scopes_union_with_or() -> None:
    expression = build_scope_filter(
        _principal(SELF, ORG, org_ids=frozenset({ORG_A}))
    )
    assert expression is not None
    compiled = _compile(expression)
    assert " or " in compiled
    assert "exists" in compiled
    assert "app_user.id" in compiled


def test_org_scope_without_org_ids_yields_false() -> None:
    expression = build_scope_filter(_principal(ORG))
    assert expression is not None
    assert _compile(expression).strip() == "false"


def test_unregistered_scope_raises() -> None:
    with pytest.raises(UnregisteredScopeError) as excinfo:
        build_scope_filter(_principal(CATEGORY))
    assert excinfo.value.scope_type == CATEGORY

    with pytest.raises(UnregisteredScopeError):
        build_scope_filter(_principal(ASSIGNED))


def test_category_and_assigned_are_not_registered() -> None:
    registered = registered_scope_types()
    assert {SELF, DEPT, ORG, ALL_AUDIT} <= registered
    assert CATEGORY not in registered
    assert ASSIGNED not in registered


def test_duplicate_scope_registration_fails() -> None:
    registry = ScopeRegistry()

    class _Dummy:
        scope_type = SELF
        allows_write = True

        def sql_filter(self, principal: Principal) -> object:  # pragma: no cover
            raise AssertionError

        def can_access(self, principal, target) -> bool:  # pragma: no cover
            return False

    registry.register(_Dummy())
    with pytest.raises(DuplicateScopeError):
        registry.register(_Dummy())


def test_can_access_self() -> None:
    principal = _principal(SELF)
    assert can_access(principal, _Target(USER_ID, frozenset(), frozenset()))
    assert not can_access(principal, _Target(OTHER_ID, frozenset(), frozenset()))


def test_can_access_dept_and_org() -> None:
    dept_principal = _principal(DEPT, dept_ids=frozenset({DEPT_A}))
    assert can_access(
        dept_principal, _Target(OTHER_ID, frozenset(), frozenset({DEPT_A}))
    )
    assert not can_access(
        dept_principal, _Target(OTHER_ID, frozenset(), frozenset({DEPT_B}))
    )

    org_principal = _principal(ORG, org_ids=frozenset({ORG_A}))
    assert can_access(
        org_principal, _Target(OTHER_ID, frozenset({ORG_A}), frozenset())
    )
    assert not can_access(
        org_principal, _Target(OTHER_ID, frozenset({ORG_B}), frozenset())
    )


def test_can_access_all_audit_is_read_only() -> None:
    principal = _principal(ALL_AUDIT)
    assert can_access(principal, _Target(OTHER_ID, frozenset(), frozenset()))
    assert DEFAULT_SCOPE_REGISTRY.require(ALL_AUDIT).allows_write is False
    assert DEFAULT_SCOPE_REGISTRY.require(SELF).allows_write is True


def test_can_access_empty_scope_is_denied() -> None:
    assert not can_access(_principal(), _Target(USER_ID, frozenset(), frozenset()))
