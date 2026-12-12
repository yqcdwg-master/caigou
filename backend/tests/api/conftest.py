from __future__ import annotations

import time
import uuid
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

import httpx
import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from caigou.api.auth import (
    get_auth_provider,
    get_current_principal,
    get_iam_repository,
    get_security_audit_sink,
)
from caigou.db.session import get_session
from caigou.main import app
from caigou.platform.iam.models import Organization
from caigou.platform.iam.principal import Principal
from caigou.platform.iam.providers.local import LocalAuthProvider
from caigou.platform.iam.repository import (
    Assignment,
    DepartmentRef,
    OrganizationRef,
    UserListQuery,
    UserSummaryRow,
)
from caigou.platform.iam.scope import ALL_AUDIT, DEPT, ORG, SELF
from caigou.platform.iam.security_audit import SecurityAuditEvent


TEST_SECRET = "unit-test-local-jwt-key-0123456789abcdef"
TEST_ISSUER = "http://test-issuer.local"
TEST_AUDIENCE = "caigou-web"

CREATED_AT = datetime(2026, 12, 12, 10, 30, tzinfo=UTC)

HQ_ID = uuid.UUID("00000000-0000-0000-0000-0000000000a1")
ORG2_ID = uuid.UUID("00000000-0000-0000-0000-0000000000a2")
IT_ID = uuid.UUID("00000000-0000-0000-0000-0000000000b1")
FIN_ID = uuid.UUID("00000000-0000-0000-0000-0000000000b2")
ORG2_IT_ID = uuid.UUID("00000000-0000-0000-0000-0000000000b3")

ADMIN_ID = uuid.UUID("00000000-0000-0000-0000-000000000001")
APPLICANT_ID = uuid.UUID("00000000-0000-0000-0000-000000000002")
DISABLED_ID = uuid.UUID("00000000-0000-0000-0000-000000000003")
APPLICANT2_ID = uuid.UUID("00000000-0000-0000-0000-000000000004")
DEPT_BUYER_ID = uuid.UUID("00000000-0000-0000-0000-000000000005")
ORG_BUYER_ID = uuid.UUID("00000000-0000-0000-0000-000000000006")
AUDITOR_ID = uuid.UUID("00000000-0000-0000-0000-000000000007")
SELF_READER_ID = uuid.UUID("00000000-0000-0000-0000-000000000008")
FIN_USER_ID = uuid.UUID("00000000-0000-0000-0000-000000000009")
ORG2_BUYER_ID = uuid.UUID("00000000-0000-0000-0000-00000000000a")

ADMIN_ROLE_ID = uuid.UUID("00000000-0000-0000-0000-0000000000c1")
APPLICANT_ROLE_ID = uuid.UUID("00000000-0000-0000-0000-0000000000c2")
BUYER_ROLE_ID = uuid.UUID("00000000-0000-0000-0000-0000000000c3")
AUDITOR_ROLE_ID = uuid.UUID("00000000-0000-0000-0000-0000000000c4")
SELF_READER_ROLE_ID = uuid.UUID("00000000-0000-0000-0000-0000000000c5")

HQ = OrganizationRef(id=HQ_ID, code="ORG-HQ", name="总部", status="ACTIVE")
ORG2 = OrganizationRef(id=ORG2_ID, code="ORG2", name="第二公司", status="ACTIVE")
IT = DepartmentRef(
    id=IT_ID, org_id=HQ_ID, code="HQ-IT", name="总部 IT 部", status="ACTIVE"
)
FIN = DepartmentRef(
    id=FIN_ID, org_id=HQ_ID, code="HQ-FIN", name="总部财务部", status="ACTIVE"
)
ORG2_IT = DepartmentRef(
    id=ORG2_IT_ID,
    org_id=ORG2_ID,
    code="ORG2-IT",
    name="第二公司 IT 部",
    status="ACTIVE",
)


