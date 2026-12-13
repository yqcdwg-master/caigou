"""新增审计查询索引。

Revision ID: 20261213_0006
Revises: 20261213_0005
Create Date: 2026-12-13
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = "20261213_0006"
down_revision: str | None = "20261213_0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_index(
        "ix_audit_event_occurred",
        "audit_event",
        [sa.text("occurred_at DESC"), sa.text("id DESC")],
        schema="audit",
    )
    op.create_index(
        "ix_audit_event_action_occurred",
        "audit_event",
        ["action", sa.text("occurred_at DESC"), sa.text("id DESC")],
        schema="audit",
    )
    op.create_index(
        "ix_audit_event_aggregate_occurred",
        "audit_event",
        [
            "aggregate_type",
            "aggregate_id",
            sa.text("occurred_at DESC"),
            sa.text("id DESC"),
        ],
        schema="audit",
    )


def downgrade() -> None:
    op.drop_index(
        "ix_audit_event_aggregate_occurred", table_name="audit_event", schema="audit"
    )
    op.drop_index(
        "ix_audit_event_action_occurred", table_name="audit_event", schema="audit"
    )
    op.drop_index("ix_audit_event_occurred", table_name="audit_event", schema="audit")
