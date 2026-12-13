"""审计游标、条件校验和 CSV 序列化单元测试。"""

from __future__ import annotations

import csv
import io
import uuid
from datetime import UTC, datetime
from typing import Any

import pytest

from caigou.platform.audit.cursor import (
    AuditCursor,
    InvalidCursorError,
    decode_cursor,
    encode_cursor,
)
from caigou.platform.audit.repository import AuditQuery
from caigou.platform.audit.service import (
    AuditQueryInput,
    AuditRequestContext,
    AuditService,
    AuditValidationError,
    ExportTooLargeError,
    serialize_csv,
)
from caigou.platform.iam.principal import Principal
from caigou.platform.iam.security_audit import AuditEvent


class FakeRepository:
    def __init__(self, rows: list[AuditEvent] | None = None) -> None:
        self.rows = rows or []

    async def list_events(self, query: AuditQuery) -> list[AuditEvent]:
        return self.rows[: query.limit]

    async def count_events(self, query: AuditQuery) -> int:
        return len(self.rows)


class FakeSink:
    async def write(self, event: Any) -> None:
        return None


def _event(
    *,
    event_id: uuid.UUID | None = None,
    occurred_at: datetime | None = None,
    before: dict[str, object] | None = None,
    after: dict[str, object] | None = None,
) -> AuditEvent:
    return AuditEvent(
        id=event_id or uuid.uuid4(),
        trace_id="trace-1",
        actor_id=uuid.uuid4(),
        action="attachment.linked",
        aggregate_type="ATTACHMENT",
        aggregate_id=uuid.uuid4(),
        before_json=before,
        after_json=after,
        reason="备注",
        ip_address="127.0.0.1",
        occurred_at=occurred_at or datetime.now(UTC),
    )


def test_cursor_roundtrip_and_invalid() -> None:
    occurred_at = datetime(2026, 12, 13, 12, 0, tzinfo=UTC)
    event_id = uuid.uuid4()
    encoded = encode_cursor(AuditCursor(occurred_at=occurred_at, event_id=event_id))
    decoded = decode_cursor(encoded)
    assert decoded.occurred_at == occurred_at
    assert decoded.event_id == event_id

    for bad in ("", "not-base64", "e30"):
        with pytest.raises(InvalidCursorError):
            decode_cursor(bad)


async def test_query_validation() -> None:
    service = AuditService(
        FakeRepository(),
        FakeSink(),
        default_limit=50,
        max_limit=200,
        export_max_rows=10,
    )
    with pytest.raises(AuditValidationError) as exc:
        await service.list_events(AuditQueryInput(limit=201))
    assert exc.value.field == "limit"

    with pytest.raises(AuditValidationError) as exc:
        await service.list_events(
            AuditQueryInput(occurred_from=datetime(2026, 1, 1))
        )
    assert exc.value.field == "occurredFrom"

    with pytest.raises(AuditValidationError) as exc:
        await service.list_events(
            AuditQueryInput(
                occurred_from=datetime(2026, 2, 1, tzinfo=UTC),
                occurred_to=datetime(2026, 1, 1, tzinfo=UTC),
            )
        )
    assert exc.value.field == "occurredFrom"

    with pytest.raises(AuditValidationError) as exc:
        await service.list_events(AuditQueryInput(cursor="bad"))
    assert exc.value.field == "cursor"


async def test_export_too_large() -> None:
    service = AuditService(
        FakeRepository([_event() for _ in range(11)]),
        FakeSink(),
        default_limit=50,
        max_limit=200,
        export_max_rows=10,
    )
    with pytest.raises(ExportTooLargeError) as exc:
        await service.export_csv(
            AuditQueryInput(),
            principal=Principal(
                user_id=uuid.uuid4(),
                subject="dev-auditor",
                display_name="审计",
                email="auditor@example.com",
                status="ACTIVE",
                org_ids=frozenset(),
                dept_ids=frozenset(),
                roles=frozenset({"AUDITOR"}),
                permissions=frozenset({"audit:read", "audit:export"}),
                scope_types=frozenset({"ALL_AUDIT"}),
            ),
            context=AuditRequestContext(
                trace_id="trace", ip_address=None, path="/api/v1/audit-events/export"
            ),
        )
    assert exc.value.row_count == 11
    assert exc.value.max_rows == 10


def test_serialize_csv_escapes_json_and_columns() -> None:
    row = _event(
        before={"name": 'a,b"c'},
        after={"note": "line1\nline2"},
    )
    content = serialize_csv([row])
    assert content.startswith("occurredAt,traceId,actorId,action,")
    parsed = list(csv.reader(io.StringIO(content)))
    assert len(parsed) == 2
    assert parsed[0][0] == "occurredAt"
    assert parsed[1][3] == "attachment.linked"
    assert '"a,b\\"c"' in parsed[1][7]
    assert parsed[1][8] == '{"note":"line1\\nline2"}'


def test_serialize_csv_guards_formula_cells() -> None:
    row = _event()
    row.reason = "=cmd|' /C calc'!A0"
    content = serialize_csv([row])
    parsed = list(csv.reader(io.StringIO(content)))
    assert parsed[1][6].startswith("'=")
