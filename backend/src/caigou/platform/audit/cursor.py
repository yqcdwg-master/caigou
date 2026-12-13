"""审计查询游标编码。"""

from __future__ import annotations

import base64
import binascii
import json
import uuid
from dataclasses import dataclass
from datetime import datetime


class InvalidCursorError(ValueError):
    """游标损坏或格式不合法。"""


@dataclass(frozen=True, slots=True)
class AuditCursor:
    occurred_at: datetime
    event_id: uuid.UUID


def encode_cursor(cursor: AuditCursor) -> str:
    payload = json.dumps(
        {
            "occurredAt": cursor.occurred_at.isoformat(),
            "id": str(cursor.event_id),
        },
        separators=(",", ":"),
    ).encode("utf-8")
    return base64.urlsafe_b64encode(payload).decode("ascii").rstrip("=")


def decode_cursor(value: str) -> AuditCursor:
    if not value:
        raise InvalidCursorError("cursor 不能为空")
    padding = "=" * (-len(value) % 4)
    try:
        raw = base64.urlsafe_b64decode(value + padding)
        payload = json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError, binascii.Error) as exc:
        raise InvalidCursorError("cursor 格式不合法") from exc
    if not isinstance(payload, dict):
        raise InvalidCursorError("cursor 格式不合法")
    occurred_at_raw = payload.get("occurredAt")
    event_id_raw = payload.get("id")
    if not isinstance(occurred_at_raw, str) or not isinstance(event_id_raw, str):
        raise InvalidCursorError("cursor 缺少必要字段")
    try:
        occurred_at = datetime.fromisoformat(occurred_at_raw)
        event_id = uuid.UUID(event_id_raw)
    except ValueError as exc:
        raise InvalidCursorError("cursor 字段不合法") from exc
    if occurred_at.tzinfo is None:
        raise InvalidCursorError("cursor 时间必须包含时区")
    return AuditCursor(occurred_at=occurred_at, event_id=event_id)
