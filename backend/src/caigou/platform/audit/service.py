"""审计查询、CSV 导出和导出留痕。"""

from __future__ import annotations

import csv
import io
import json
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime

from caigou.platform.audit.cursor import (
    AuditCursor,
    InvalidCursorError,
    decode_cursor,
    encode_cursor,
)
from caigou.platform.audit.repository import AuditQuery, AuditRepository
from caigou.platform.iam.principal import Principal
from caigou.platform.iam.security_audit import (
    AuditEvent,
    SecurityAuditEvent,
    SecurityAuditSink,
    record_security_audit,
)


ACTION_AUDIT_EXPORTED = "audit.exported"
AGGREGATE_AUDIT = "AUDIT"

CSV_COLUMNS = (
    "occurredAt",
    "traceId",
    "actorId",
    "action",
    "aggregateType",
    "aggregateId",
    "reason",
    "beforeJson",
    "afterJson",
)


class AuditValidationError(ValueError):
    def __init__(self, field: str, message: str) -> None:
        super().__init__(message)
        self.field = field
        self.message = message


class ExportTooLargeError(RuntimeError):
    def __init__(self, row_count: int, max_rows: int) -> None:
        super().__init__("导出行数超过上限")
        self.row_count = row_count
        self.max_rows = max_rows


@dataclass(frozen=True, slots=True)
class AuditRequestContext:
    trace_id: str
    ip_address: str | None
    path: str


@dataclass(frozen=True, slots=True)
class AuditQueryInput:
    aggregate_type: str | None = None
    aggregate_id: uuid.UUID | None = None
    actor_id: uuid.UUID | None = None
    action: str | None = None
    occurred_from: datetime | None = None
    occurred_to: datetime | None = None
    limit: int | None = None
    cursor: str | None = None


@dataclass(frozen=True, slots=True)
class AuditEventView:
    id: uuid.UUID
    trace_id: str
    actor_id: uuid.UUID | None
    action: str
    aggregate_type: str
    aggregate_id: uuid.UUID
    before_json: dict[str, object] | None
    after_json: dict[str, object] | None
    reason: str | None
    ip_address: str | None
    occurred_at: datetime


