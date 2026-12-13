"""``audit.audit_event`` 查询仓储。"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from sqlalchemy import Select, func, select, tuple_
from sqlalchemy.ext.asyncio import AsyncSession

from caigou.platform.audit.cursor import AuditCursor
from caigou.platform.iam.security_audit import AuditEvent


@dataclass(frozen=True, slots=True)
class AuditQuery:
    aggregate_type: str | None = None
    aggregate_id: uuid.UUID | None = None
    actor_id: uuid.UUID | None = None
    action: str | None = None
    occurred_from: datetime | None = None
    occurred_to: datetime | None = None
    limit: int = 50
    cursor: AuditCursor | None = None


def _apply_filters(statement: Select[Any], query: AuditQuery) -> Select[Any]:
    if query.aggregate_type is not None:
        statement = statement.where(AuditEvent.aggregate_type == query.aggregate_type)
    if query.aggregate_id is not None:
        statement = statement.where(AuditEvent.aggregate_id == query.aggregate_id)
    if query.actor_id is not None:
        statement = statement.where(AuditEvent.actor_id == query.actor_id)
    if query.action is not None:
        statement = statement.where(AuditEvent.action == query.action)
    if query.occurred_from is not None:
        statement = statement.where(AuditEvent.occurred_at >= query.occurred_from)
    if query.occurred_to is not None:
        statement = statement.where(AuditEvent.occurred_at <= query.occurred_to)
    if query.cursor is not None:
        statement = statement.where(
            tuple_(AuditEvent.occurred_at, AuditEvent.id)
            < tuple_(query.cursor.occurred_at, query.cursor.event_id)
        )
    return statement


class AuditRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_events(self, query: AuditQuery) -> list[AuditEvent]:
        statement = _apply_filters(select(AuditEvent), query)
        statement = statement.order_by(
            AuditEvent.occurred_at.desc(), AuditEvent.id.desc()
        ).limit(query.limit + 1)
        result = await self._session.execute(statement)
        return list(result.scalars().all())

    async def count_events(self, query: AuditQuery) -> int:
        statement = _apply_filters(select(func.count()).select_from(AuditEvent), query)
        result = await self._session.execute(statement)
        return int(result.scalar_one())
