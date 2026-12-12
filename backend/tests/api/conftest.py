from __future__ import annotations

import time
import uuid
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from typing import Any

import jwt
import pytest
from fastapi.testclient import TestClient

from caigou.api.auth import get_auth_provider, get_iam_repository
from caigou.main import app
from caigou.platform.iam.providers.local import LocalAuthProvider
from caigou.platform.iam.repository import (
    Assignment,
    DepartmentRef,
    OrganizationRef,
)


TEST_SECRET = "unit-test-local-jwt-key-0123456789abcdef"
TEST_ISSUER = "http://test-issuer.local"
TEST_AUDIENCE = "caigou-web"

HQ_ID = uuid.UUID("00000000-0000-0000-0000-0000000000a1")
IT_ID = uuid.UUID("00000000-0000-0000-0000-0000000000b1")
ADMIN_ID = uuid.UUID("00000000-0000-0000-0000-000000000001")
APPLICANT_ID = uuid.UUID("00000000-0000-0000-0000-000000000002")
DISABLED_ID = uuid.UUID("00000000-0000-0000-0000-000000000003")
ADMIN_ROLE_ID = uuid.UUID("00000000-0000-0000-0000-0000000000c1")
APPLICANT_ROLE_ID = uuid.UUID("00000000-0000-0000-0000-0000000000c2")

HQ = OrganizationRef(id=HQ_ID, code="ORG-HQ", name="总部", status="ACTIVE")
IT = DepartmentRef(
    id=IT_ID, org_id=HQ_ID, code="HQ-IT", name="总部 IT 部", status="ACTIVE"
)


@dataclass(slots=True)
class FakeUser:
    id: uuid.UUID
    subject: str
    display_name: str
    email: str
    status: str


class FakeIamRepository:
    def __init__(
        self,
        users: list[FakeUser],
        assignments: dict[uuid.UUID, list[Assignment]],
        role_permissions: dict[uuid.UUID, frozenset[str]],
    ) -> None:
        self._users = users
        self._assignments = assignments
        self._role_permissions = role_permissions

    async def get_user_by_subject(self, subject: str) -> FakeUser | None:
        return next((user for user in self._users if user.subject == subject), None)

    async def get_user_by_id(self, user_id: uuid.UUID) -> FakeUser | None:
        return next((user for user in self._users if user.id == user_id), None)

    async def list_assignments(self, user_id: uuid.UUID) -> list[Assignment]:
        return list(self._assignments.get(user_id, []))

    async def list_permissions(self, role_ids: Any) -> frozenset[str]:
        permissions: set[str] = set()
        for role_id in role_ids:
            permissions.update(self._role_permissions.get(role_id, frozenset()))
        return frozenset(permissions)


ADMIN_PERMISSIONS = frozenset(
    {"iam_user:read", "iam_user:manage", "iam_role:read", "iam_role:manage"}
)


def build_repository() -> FakeIamRepository:
    users = [
        FakeUser(ADMIN_ID, "dev-admin", "管理员", "admin@example.com", "ACTIVE"),
        FakeUser(APPLICANT_ID, "dev-applicant", "张申请", "applicant@example.com", "ACTIVE"),
        FakeUser(DISABLED_ID, "dev-disabled", "停用用户", "disabled@example.com", "DISABLED"),
    ]
    assignments = {
        ADMIN_ID: [
            Assignment(
                role_id=ADMIN_ROLE_ID,
                role_code="ADMIN",
                role_name="管理员",
                scope_type="ORG",
                org_id=HQ_ID,
                dept_id=None,
                org=HQ,
                dept=None,
            )
        ],
        APPLICANT_ID: [
            Assignment(
                role_id=APPLICANT_ROLE_ID,
                role_code="APPLICANT",
                role_name="申请人",
                scope_type="SELF",
                org_id=HQ_ID,
                dept_id=IT_ID,
                org=HQ,
                dept=IT,
            )
        ],
        DISABLED_ID: [],
    }
    return FakeIamRepository(
        users=users,
        assignments=assignments,
        role_permissions={
            ADMIN_ROLE_ID: ADMIN_PERMISSIONS,
            APPLICANT_ROLE_ID: frozenset(),
        },
    )


@pytest.fixture
def repository() -> FakeIamRepository:
    return build_repository()


@pytest.fixture
def hq_id() -> uuid.UUID:
    return HQ_ID


@pytest.fixture
def it_id() -> uuid.UUID:
    return IT_ID


@pytest.fixture
def auth_provider() -> LocalAuthProvider:
    return LocalAuthProvider(
        secret=TEST_SECRET,
        issuer=TEST_ISSUER,
        audience=TEST_AUDIENCE,
        leeway_seconds=0,
    )


@pytest.fixture
def make_token() -> Callable[..., str]:
    def _make(
        subject: str,
        *,
        issuer: str = TEST_ISSUER,
        audience: str = TEST_AUDIENCE,
        expires_in: int = 3600,
        secret: str = TEST_SECRET,
    ) -> str:
        now = int(time.time())
        claims = {
            "sub": subject,
            "iss": issuer,
            "aud": audience,
            "iat": now,
            "exp": now + expires_in,
        }
        return jwt.encode(claims, secret, algorithm="HS256")

    return _make


@pytest.fixture
def api_client(
    repository: FakeIamRepository,
    auth_provider: LocalAuthProvider,
) -> Iterator[TestClient]:
    app.dependency_overrides[get_auth_provider] = lambda: auth_provider
    app.dependency_overrides[get_iam_repository] = lambda: repository
    try:
        with TestClient(app) as client:
            yield client
    finally:
        app.dependency_overrides.pop(get_auth_provider, None)
        app.dependency_overrides.pop(get_iam_repository, None)
