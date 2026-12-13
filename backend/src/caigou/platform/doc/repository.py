"""附件与扫描结果仓储。"""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from caigou.platform.doc.models import Attachment, AttachmentLink, FileScan


class DocRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    def add(self, attachment: Attachment) -> None:
        self._session.add(attachment)

    def add_scan(self, scan: FileScan) -> None:
        self._session.add(scan)

    def add_link(self, link: AttachmentLink) -> None:
        self._session.add(link)

    async def get(
        self, attachment_id: uuid.UUID, *, for_update: bool = False
    ) -> Attachment | None:
        statement = select(Attachment).where(Attachment.id == attachment_id)
        if for_update:
            statement = statement.with_for_update()
        result = await self._session.execute(statement)
        return result.scalar_one_or_none()

    async def get_link(self, link_id: uuid.UUID) -> AttachmentLink | None:
        result = await self._session.execute(
            select(AttachmentLink).where(AttachmentLink.id == link_id)
        )
        return result.scalar_one_or_none()

    async def find_link(
        self,
        *,
        attachment_id: uuid.UUID,
        subject_type: str,
        subject_id: uuid.UUID,
        file_role: str,
    ) -> AttachmentLink | None:
        result = await self._session.execute(
            select(AttachmentLink).where(
                AttachmentLink.attachment_id == attachment_id,
                AttachmentLink.subject_type == subject_type,
                AttachmentLink.subject_id == subject_id,
                AttachmentLink.file_role == file_role,
            )
        )
        return result.scalar_one_or_none()

    async def find_subject_role_link(
        self, *, subject_type: str, subject_id: uuid.UUID, file_role: str
    ) -> AttachmentLink | None:
        result = await self._session.execute(
            select(AttachmentLink).where(
                AttachmentLink.subject_type == subject_type,
                AttachmentLink.subject_id == subject_id,
                AttachmentLink.file_role == file_role,
            )
        )
        return result.scalar_one_or_none()

    async def list_links(self, attachment_id: uuid.UUID) -> list[AttachmentLink]:
        result = await self._session.execute(
            select(AttachmentLink)
            .where(AttachmentLink.attachment_id == attachment_id)
            .order_by(AttachmentLink.created_at.asc())
        )
        return list(result.scalars().all())

    async def flush(self) -> None:
        await self._session.flush()

    async def commit(self) -> None:
        await self._session.commit()

    async def rollback(self) -> None:
        await self._session.rollback()
