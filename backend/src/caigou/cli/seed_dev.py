"""幂等写入开发组织、部门、用户、角色授权与数据范围。

用法::

    CAIGOU_ENVIRONMENT=local uv run python -m caigou.cli.seed_dev

生产环境（``CAIGOU_ENVIRONMENT=prod``/``production``）直接拒绝执行。本命令不保存
Dex 密码或任何令牌；开发密码由 Dex 配置决定。
"""

from __future__ import annotations

import asyncio
import sys
import uuid
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from caigou.core.config import get_settings
from caigou.platform.iam.models import AppUser, Department, Organization, Role, UserRole


PRODUCTION_ENVIRONMENTS = frozenset({"prod", "production"})


@dataclass(frozen=True, slots=True)
class SeedOrganization:
    code: str
    name: str


@dataclass(frozen=True, slots=True)
class SeedDepartment:
    org_code: str
    code: str
    name: str


@dataclass(frozen=True, slots=True)
class SeedUser:
    subject: str
    email: str
    display_name: str
    role_code: str
    scope_type: str
    org_code: str | None
    dept_code: str | None
    status: str = "ACTIVE"


SEED_ORGANIZATIONS: tuple[SeedOrganization, ...] = (
    SeedOrganization("ORG-HQ", "总部"),
    SeedOrganization("ORG2", "第二公司"),
)

SEED_DEPARTMENTS: tuple[SeedDepartment, ...] = (
    SeedDepartment("ORG-HQ", "HQ-IT", "总部 IT 部"),
    SeedDepartment("ORG-HQ", "HQ-FIN", "总部财务部"),
    SeedDepartment("ORG2", "ORG2-IT", "第二公司 IT 部"),
)

SEED_USERS: tuple[SeedUser, ...] = (
    SeedUser(
        "dev-applicant",
        "applicant@example.com",
        "张申请",
        "APPLICANT",
        "SELF",
        "ORG-HQ",
        "HQ-IT",
    ),
    SeedUser(
        "dev-applicant-2",
        "applicant2@example.com",
        "李申请",
        "APPLICANT",
        "SELF",
        "ORG2",
        "ORG2-IT",
    ),
    SeedUser("dev-buyer", "buyer@example.com", "王采购", "BUYER", "ORG", "ORG-HQ", None),
    SeedUser(
        "dev-dept-buyer",
        "deptbuyer@example.com",
        "赵采购",
        "BUYER",
        "DEPT",
        "ORG-HQ",
        "HQ-IT",
    ),
    SeedUser(
        "dev-manager",
        "manager@example.com",
        "孙负责",
        "PURCHASE_MANAGER",
        "ORG",
        "ORG-HQ",
        None,
    ),
    SeedUser(
        "dev-manager-2",
        "manager2@example.com",
        "周负责",
        "PURCHASE_MANAGER",
        "ORG",
        "ORG-HQ",
        None,
    ),
    SeedUser(
        "dev-receiver",
        "receiver@example.com",
        "吴验收",
        "RECEIVER",
        "SELF",
        "ORG-HQ",
        "HQ-IT",
    ),
    SeedUser(
        "dev-finance",
        "finance@example.com",
        "郑财务",
        "FINANCE_CLERK",
        "ORG",
        "ORG-HQ",
        None,
    ),
    SeedUser(
        "dev-auditor",
        "auditor@example.com",
        "钱审计",
        "AUDITOR",
        "ALL_AUDIT",
        None,
        None,
    ),
    SeedUser("dev-admin", "admin@example.com", "管理员", "ADMIN", "ORG", "ORG-HQ", None),
    SeedUser(
        "dev-disabled",
        "disabled@example.com",
        "停用用户",
        "APPLICANT",
        "SELF",
        "ORG-HQ",
        "HQ-IT",
        "DISABLED",
    ),
)


@dataclass(slots=True)
class SeedSummary:
    organizations: int = 0
    organizations_created: int = 0
    departments: int = 0
    departments_created: int = 0
    users: int = 0
    users_created: int = 0
    user_roles: int = 0
    user_roles_created: int = 0


