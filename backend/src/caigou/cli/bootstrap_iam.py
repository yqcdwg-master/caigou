"""幂等写入 SPEC-02 基线角色与角色权限。

用法::

    uv run python -m caigou.cli.bootstrap_iam

命令只写 ``iam.role`` 和 ``iam.role_permission``，不写用户或开发数据。
"""

from __future__ import annotations

import asyncio
import sys
import uuid
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from caigou.db.session import async_session_factory
from caigou.platform.base import permissions as _base_permissions  # noqa: F401
from caigou.platform.iam.models import Role, RolePermission
from caigou.platform.iam.permissions import (
    baseline_role_permissions,
    ensure_registered_permissions,
)


@dataclass(frozen=True, slots=True)
class BaselineRole:
    code: str
    name: str
    role_type: str
    default_scope: str


BASELINE_ROLES: tuple[BaselineRole, ...] = (
    BaselineRole("APPLICANT", "申请人", "BUSINESS", "SELF"),
    BaselineRole("BUYER", "采购员", "BUSINESS", "ORG"),
    BaselineRole("PURCHASE_MANAGER", "采购负责人", "BUSINESS", "ORG"),
    BaselineRole("RECEIVER", "验收人", "BUSINESS", "ASSIGNED"),
    BaselineRole("FINANCE_CLERK", "财务状态登记人", "BUSINESS", "ORG"),
    BaselineRole("AUDITOR", "审计用户", "PLATFORM", "ALL_AUDIT"),
    BaselineRole("ADMIN", "管理员", "PLATFORM", "ORG"),
    BaselineRole("INTEGRATION", "集成账号", "INTEGRATION", "NONE"),
)


@dataclass(slots=True)
class BootstrapSummary:
    roles: int = 0
    roles_created: int = 0
    roles_updated: int = 0
    role_permissions: int = 0
    role_permissions_created: int = 0


def _desired_permissions() -> dict[str, tuple[str, ...]]:
    mapping = baseline_role_permissions()
    missing_roles = sorted(role.code for role in BASELINE_ROLES if role.code not in mapping)
    if missing_roles:
        raise ValueError(f"基线角色缺少权限映射: {', '.join(missing_roles)}")
    return {role.code: mapping[role.code] for role in BASELINE_ROLES}


async def bootstrap_iam(session: AsyncSession) -> BootstrapSummary:
    """在调用方事务内同步基线角色与权限，返回本次计数摘要。"""

    desired_permissions = _desired_permissions()
    ensure_registered_permissions(
        code for codes in desired_permissions.values() for code in codes
    )

    summary = BootstrapSummary(roles=len(BASELINE_ROLES))
    summary.role_permissions = sum(len(codes) for codes in desired_permissions.values())

    existing_roles = {
        role.code: role
        for role in (await session.execute(select(Role))).scalars().all()
    }

    for baseline in BASELINE_ROLES:
        role = existing_roles.get(baseline.code)
        if role is None:
            role = Role(
                id=uuid.uuid4(),
                code=baseline.code,
                name=baseline.name,
                role_type=baseline.role_type,
                default_scope=baseline.default_scope,
                status="ACTIVE",
            )
            session.add(role)
            existing_roles[baseline.code] = role
            summary.roles_created += 1
            continue

        changed = False
        if role.name != baseline.name:
            role.name = baseline.name
            changed = True
        if role.role_type != baseline.role_type:
            role.role_type = baseline.role_type
            changed = True
        if role.default_scope != baseline.default_scope:
            role.default_scope = baseline.default_scope
            changed = True
        if role.status != "ACTIVE":
            role.status = "ACTIVE"
            changed = True
        if changed:
            summary.roles_updated += 1

    await session.flush()

    existing_permissions = {
        (row.role_id, row.permission_code)
        for row in (await session.execute(select(RolePermission))).scalars().all()
    }
    # 数据库中已有的授权编码必须全部在注册表存在，否则拒绝继续写入。
    ensure_registered_permissions({code for _, code in existing_permissions})

    for role_code, codes in desired_permissions.items():
        role = existing_roles[role_code]
        for code in codes:
            key = (role.id, code)
            if key in existing_permissions:
                continue
            session.add(RolePermission(role_id=role.id, permission_code=code))
            existing_permissions.add(key)
            summary.role_permissions_created += 1

    await session.flush()
    return summary


def _format_summary(summary: BootstrapSummary) -> str:
    return (
        "bootstrap_iam: "
        f"roles={summary.roles} "
        f"roles_created={summary.roles_created} "
        f"roles_updated={summary.roles_updated} "
        f"role_permissions={summary.role_permissions} "
        f"role_permissions_created={summary.role_permissions_created}"
    )


async def _run() -> BootstrapSummary:
    async with async_session_factory() as session:
        async with session.begin():
            return await bootstrap_iam(session)


def main() -> int:
    try:
        summary = asyncio.run(_run())
    except Exception as exc:  # noqa: BLE001 - CLI 边界需要统一转成非零退出码
        print(f"bootstrap_iam 失败: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1

    print(_format_summary(summary))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