@dataclass(slots=True)
class FakeUser:
    id: uuid.UUID
    subject: str
    display_name: str
    email: str
    status: str
    created_at: datetime = field(default=CREATED_AT)
    updated_at: datetime = field(default=CREATED_AT)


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

    def _effective_assignments(self, user_id: uuid.UUID) -> list[Assignment]:
        return [
            assignment
            for assignment in self._assignments.get(user_id, [])
            if assignment.is_effective
        ]

    def _visible_users(self, principal: Principal) -> list[FakeUser]:
        scopes = set(principal.scope_types)
        if not scopes:
            return []
        if ALL_AUDIT in scopes:
            return list(self._users)
        visible: list[FakeUser] = []
        for user in self._users:
            assignments = self._effective_assignments(user.id)
            if SELF in scopes and user.id == principal.user_id:
                visible.append(user)
            elif DEPT in scopes and any(
                assignment.dept_id in principal.dept_ids
                for assignment in assignments
            ):
                visible.append(user)
            elif ORG in scopes and any(
                assignment.org_id in principal.org_ids
                for assignment in assignments
            ):
                visible.append(user)
        return visible

    def _summary(self, user: FakeUser) -> UserSummaryRow:
        assignments = self._effective_assignments(user.id)
        roles = sorted({assignment.role_code for assignment in assignments})
        org_ids = sorted(
            {
                assignment.org_id
                for assignment in assignments
                if assignment.org_id is not None
            },
            key=str,
        )
        dept_ids = sorted(
            {
                assignment.dept_id
                for assignment in assignments
                if assignment.dept_id is not None
            },
            key=str,
        )
        return UserSummaryRow(
            id=user.id,
            display_name=user.display_name,
            email=user.email,
            status=user.status,
            roles=tuple(roles),
            org_ids=tuple(org_ids),
            dept_ids=tuple(dept_ids),
        )

    async def search_users(
        self, principal: Principal, query: UserListQuery
    ) -> tuple[list[UserSummaryRow], int]:
        users = self._visible_users(principal)
        if query.status is not None:
            users = [user for user in users if user.status == query.status]
        if query.q is not None:
            needle = query.q.casefold()
            users = [
                user
                for user in users
                if needle in user.display_name.casefold()
                or needle in user.email.casefold()
            ]

        key_by_field: dict[str, Callable[[FakeUser], Any]] = {
            "displayName": lambda user: user.display_name,
            "email": lambda user: user.email,
            "status": lambda user: user.status,
            "createdAt": lambda user: user.created_at,
        }
        sort_key = key_by_field[query.sort_field]
        users = sorted(users, key=lambda user: str(user.id))
        users = sorted(users, key=sort_key, reverse=query.sort_desc)

        total = len(users)
        start = query.page * query.size
        page_users = users[start : start + query.size]
        return [self._summary(user) for user in page_users], total

    async def user_in_scope(self, principal: Principal, user_id: uuid.UUID) -> bool:
        return any(user.id == user_id for user in self._visible_users(principal))

    def set_user_status(self, subject: str, status: str) -> None:
        for user in self._users:
            if user.subject == subject:
                user.status = status
                return
        raise AssertionError(f"unknown subject: {subject}")


ADMIN_PERMISSIONS = frozenset(
    {"iam_user:read", "iam_user:manage", "iam_role:read", "iam_role:manage"}
)
READ_ONLY = frozenset({"iam_user:read"})


def _assignment(
    role_id: uuid.UUID,
    role_code: str,
    role_name: str,
    scope_type: str,
    *,
    org: OrganizationRef | None,
    dept: DepartmentRef | None,
) -> Assignment:
    return Assignment(
        role_id=role_id,
        role_code=role_code,
        role_name=role_name,
        scope_type=scope_type,
        org_id=org.id if org is not None else None,
        dept_id=dept.id if dept is not None else None,
        org=org,
        dept=dept,
    )