def _validate_seed_definition() -> None:
    """在连接数据库前校验种子形状，避免写入非法授权。"""

    org_codes = {org.code for org in SEED_ORGANIZATIONS}
    department_keys: set[tuple[str, str]] = set()
    for department in SEED_DEPARTMENTS:
        if department.org_code not in org_codes:
            raise ValueError(
                f"部门 {department.code} 引用了不存在的组织 {department.org_code}"
            )
        key = (department.org_code, department.code)
        if key in department_keys:
            raise ValueError(f"部门编码重复: {key}")
        department_keys.add(key)

    subjects: set[str] = set()
    emails: set[str] = set()
    for user in SEED_USERS:
        if user.subject in subjects:
            raise ValueError(f"用户 subject 重复: {user.subject}")
        if user.email in emails:
            raise ValueError(f"用户邮箱重复: {user.email}")
        subjects.add(user.subject)
        emails.add(user.email)

        if user.status not in {"ACTIVE", "DISABLED"}:
            raise ValueError(f"用户 {user.subject} 状态非法: {user.status}")

        if user.scope_type == "SELF":
            if user.dept_code is not None and user.org_code is None:
                raise ValueError(f"用户 {user.subject} 的部门缺少组织")
        elif user.scope_type == "DEPT":
            if user.org_code is None or user.dept_code is None:
                raise ValueError(f"用户 {user.subject} 的 DEPT 范围必须包含组织和部门")
        elif user.scope_type == "ORG":
            if user.org_code is None or user.dept_code is not None:
                raise ValueError(f"用户 {user.subject} 的 ORG 范围只能包含组织")
        elif user.scope_type == "ALL_AUDIT":
            if user.org_code is not None or user.dept_code is not None:
                raise ValueError(f"用户 {user.subject} 的 ALL_AUDIT 范围不能绑定组织或部门")
        else:
            raise ValueError(f"用户 {user.subject} 的范围类型非法: {user.scope_type}")

        if user.dept_code is not None:
            key = (user.org_code or "", user.dept_code)
            if key not in department_keys:
                raise ValueError(
                    f"用户 {user.subject} 引用了不存在的部门 {key[0]}/{key[1]}"
                )