class AuditService:
    def __init__(
        self,
        repository: AuditRepository,
        sink: SecurityAuditSink,
        *,
        default_limit: int,
        max_limit: int,
        export_max_rows: int,
    ) -> None:
        self._repo = repository
        self._sink = sink
        self._default_limit = default_limit
        self._max_limit = max_limit
        self._export_max_rows = export_max_rows

    async def list_events(
        self, query_input: AuditQueryInput
    ) -> tuple[list[AuditEventView], str | None]:
        query = self._normalize(query_input, with_pagination=True)
        rows = await self._repo.list_events(query)
        has_more = len(rows) > query.limit
        page = rows[: query.limit]
        next_cursor = None
        if has_more and page:
            last = page[-1]
            next_cursor = encode_cursor(
                AuditCursor(occurred_at=last.occurred_at, event_id=last.id)
            )
        return [_view(row) for row in page], next_cursor

    async def export_csv(
        self,
        query_input: AuditQueryInput,
        principal: Principal,
        context: AuditRequestContext,
    ) -> tuple[str, int]:
        query = self._normalize(query_input, with_pagination=False)
        count = await self._repo.count_events(query)
        if count > self._export_max_rows:
            raise ExportTooLargeError(count, self._export_max_rows)
        export_query = AuditQuery(
            aggregate_type=query.aggregate_type,
            aggregate_id=query.aggregate_id,
            actor_id=query.actor_id,
            action=query.action,
            occurred_from=query.occurred_from,
            occurred_to=query.occurred_to,
            limit=self._export_max_rows,
            cursor=None,
        )
        rows = await self._repo.list_events(export_query)
        content = serialize_csv(rows)
        await record_security_audit(
            self._sink,
            SecurityAuditEvent(
                action=ACTION_AUDIT_EXPORTED,
                reason="",
                actor_id=principal.user_id,
                aggregate_id=principal.user_id,
                aggregate_type=AGGREGATE_AUDIT,
                trace_id=context.trace_id,
                path=context.path,
                ip_address=context.ip_address,
                after_json={
                    "filters": {
                        "aggregateType": query.aggregate_type,
                        "aggregateId": (
                            str(query.aggregate_id) if query.aggregate_id else None
                        ),
                        "actorId": str(query.actor_id) if query.actor_id else None,
                        "action": query.action,
                        "occurredFrom": (
                            query.occurred_from.isoformat()
                            if query.occurred_from
                            else None
                        ),
                        "occurredTo": (
                            query.occurred_to.isoformat()
                            if query.occurred_to
                            else None
                        ),
                    },
                    "rowCount": count,
                },
            ),
        )
        return content, count

    def _normalize(
        self, query_input: AuditQueryInput, *, with_pagination: bool
    ) -> AuditQuery:
        aggregate_type = _clean_text(
            query_input.aggregate_type, "aggregateType", 80
        )
        action = _clean_text(query_input.action, "action", 120)
        occurred_from = _aware_time(query_input.occurred_from, "occurredFrom")
        occurred_to = _aware_time(query_input.occurred_to, "occurredTo")
        if (
            occurred_from is not None
            and occurred_to is not None
            and occurred_from > occurred_to
        ):
            raise AuditValidationError(
                "occurredFrom", "occurredFrom 不能晚于 occurredTo"
            )

        limit = self._default_limit
        cursor = None
        if with_pagination:
            if query_input.limit is not None:
                limit = query_input.limit
            if limit < 1 or limit > self._max_limit:
                raise AuditValidationError(
                    "limit", f"limit 必须在 1 到 {self._max_limit} 之间"
                )
            if query_input.cursor:
                try:
                    cursor = decode_cursor(query_input.cursor)
                except InvalidCursorError as exc:
                    raise AuditValidationError("cursor", str(exc)) from exc

        return AuditQuery(
            aggregate_type=aggregate_type,
            aggregate_id=query_input.aggregate_id,
            actor_id=query_input.actor_id,
            action=action,
            occurred_from=occurred_from,
            occurred_to=occurred_to,
            limit=limit,
            cursor=cursor,
        )


def _clean_text(value: str | None, field: str, max_length: int) -> str | None:
    if value is None:
        return None
    stripped = value.strip()
    if not stripped:
        return None
    if len(stripped) > max_length:
        raise AuditValidationError(field, f"{field} 长度不能超过 {max_length}")
    return stripped


def _aware_time(value: datetime | None, field: str) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None:
        raise AuditValidationError(field, f"{field} 必须包含时区")
    return value


def _view(row: AuditEvent) -> AuditEventView:
    return AuditEventView(
        id=row.id,
        trace_id=row.trace_id,
        actor_id=row.actor_id,
        action=row.action,
        aggregate_type=row.aggregate_type,
        aggregate_id=row.aggregate_id,
        before_json=row.before_json,
        after_json=row.after_json,
        reason=row.reason,
        ip_address=row.ip_address,
        occurred_at=row.occurred_at,
    )


def _json_text(value: dict[str, object] | None) -> str:
    if value is None:
        return ""
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def _csv_safe(value: str) -> str:
    if value and value[0] in ("=", "+", "-", "@"):
        return "'" + value
    return value


def serialize_csv(rows: list[AuditEvent]) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(CSV_COLUMNS)
    for row in rows:
        writer.writerow(
            [
                _csv_safe(row.occurred_at.astimezone(UTC).isoformat()),
                _csv_safe(row.trace_id),
                _csv_safe(str(row.actor_id) if row.actor_id else ""),
                _csv_safe(row.action),
                _csv_safe(row.aggregate_type),
                _csv_safe(str(row.aggregate_id)),
                _csv_safe(row.reason or ""),
                _csv_safe(_json_text(row.before_json)),
                _csv_safe(_json_text(row.after_json)),
            ]
        )
    return buffer.getvalue()
