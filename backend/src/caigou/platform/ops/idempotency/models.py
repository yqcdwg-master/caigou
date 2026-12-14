"""``ops.idempotency_key`` ORM 映射。

表结构由迁移 ``20261212_0001_foundation`` 创建，本模块只映射，不重复定义列。
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import Mapped, mapped_column

from caigou.db.base import Base


UUID_TYPE = postgresql.UUID(as_uuid=True)
JSON_TYPE = postgresql.JSONB(astext_type=Text())


class IdempotencyRecord(Base):
    """关键命令的幂等记录。"""

    __tablename__ = "idempotency_key"
    __table_args__ = (
        UniqueConstraint(
            "actor_id",
            "operation",
            "idempotency_key",
            name="uq_idempotency_scope",
        ),
        CheckConstraint(
            "status IN ('IN_PROGRESS', 'COMPLETED', 'FAILED')",
            name="status",
        ),
        {"schema": "ops"},
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID_TYPE, primary_key=True)
    actor_id: Mapped[uuid.UUID] = mapped_column(UUID_TYPE, nullable=False)
    operation: Mapped[str] = mapped_column(String(length=160), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(length=128), nullable=False)
    request_hash: Mapped[str] = mapped_column(String(length=64), nullable=False)
    status: Mapped[str] = mapped_column(
        String(length=32), nullable=False, server_default="IN_PROGRESS"
    )
    response_status: Mapped[int | None] = mapped_column(Integer, nullable=True)
    response_json: Mapped[dict[str, object] | None] = mapped_column(
        JSON_TYPE, nullable=True
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
