"""``base`` schema ORM 映射。

只映射表结构，不反向依赖 API、FastAPI 或前端类型。约束名称与迁移
``20261212_0003_base`` 保持一致。
"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    CHAR,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    SmallInteger,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import Mapped, mapped_column

from caigou.db.base import Base


UUID_TYPE = postgresql.UUID(as_uuid=True)
TIMESTAMP = DateTime(timezone=True)


class Currency(Base):
    __tablename__ = "currency"
    __table_args__ = (
        UniqueConstraint("code", name="uq_currency_code"),
        CheckConstraint(r"code ~ '^[A-Z]{3}$'", name="ck_currency_code_iso4217"),
        CheckConstraint("minor_unit BETWEEN 0 AND 4", name="ck_currency_minor_unit"),
        CheckConstraint("status IN ('ACTIVE','INACTIVE')", name="ck_currency_status"),
        Index("ix_currency_status_code", "status", "code"),
        {"schema": "base"},
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID_TYPE, primary_key=True)
    code: Mapped[str] = mapped_column(CHAR(3), nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    minor_unit: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, server_default="ACTIVE"
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False, server_default="1")
    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP, nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        TIMESTAMP, nullable=False, server_default=func.now()
    )
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID_TYPE, nullable=True)
    updated_by: Mapped[uuid.UUID | None] = mapped_column(UUID_TYPE, nullable=True)


class Uom(Base):
    __tablename__ = "uom"
    __table_args__ = (
        UniqueConstraint("code", name="uq_uom_code"),
        CheckConstraint("precision BETWEEN 0 AND 6", name="ck_uom_precision"),
        CheckConstraint("status IN ('ACTIVE','INACTIVE')", name="ck_uom_status"),
        CheckConstraint("btrim(code) <> ''", name="ck_uom_code_not_blank"),
        Index("ix_uom_status_code", "status", "code"),
        {"schema": "base"},
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID_TYPE, primary_key=True)
    code: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    precision: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, server_default="ACTIVE"
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False, server_default="1")
    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP, nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        TIMESTAMP, nullable=False, server_default=func.now()
    )
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID_TYPE, nullable=True)
    updated_by: Mapped[uuid.UUID | None] = mapped_column(UUID_TYPE, nullable=True)


class Category(Base):
    __tablename__ = "category"
    __table_args__ = (
        ForeignKeyConstraint(
            ["org_id"],
            ["iam.organization.id"],
            name="fk_category_org",
            ondelete="RESTRICT",
        ),
        UniqueConstraint("org_id", "code", name="uq_category_org_code"),
        CheckConstraint(
            "goods_or_service IN ('GOODS','SERVICE')",
            name="ck_category_goods_or_service",
        ),
        CheckConstraint("status IN ('ACTIVE','INACTIVE')", name="ck_category_status"),
        CheckConstraint("btrim(code) <> ''", name="ck_category_code_not_blank"),
        CheckConstraint("btrim(name) <> ''", name="ck_category_name_not_blank"),
        Index("ix_category_org_status_code", "org_id", "status", "code"),
        {"schema": "base"},
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID_TYPE, primary_key=True)
    org_id: Mapped[uuid.UUID] = mapped_column(UUID_TYPE, nullable=False)
    code: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    goods_or_service: Mapped[str] = mapped_column(String(16), nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, server_default="ACTIVE"
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False, server_default="1")
    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP, nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        TIMESTAMP, nullable=False, server_default=func.now()
    )
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID_TYPE, nullable=True)
    updated_by: Mapped[uuid.UUID | None] = mapped_column(UUID_TYPE, nullable=True)


class DeliveryLocation(Base):
    __tablename__ = "delivery_location"
    __table_args__ = (
        ForeignKeyConstraint(
            ["org_id"],
            ["iam.organization.id"],
            name="fk_delivery_location_org",
            ondelete="RESTRICT",
        ),
        UniqueConstraint("org_id", "code", name="uq_delivery_location_org_code"),
        CheckConstraint(
            "status IN ('ACTIVE','INACTIVE')", name="ck_delivery_location_status"
        ),
        CheckConstraint(
            "btrim(code) <> ''", name="ck_delivery_location_code_not_blank"
        ),
        CheckConstraint(
            "btrim(name) <> ''", name="ck_delivery_location_name_not_blank"
        ),
        CheckConstraint(
            "btrim(address) <> ''", name="ck_delivery_location_address_not_blank"
        ),
        Index("ix_delivery_location_org_status_code", "org_id", "status", "code"),
        {"schema": "base"},
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID_TYPE, primary_key=True)
    org_id: Mapped[uuid.UUID] = mapped_column(UUID_TYPE, nullable=False)
    code: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    address: Mapped[str] = mapped_column(String(500), nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, server_default="ACTIVE"
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False, server_default="1")
    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP, nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        TIMESTAMP, nullable=False, server_default=func.now()
    )
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID_TYPE, nullable=True)
    updated_by: Mapped[uuid.UUID | None] = mapped_column(UUID_TYPE, nullable=True)


class Supplier(Base):
    __tablename__ = "supplier"
    __table_args__ = (
        UniqueConstraint("external_id", name="uq_supplier_external_id"),
        CheckConstraint(
            "status IN ('ACTIVE','INACTIVE','BLACKLISTED')",
            name="ck_supplier_status",
        ),
        CheckConstraint(
            "btrim(external_id) <> ''", name="ck_supplier_external_id_not_blank"
        ),
        CheckConstraint("btrim(code) <> ''", name="ck_supplier_code_not_blank"),
        CheckConstraint("btrim(name) <> ''", name="ck_supplier_name_not_blank"),
        Index("ix_supplier_status_name", "status", "name"),
        Index("ix_supplier_synced_at", text("synced_at DESC")),
        Index("ix_supplier_code", "code"),
        {"schema": "base"},
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID_TYPE, primary_key=True)
    external_id: Mapped[str] = mapped_column(String(128), nullable=False)
    code: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    unified_credit_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    synced_at: Mapped[datetime] = mapped_column(TIMESTAMP, nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False, server_default="1")
    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP, nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        TIMESTAMP, nullable=False, server_default=func.now()
    )
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID_TYPE, nullable=True)
    updated_by: Mapped[uuid.UUID | None] = mapped_column(UUID_TYPE, nullable=True)


class SupplierContact(Base):
    __tablename__ = "supplier_contact"
    __table_args__ = (
        ForeignKeyConstraint(
            ["supplier_id"],
            ["base.supplier.id"],
            name="fk_supplier_contact_supplier",
            ondelete="RESTRICT",
        ),
        UniqueConstraint(
            "supplier_id", "match_key", name="uq_supplier_contact_match"
        ),
        CheckConstraint(
            "btrim(name) <> ''", name="ck_supplier_contact_name_not_blank"
        ),
        CheckConstraint(
            "btrim(match_key) <> ''", name="ck_supplier_contact_match_key_not_blank"
        ),
        Index(
            "uq_supplier_contact_primary",
            "supplier_id",
            unique=True,
            postgresql_where=text("is_primary AND is_current"),
        ),
        Index("ix_supplier_contact_current", "supplier_id", "is_current"),
        {"schema": "base"},
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID_TYPE, primary_key=True)
    supplier_id: Mapped[uuid.UUID] = mapped_column(UUID_TYPE, nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    email: Mapped[str | None] = mapped_column(String(320), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(50), nullable=True)
    match_key: Mapped[str] = mapped_column(String(320), nullable=False)
    is_primary: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )
    is_current: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("true")
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False, server_default="1")
    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP, nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        TIMESTAMP, nullable=False, server_default=func.now()
    )


class FxRateReference(Base):
    __tablename__ = "fx_rate_reference"
    __table_args__ = (
        ForeignKeyConstraint(
            ["base_currency"],
            ["base.currency.code"],
            name="fk_fx_rate_base_currency",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["quote_currency"],
            ["base.currency.code"],
            name="fk_fx_rate_quote_currency",
            ondelete="RESTRICT",
        ),
        CheckConstraint("rate > 0", name="ck_fx_rate_positive"),
        CheckConstraint(
            "base_currency <> quote_currency", name="ck_fx_rate_pair_distinct"
        ),
        CheckConstraint("btrim(source) <> ''", name="ck_fx_rate_source_not_blank"),
        UniqueConstraint(
            "base_currency",
            "quote_currency",
            "rate_date",
            "source_digest",
            name="uq_fx_rate_pair_date_source",
        ),
        Index(
            "ix_fx_rate_pair_date",
            "base_currency",
            "quote_currency",
            text("rate_date DESC"),
        ),
        {"schema": "base"},
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID_TYPE, primary_key=True)
    base_currency: Mapped[str] = mapped_column(CHAR(3), nullable=False)
    quote_currency: Mapped[str] = mapped_column(CHAR(3), nullable=False)
    rate: Mapped[Decimal] = mapped_column(Numeric(20, 10), nullable=False)
    rate_date: Mapped[date] = mapped_column(Date, nullable=False)
    source: Mapped[str] = mapped_column(String(500), nullable=False)
    source_digest: Mapped[str] = mapped_column(CHAR(64), nullable=False)
    attachment_id: Mapped[uuid.UUID | None] = mapped_column(UUID_TYPE, nullable=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, server_default="1")
    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP, nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        TIMESTAMP, nullable=False, server_default=func.now()
    )
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID_TYPE, nullable=True)
    updated_by: Mapped[uuid.UUID | None] = mapped_column(UUID_TYPE, nullable=True)