async def seed_dev(session: AsyncSession) -> SeedSummary:
    """在调用方事务内同步开发种子数据，返回本次计数摘要。"""

    _validate_seed_definition()
    summary = SeedSummary(
        organizations=len(SEED_ORGANIZATIONS),
        departments=len(SEED_DEPARTMENTS),
        users=len(SEED_USERS),
        user_roles=len(SEED_USERS),
    )

    organizations = {
        org.code: org
        for org in (await session.execute(select(Organization))).scalars().all()
    }
    for seed_org in SEED_ORGANIZATIONS:
        org = organizations.get(seed_org.code)
        if org is None:
            org = Organization(
                id=uuid.uuid4(),
                code=seed_org.code,
                name=seed_org.name,
                status="ACTIVE",
            )
            session.add(org)
            organizations[seed_org.code] = org
            summary.organizations_created += 1
        elif org.name != seed_org.name:
            org.name = seed_org.name

    await session.flush()

    departments = {
        (department.org_id, department.code): department
        for department in (await session.execute(select(Department))).scalars().all()
    }
    for seed_department in SEED_DEPARTMENTS:
        org = organizations[seed_department.org_code]
        department_key = (org.id, seed_department.code)
        department = departments.get(department_key)
        if department is None:
            department = Department(
                id=uuid.uuid4(),
                org_id=org.id,
                code=seed_department.code,
                name=seed_department.name,
                status="ACTIVE",
            )
            session.add(department)
            departments[department_key] = department
            summary.departments_created += 1
        elif department.name != seed_department.name:
            department.name = seed_department.name

    await session.flush()

    users = {
        user.subject: user
        for user in (await session.execute(select(AppUser))).scalars().all()
    }
    for seed_user in SEED_USERS:
        user = users.get(seed_user.subject)
        if user is None:
            user = AppUser(
                id=uuid.uuid4(),
                subject=seed_user.subject,
                display_name=seed_user.display_name,
                email=seed_user.email,
                status=seed_user.status,
            )
            session.add(user)
            users[seed_user.subject] = user
            summary.users_created += 1
        else:
            if user.display_name != seed_user.display_name:
                user.display_name = seed_user.display_name
            if user.email != seed_user.email:
                user.email = seed_user.email
            if user.status != seed_user.status:
                user.status = seed_user.status

    await session.flush()

    required_role_codes = sorted({user.role_code for user in SEED_USERS})
    roles = {
        role.code: role
        for role in (
            await session.execute(select(Role).where(Role.code.in_(required_role_codes)))
        )
        .scalars()
        .all()
    }
    missing_roles = sorted(set(required_role_codes).difference(roles))
    if missing_roles:
        raise ValueError(
            "缺少基线角色，请先执行 python -m caigou.cli.bootstrap_iam: "
            + ", ".join(missing_roles)
        )

    user_roles = {
        (
            assignment.user_id,
            assignment.role_id,
            assignment.org_id,
            assignment.dept_id,
        ): assignment
        for assignment in (await session.execute(select(UserRole))).scalars().all()
    }
    for seed_user in SEED_USERS:
        user = users[seed_user.subject]
        role = roles[seed_user.role_code]
        org_code = seed_user.org_code
        dept_code = seed_user.dept_code
        org_id: uuid.UUID | None = (
            organizations[org_code].id if org_code is not None else None
        )
        dept_id: uuid.UUID | None = None
        if dept_code is not None:
            if org_id is None:
                raise ValueError(f"用户 {seed_user.subject} 的部门缺少组织")
            department = departments[(org_id, dept_code)]
            if department.org_id != org_id:
                raise ValueError(
                    f"用户 {seed_user.subject} 的部门与授权组织不一致"
                )
            dept_id = department.id

        assignment_key = (user.id, role.id, org_id, dept_id)
        assignment = user_roles.get(assignment_key)
        if assignment is None:
            assignment = UserRole(
                id=uuid.uuid4(),
                user_id=user.id,
                role_id=role.id,
                org_id=org_id,
                dept_id=dept_id,
                scope_type=seed_user.scope_type,
                status="ACTIVE",
            )
            session.add(assignment)
            user_roles[assignment_key] = assignment
            summary.user_roles_created += 1
        else:
            if assignment.scope_type != seed_user.scope_type:
                assignment.scope_type = seed_user.scope_type
            if assignment.status != "ACTIVE":
                assignment.status = "ACTIVE"

    await session.flush()
    return summary


def _format_summary(summary: SeedSummary) -> str:
    return (
        "seed_dev: "
        f"organizations={summary.organizations} "
        f"organizations_created={summary.organizations_created} "
        f"departments={summary.departments} "
        f"departments_created={summary.departments_created} "
        f"users={summary.users} "
        f"users_created={summary.users_created} "
        f"user_roles={summary.user_roles} "
        f"user_roles_created={summary.user_roles_created}"
    )


async def _run() -> SeedSummary:
    from caigou.db.session import async_session_factory

    async with async_session_factory() as session:
        async with session.begin():
            return await seed_dev(session)


def main() -> int:
    environment = get_settings().environment.strip().lower()
    if environment in PRODUCTION_ENVIRONMENTS:
        print(
            f"seed_dev 拒绝在 environment={environment} 下执行；"
            "开发种子不得写入生产库。",
            file=sys.stderr,
        )
        return 2

    try:
        summary = asyncio.run(_run())
    except Exception as exc:  # noqa: BLE001 - CLI 边界需要统一转成非零退出码
        print(f"seed_dev 失败: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1

    print(_format_summary(summary))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
