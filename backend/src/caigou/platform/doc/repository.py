"""附件与扫描结果仓储。"""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from caigou.platform.doc.models import Attachment, FileScan


class DocRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    def add(self, attachment: Attachment) -> None:
        self._session.add(attachment)

    def add_scan(self, scan: FileScan) -> None:
        self._session.add(scan)

    async def get(
        self, attachment_id: uuid.UUID, *, for_update: bool = False
    ) -> Attachment | None:
        statement = select(Attachment).where(Attachment.id == attachment_id)
        if for_update:
            statement = statement.with_for_update()
        result = await self._session.execute(statement)
        return result.scalar_one_or_none()

    async def flush(self) -> None:
        await self._session.flush()

    async def commit(self) -> None:
        await self._session.commit()

    async def rollback(self) -> None:
        await self._session.rollback()