def build_repository() -> FakeIamRepository:
    users = [
        FakeUser(ADMIN_ID, "dev-admin", "管理员", "admin@example.com", "ACTIVE"),
        FakeUser(
            APPLICANT_ID,
            "dev-applicant",
            "张申请",
            "applicant@example.com",
            "ACTIVE",
        ),
        FakeUser(
            DISABLED_ID,
            "dev-disabled",
            "停用用户",
            "disabled@example.com",
            "DISABLED",
        ),
        FakeUser(
            APPLICANT2_ID,
            "dev-applicant-2",
            "李申请",
            "applicant2@example.com",
            "ACTIVE",
        ),
        FakeUser(
            DEPT_BUYER_ID,
            "dev-dept-buyer",
            "赵采购",
            "deptbuyer@example.com",
            "ACTIVE",
        ),
        FakeUser(
            ORG_BUYER_ID,
            "dev-org-buyer",
            "王采购",
            "orgbuyer@example.com",
            "ACTIVE",
        ),
        FakeUser(
            AUDITOR_ID, "dev-auditor", "钱审计", "auditor@example.com", "ACTIVE"
        ),
        FakeUser(
            SELF_READER_ID,
            "dev-self-reader",
            "孙本人",
            "selfreader@example.com",
            "ACTIVE",
        ),
        FakeUser(FIN_USER_ID, "dev-fin-user", "周财务", "fin@example.com", "ACTIVE"),
        FakeUser(
            ORG2_BUYER_ID,
            "dev-org2-buyer",
            "吴二采",
            "org2buyer@example.com",
            "ACTIVE",
        ),
    ]
    assignments = {
        ADMIN_ID: [
            _assignment(ADMIN_ROLE_ID, "ADMIN", "管理员", ORG, org=HQ, dept=None)
        ],
        APPLICANT_ID: [
            _assignment(
                APPLICANT_ROLE_ID, "APPLICANT", "申请人", SELF, org=HQ, dept=IT
            )
        ],
        DISABLED_ID: [
            _assignment(
                APPLICANT_ROLE_ID, "APPLICANT", "申请人", SELF, org=HQ, dept=IT
            )
        ],
        APPLICANT2_ID: [
            _assignment(
                APPLICANT_ROLE_ID,
                "APPLICANT",
                "申请人",
                SELF,
                org=ORG2,
                dept=ORG2_IT,
            )
        ],
        DEPT_BUYER_ID: [
            _assignment(BUYER_ROLE_ID, "BUYER", "采购员", DEPT, org=HQ, dept=IT)
        ],
        ORG_BUYER_ID: [
            _assignment(BUYER_ROLE_ID, "BUYER", "采购员", ORG, org=HQ, dept=None)
        ],
        AUDITOR_ID: [
            _assignment(
                AUDITOR_ROLE_ID, "AUDITOR", "审计用户", ALL_AUDIT, org=None, dept=None
            )
        ],
        SELF_READER_ID: [
            _assignment(
                SELF_READER_ROLE_ID,
                "SELF_READER",
                "本人查看",
                SELF,
                org=HQ,
                dept=IT,
            )
        ],
        FIN_USER_ID: [
            _assignment(BUYER_ROLE_ID, "BUYER", "采购员", DEPT, org=HQ, dept=FIN)
        ],
        ORG2_BUYER_ID: [
            _assignment(BUYER_ROLE_ID, "BUYER", "采购员", ORG, org=ORG2, dept=None)
        ],
    }
    return FakeIamRepository(
        users=users,
        assignments=assignments,
        role_permissions={
            ADMIN_ROLE_ID: ADMIN_PERMISSIONS,
            APPLICANT_ROLE_ID: frozenset(),
            BUYER_ROLE_ID: READ_ONLY,
            AUDITOR_ROLE_ID: READ_ONLY,
            SELF_READER_ROLE_ID: READ_ONLY,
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
def org2_id() -> uuid.UUID:
    return ORG2_ID


@pytest.fixture
def user_ids() -> dict[str, uuid.UUID]:
    return {
        "admin": ADMIN_ID,
        "applicant": APPLICANT_ID,
        "disabled": DISABLED_ID,
        "applicant2": APPLICANT2_ID,
        "dept_buyer": DEPT_BUYER_ID,
        "org_buyer": ORG_BUYER_ID,
        "auditor": AUDITOR_ID,
        "self_reader": SELF_READER_ID,
        "fin_user": FIN_USER_ID,
        "org2_buyer": ORG2_BUYER_ID,
    }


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
        extra_claims: dict[str, Any] | None = None,
    ) -> str:
        now = int(time.time())
        claims: dict[str, Any] = {
            "sub": subject,
            "iss": issuer,
            "aud": audience,
            "iat": now,
            "exp": now + expires_in,
        }
        if extra_claims:
            claims.update(extra_claims)
        return jwt.encode(claims, secret, algorithm="HS256")

    return _make


class RecordingSecurityAuditSink:
    """API 测试用内存审计目标，避免依赖真实数据库。"""

    def __init__(self) -> None:
        self.events: list[SecurityAuditEvent] = []

    async def write(self, event: SecurityAuditEvent) -> None:
        self.events.append(event)


class FailingSecurityAuditSink:
    """模拟审计存储不可用；用于验证原错误响应不被改变。"""

    async def write(self, event: SecurityAuditEvent) -> None:
        raise RuntimeError("audit store unavailable")


@pytest.fixture
def audit_sink() -> RecordingSecurityAuditSink:
    return RecordingSecurityAuditSink()


@pytest.fixture
def failing_audit_sink() -> FailingSecurityAuditSink:
    return FailingSecurityAuditSink()


@pytest.fixture
def api_client(
    repository: FakeIamRepository,
    auth_provider: LocalAuthProvider,
    audit_sink: RecordingSecurityAuditSink,
) -> Iterator[TestClient]:
    app.dependency_overrides[get_auth_provider] = lambda: auth_provider
    app.dependency_overrides[get_iam_repository] = lambda: repository
    app.dependency_overrides[get_security_audit_sink] = lambda: audit_sink
    try:
        with TestClient(app) as client:
            yield client
    finally:
        app.dependency_overrides.pop(get_auth_provider, None)
        app.dependency_overrides.pop(get_iam_repository, None)
        app.dependency_overrides.pop(get_security_audit_sink, None)


@pytest.fixture
async def base_session_factory(migrated_database: str) -> Any:
    """为 SPEC-03 API 测试提供真实 PostgreSQL 会话，并写入开发组织。"""

    engine = create_async_engine(migrated_database)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as session:
        async with session.begin():
            session.add_all(
                [
                    Organization(
                        id=HQ_ID, code="ORG-HQ", name="总部", status="ACTIVE"
                    ),
                    Organization(
                        id=ORG2_ID, code="ORG2", name="第二公司", status="ACTIVE"
                    ),
                ]
            )
    try:
        yield factory
    finally:
        await engine.dispose()


@pytest.fixture
async def base_api_client(
    base_session_factory: Any,
    audit_sink: RecordingSecurityAuditSink,
) -> Any:
    async def override_session() -> Any:
        async with base_session_factory() as session:
            yield session

    app.dependency_overrides[get_session] = override_session
    app.dependency_overrides[get_security_audit_sink] = lambda: audit_sink
    transport = httpx.ASGITransport(app=app)
    try:
        async with httpx.AsyncClient(
            transport=transport, base_url="http://test"
        ) as client:
            yield client
    finally:
        app.dependency_overrides.pop(get_session, None)
        app.dependency_overrides.pop(get_security_audit_sink, None)


@pytest.fixture
def as_principal() -> Iterator[Any]:
    def _set(principal: Principal) -> None:
        app.dependency_overrides[get_current_principal] = lambda: principal

    yield _set
    app.dependency_overrides.pop(get_current_principal, None)
