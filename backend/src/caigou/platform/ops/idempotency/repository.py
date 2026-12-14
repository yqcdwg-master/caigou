"""``ops.idempotency_key`` 仓储。

占位使用 PostgreSQL ``INSERT ... ON CONFLICT DO NOTHING``，由唯一约束
``uq_idempotency_scope`` 保证并发安全；冲突时返回已存在的记录。
"""

from __future__ import annotations

import uuid
from datetime import datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from caigou.platform.ops.idempotency.models import IdempotencyRecord


class IdempotencyRepository:
    """幂等记录的读写入口；调用方负责事务提交或回滚。"""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get(
        self,
        *,
        actor_id: UUID,
        operation: str,
        idempotency_key: str,
    ) -> IdempotencyRecord | None:
        stmt = select(IdempotencyRecord).where(
            IdempotencyRecord.actor_id == actor_id,
            IdempotencyRecord.operation == operation,
            IdempotencyRecord.idempotency_key == idempotency_key,
        )
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def reserve(
        self,
        *,
        actor_id: UUID,
        operation: str,
        idempotency_key: str,
        request_hash: str,
        expires_at: datetime,
    ) -> tuple[IdempotencyRecord, bool]:
        """占位；返回 ``(记录, 是否本次创建)``。"""

        stmt = (
            insert(IdempotencyRecord)
            .values(
                id=uuid.uuid4(),
                actor_id=actor_id,
                operation=operation,
                idempotency_key=idempotency_key,
                request_hash=request_hash,
                status="IN_PROGRESS",
                expires_at=expires_at,
            )
            .on_conflict_do_nothing(constraint="uq_idempotency_scope")
            .returning(IdempotencyRecord.id)
        )
        inserted_id = (await self._session.execute(stmt)).scalar_one_or_none()
        record = await self.get(
            actor_id=actor_id,
            operation=operation,
            idempotency_key=idempotency_key,
        )
        if record is None:
            raise RuntimeError("幂等占位失败且未读取到已有记录。")
        return record, inserted_id is not None
