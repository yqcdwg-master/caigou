"""安全审计服务单元测试：真实库落库、字段映射与失败降级。"""

from __future__ import annotations

import json
import logging
import uuid
from typing import Any

import asyncpg
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from caigou.platform.iam.security_audit import (
    ACTION_ACTION_DENIED,
    AGGREGATE_IAM_USER,
    REASON_MISSING_PERMISSION,
    SECURITY_AUDIT_WRITE_FAILED,
    DatabaseSecurityAuditSink,
    SecurityAuditEvent,
    record_security_audit,
)


def _event(**overrides: Any) -> SecurityAuditEvent:
    values: dict[str, Any] = {
        "action": ACTION_ACTION_DENIED,
        "reason": REASON_MISSING_PERMISSION,
        "actor_id": uuid.uuid4(),
        "aggregate_id": uuid.uuid4(),
        "trace_id": "trace-db",
        "path": "/api/v1/iam/users",
        "ip_address": "10.1.2.3",
    }
    values.update(overrides)
    return SecurityAuditEvent(**values)


async def test_database_sink_writes_expected_audit_row(
    migrated_database: str,
) -> None:
    engine = create_async_engine(migrated_database)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    sink = DatabaseSecurityAuditSink(session_factory=factory)
    event = _event(after_json={"params": ["orgId"]})

    try:
        await sink.write(event)
    finally:
        await engine.dispose()

    # 异步测试已在事件循环内，直接使用 asyncpg 读取，避免 asyncio.run 冲突。
    dsn = migrated_database.replace("postgresql+asyncpg://", "postgresql://", 1)
    connection = await asyncpg.connect(dsn)
    try:
        row = await connection.fetchrow(
            """
            SELECT action, actor_id, aggregate_type, aggregate_id, reason,
                   trace_id, ip_address, before_json, after_json
            FROM audit.audit_event
            """
        )
    finally:
        await connection.close()
    assert row["action"] == ACTION_ACTION_DENIED
    assert row["actor_id"] == event.actor_id
    assert row["aggregate_type"] == AGGREGATE_IAM_USER
    assert row["aggregate_id"] == event.aggregate_id
    assert row["reason"] == REASON_MISSING_PERMISSION
    assert row["trace_id"] == "trace-db"
    assert row["ip_address"] == "10.1.2.3"
    # asyncpg 默认以文本返回 JSONB，需解码后再比较。
    assert json.loads(row["before_json"]) is None
    assert json.loads(row["after_json"]) == {"params": ["orgId"]}


class _BrokenSessionFactory:
    """模拟审计数据库不可用。"""

    def __call__(self) -> AsyncSession:
        raise RuntimeError("audit store unavailable")


async def test_record_security_audit_failure_logs_and_swallows(
    caplog: Any,
) -> None:
    sink = DatabaseSecurityAuditSink(session_factory=_BrokenSessionFactory())

    with caplog.at_level(logging.ERROR, logger="caigou.security"):
        # 不得向上抛出，否则会改变原授权拒绝响应。
        await record_security_audit(sink, _event())

    failed = [
        record
        for record in caplog.records
        if getattr(record, "event", None) == SECURITY_AUDIT_WRITE_FAILED
    ]
    assert failed
    assert failed[0].action == ACTION_ACTION_DENIED
    assert failed[0].reason == REASON_MISSING_PERMISSION
    assert failed[0].traceId == "trace-db"
