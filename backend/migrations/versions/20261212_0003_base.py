"""建立基础数据与供应商 ``base`` schema。

Revision ID: 20261212_0003
Revises: 20261212_0002
Create Date: 2026-12-12
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql


revision: str = "20261212_0003"
down_revision: str | None = "20261212_0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("CREATE SCHEMA IF NOT EXISTS base")

    op.create_table(
        "currency",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("code", sa.CHAR(length=3), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("minor_unit", sa.SmallInteger(), nullable=False),
        sa.Column("status", sa.String(length=32), server_default="ACTIVE", nullable=False),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_currency"),
        sa.UniqueConstraint("code", name="uq_currency_code"),
        sa.CheckConstraint(r"code ~ '^[A-Z]{3}$'", name="ck_currency_code_iso4217"),
        sa.CheckConstraint(
            "minor_unit BETWEEN 0 AND 4", name="ck_currency_minor_unit"
        ),
        sa.CheckConstraint(
            "status IN ('ACTIVE','INACTIVE')", name="ck_currency_status"
        ),
        schema="base",
    )
    op.create_index(
        "ix_currency_status_code", "currency", ["status", "code"], schema="base"
    )

    op.create_table(
        "uom",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("code", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("precision", sa.SmallInteger(), nullable=False),
        sa.Column("status", sa.String(length=32), server_default="ACTIVE", nullable=False),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_uom"),
        sa.UniqueConstraint("code", name="uq_uom_code"),
        sa.CheckConstraint("precision BETWEEN 0 AND 6", name="ck_uom_precision"),
        sa.CheckConstraint("status IN ('ACTIVE','INACTIVE')", name="ck_uom_status"),
        sa.CheckConstraint("btrim(code) <> ''", name="ck_uom_code_not_blank"),
        schema="base",
    )
    op.create_index("ix_uom_status_code", "uom", ["status", "code"], schema="base")

    op.create_table(
        "category",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("code", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("goods_or_service", sa.String(length=16), nullable=False),
        sa.Column("status", sa.String(length=32), server_default="ACTIVE", nullable=False),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["org_id"],
            ["iam.organization.id"],
            name="fk_category_org",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_category"),
        sa.UniqueConstraint("org_id", "code", name="uq_category_org_code"),
        sa.CheckConstraint(
            "goods_or_service IN ('GOODS','SERVICE')",
            name="ck_category_goods_or_service",
        ),
        sa.CheckConstraint(
            "status IN ('ACTIVE','INACTIVE')", name="ck_category_status"
        ),
        sa.CheckConstraint("btrim(code) <> ''", name="ck_category_code_not_blank"),
        sa.CheckConstraint("btrim(name) <> ''", name="ck_category_name_not_blank"),
        schema="base",
    )
    op.create_index(
        "ix_category_org_status_code",
        "category",
        ["org_id", "status", "code"],
        schema="base",
    )

    op.create_table(
        "delivery_location",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("code", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("address", sa.String(length=500), nullable=False),
        sa.Column("status", sa.String(length=32), server_default="ACTIVE", nullable=False),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["org_id"],
            ["iam.organization.id"],
            name="fk_delivery_location_org",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_delivery_location"),
        sa.UniqueConstraint(
            "org_id", "code", name="uq_delivery_location_org_code"
        ),
        sa.CheckConstraint(
            "status IN ('ACTIVE','INACTIVE')", name="ck_delivery_location_status"
        ),
        sa.CheckConstraint(
            "btrim(code) <> ''", name="ck_delivery_location_code_not_blank"
        ),
        sa.CheckConstraint(
            "btrim(name) <> ''", name="ck_delivery_location_name_not_blank"
        ),
        sa.CheckConstraint(
            "btrim(address) <> ''", name="ck_delivery_location_address_not_blank"
        ),
        schema="base",
    )
    op.create_index(
        "ix_delivery_location_org_status_code",
        "delivery_location",
        ["org_id", "status", "code"],
        schema="base",
    )

    op.create_table(
        "supplier",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("external_id", sa.String(length=128), nullable=False),
        sa.Column("code", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("unified_credit_code", sa.String(length=64), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("synced_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_supplier"),
        sa.UniqueConstraint("external_id", name="uq_supplier_external_id"),
        sa.CheckConstraint(
            "status IN ('ACTIVE','INACTIVE','BLACKLISTED')",
            name="ck_supplier_status",
        ),
        sa.CheckConstraint(
            "btrim(external_id) <> ''", name="ck_supplier_external_id_not_blank"
        ),
        sa.CheckConstraint("btrim(code) <> ''", name="ck_supplier_code_not_blank"),
        sa.CheckConstraint("btrim(name) <> ''", name="ck_supplier_name_not_blank"),
        schema="base",
    )
    op.create_index(
        "ix_supplier_status_name", "supplier", ["status", "name"], schema="base"
    )
    op.create_index(
        "ix_supplier_synced_at",
        "supplier",
        [sa.text("synced_at DESC")],
        schema="base",
    )
    op.create_index("ix_supplier_code", "supplier", ["code"], schema="base")

    op.create_table(
        "supplier_contact",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("supplier_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("email", sa.String(length=320), nullable=True),
        sa.Column("phone", sa.String(length=50), nullable=True),
        sa.Column("match_key", sa.String(length=320), nullable=False),
        sa.Column("is_primary", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("is_current", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["supplier_id"],
            ["base.supplier.id"],
            name="fk_supplier_contact_supplier",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_supplier_contact"),
        sa.UniqueConstraint(
            "supplier_id", "match_key", name="uq_supplier_contact_match"
        ),
        sa.CheckConstraint(
            "btrim(name) <> ''", name="ck_supplier_contact_name_not_blank"
        ),
        sa.CheckConstraint(
            "btrim(match_key) <> ''", name="ck_supplier_contact_match_key_not_blank"
        ),
        schema="base",
    )
    op.create_index(
        "uq_supplier_contact_primary",
        "supplier_contact",
        ["supplier_id"],
        unique=True,
        schema="base",
        postgresql_where=sa.text("is_primary AND is_current"),
    )
    op.create_index(
        "ix_supplier_contact_current",
        "supplier_contact",
        ["supplier_id", "is_current"],
        schema="base",
    )

    op.create_table(
        "fx_rate_reference",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("base_currency", sa.CHAR(length=3), nullable=False),
        sa.Column("quote_currency", sa.CHAR(length=3), nullable=False),
        sa.Column("rate", sa.Numeric(precision=20, scale=10), nullable=False),
        sa.Column("rate_date", sa.Date(), nullable=False),
        sa.Column("source", sa.String(length=500), nullable=False),
        sa.Column("source_digest", sa.CHAR(length=64), nullable=False),
        sa.Column("attachment_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["base_currency"],
            ["base.currency.code"],
            name="fk_fx_rate_base_currency",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["quote_currency"],
            ["base.currency.code"],
            name="fk_fx_rate_quote_currency",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_fx_rate_reference"),
        sa.CheckConstraint("rate > 0", name="ck_fx_rate_positive"),
        sa.CheckConstraint(
            "base_currency <> quote_currency", name="ck_fx_rate_pair_distinct"
        ),
        sa.CheckConstraint(
            "btrim(source) <> ''", name="ck_fx_rate_source_not_blank"
        ),
        sa.UniqueConstraint(
            "base_currency",
            "quote_currency",
            "rate_date",
            "source_digest",
            name="uq_fx_rate_pair_date_source",
        ),
        schema="base",
    )
    op.create_index(
        "ix_fx_rate_pair_date",
        "fx_rate_reference",
        ["base_currency", "quote_currency", sa.text("rate_date DESC")],
        schema="base",
    )


def downgrade() -> None:
    op.drop_index(
        "ix_fx_rate_pair_date", table_name="fx_rate_reference", schema="base"
    )
    op.drop_table("fx_rate_reference", schema="base")
    op.drop_index(
        "ix_supplier_contact_current", table_name="supplier_contact", schema="base"
    )
    op.drop_index(
        "uq_supplier_contact_primary", table_name="supplier_contact", schema="base"
    )
    op.drop_table("supplier_contact", schema="base")
    op.drop_index("ix_supplier_code", table_name="supplier", schema="base")
    op.drop_index("ix_supplier_synced_at", table_name="supplier", schema="base")
    op.drop_index("ix_supplier_status_name", table_name="supplier", schema="base")
    op.drop_table("supplier", schema="base")
    op.drop_index(
        "ix_delivery_location_org_status_code",
        table_name="delivery_location",
        schema="base",
    )
    op.drop_table("delivery_location", schema="base")
    op.drop_index(
        "ix_category_org_status_code", table_name="category", schema="base"
    )
    op.drop_table("category", schema="base")
    op.drop_index("ix_uom_status_code", table_name="uom", schema="base")
    op.drop_table("uom", schema="base")
    op.drop_index("ix_currency_status_code", table_name="currency", schema="base")
    op.drop_table("currency", schema="base")
    op.execute("DROP SCHEMA IF EXISTS base")
