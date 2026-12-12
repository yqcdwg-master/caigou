"""安全审计写入：授权拒绝、范围越权、禁用/未开通用户的独立短事务审计。

本模块不依赖 FastAPI；API 层负责从请求中提取 ``traceId``、路径和客户端 IP 后
构造 :class:`SecurityAuditEvent`。审计写入使用独立会话/事务，失败时只记录
``SECURITY_AUDIT_WRITE_FAILED`` 结构化错误日志，绝不改变原有拒绝响应或放行。

``before_json`` / ``after_json`` 只允许写入必要上下文（动作、路径、范围类型等），
严禁写入令牌、密码或完整 claims。结构化安全日志的脱敏由调用方保证。
"""

from __future__ import annotations

import logging
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Protocol
from uuid import UUID, uuid4

from sqlalchemy import DateTime, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from caigou.db.base import Base
from caigou.db.session import async_session_factory


security_logger = logging.getLogger("caigou.security")

# 审计 action。
ACTION_ACTION_DENIED = "AUTHZ_ACTION_DENIED"
ACTION_SCOPE_DENIED = "AUTHZ_SCOPE_DENIED"
ACTION_USER_DISABLED = "AUTH_USER_DISABLED"
ACTION_USER_NOT_PROVISIONED = "AUTH_USER_NOT_PROVISIONED"

# 固定短文本 reason。
REASON_MISSING_PERMISSION = "MISSING_PERMISSION"
REASON_CLIENT_SCOPE_OVERRIDE = "CLIENT_SCOPE_OVERRIDE"
REASON_OUT_OF_SCOPE = "OUT_OF_SCOPE"
REASON_USER_DISABLED = "USER_DISABLED"
REASON_USER_NOT_PROVISIONED = "USER_NOT_PROVISIONED"

AGGREGATE_IAM_USER = "IAM_USER"
AGGREGATE_SUPPLIER = "SUPPLIER"
AGGREGATE_BASE_DATA = "BASE_DATA"
AGGREGATE_FX_RATE_REFERENCE = "FX_RATE_REFERENCE"
NIL_UUID = UUID(int=0)

SECURITY_AUDIT_WRITE_FAILED = "SECURITY_AUDIT_WRITE_FAILED"


class AuditEvent(Base):
    """``audit.audit_event`` 映射；字段与迁移 0001 保持一致。"""

    __tablename__ = "audit_event"
    __table_args__ = ({"schema": "audit"},)

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True)
    trace_id: Mapped[str] = mapped_column(String(64), nullable=False)
    actor_id: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True), nullable=True)
    action: Mapped[str] = mapped_column(String(120), nullable=False)
    aggregate_type: Mapped[str] = mapped_column(String(80), nullable=False)
    aggregate_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    before_json: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    after_json: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    ip_address: Mapped[str | None] = mapped_column(String(64), nullable=True)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


@dataclass(frozen=True, slots=True)
class SecurityAuditEvent:
    """一条待写入的安全审计事件；字段刻意最小化以避免泄露敏感信息。"""

    action: str
    reason: str
    actor_id: UUID | None
    aggregate_id: UUID
    trace_id: str
    path: str
    ip_address: str | None = None
    aggregate_type: str = AGGREGATE_IAM_USER
    before_json: Mapping[str, Any] | None = None
    after_json: Mapping[str, Any] | None = None


class SecurityAuditSink(Protocol):
    """审计写入目标；测试可注入内存实现。"""

    async def write(self, event: SecurityAuditEvent) -> None: ...


class AsyncSessionFactory(Protocol):
    """最小会话工厂协议：调用返回一个异步会话（可作异步上下文管理器）。"""

    def __call__(self) -> AsyncSession: ...


class DatabaseSecurityAuditSink:
    """把审计事件写入现有 ``audit.audit_event`` 的默认实现。"""

    def __init__(
        self, session_factory: AsyncSessionFactory | None = None
    ) -> None:
        self._session_factory: AsyncSessionFactory = (
            session_factory if session_factory is not None else async_session_factory
        )

    async def write(self, event: SecurityAuditEvent) -> None:
        # 独立会话/事务：与请求事务解耦，请求回滚不影响审计落库。
        async with self._session_factory() as session:
            session.add(
                AuditEvent(
                    id=uuid4(),
                    trace_id=event.trace_id,
                    actor_id=event.actor_id,
                    action=event.action,
                    aggregate_type=event.aggregate_type,
                    aggregate_id=event.aggregate_id,
                    before_json=(
                        dict(event.before_json)
                        if event.before_json is not None
                        else None
                    ),
                    after_json=(
                        dict(event.after_json)
                        if event.after_json is not None
                        else None
                    ),
                    reason=event.reason,
                    ip_address=event.ip_address,
                )
            )
            await session.commit()


async def record_security_audit(
    sink: SecurityAuditSink,
    event: SecurityAuditEvent,
    *,
    logger: logging.Logger = security_logger,
) -> None:
    """写入审计；失败只记录结构化错误日志，不改变调用方的拒绝响应。"""

    try:
        await sink.write(event)
    except Exception:  # 审计失败绝不能影响授权拒绝结果
        logger.exception(
            SECURITY_AUDIT_WRITE_FAILED,
            extra={
                "event": SECURITY_AUDIT_WRITE_FAILED,
                "traceId": event.trace_id,
                "action": event.action,
                "reason": event.reason,
                "path": event.path,
                "ip": event.ip_address,
            },
        )


def resolve_client_ip(
    *,
    direct_ip: str | None,
    forwarded_for: str | None,
    trusted_proxy_count: int,
) -> str | None:
    """解析客户端 IP。

    默认使用直连地址；配置了可信代理层数时，从 ``X-Forwarded-For`` 右侧按可信
    代理数量回退取值，避免客户端伪造头部直接覆盖来源地址。
    """

    if trusted_proxy_count > 0 and forwarded_for:
        entries = [part.strip() for part in forwarded_for.split(",") if part.strip()]
        if len(entries) >= trusted_proxy_count:
            return entries[-trusted_proxy_count]
    return direct_ip or None
