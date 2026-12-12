"""开发/测试基础数据种子：按自然键幂等写入，不覆盖业务数据版本语义。"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from caigou.platform.base.models import (
    Category,
    Currency,
    DeliveryLocation,
    Supplier,
    SupplierContact,
    Uom,
)
from caigou.platform.base.values import normalize_contact_match_key
from caigou.platform.iam.models import Organization


SUPPLIER_SYNCED_AT = datetime(2026, 12, 1, 8, 0, tzinfo=UTC)


@dataclass(frozen=True, slots=True)
class SeedCurrency:
    code: str
    name: str
    minor_unit: int


@dataclass(frozen=True, slots=True)
class SeedUom:
    code: str
    name: str
    precision: int


@dataclass(frozen=True, slots=True)
class SeedCategory:
    org_code: str
    code: str
    name: str
    goods_or_service: str


@dataclass(frozen=True, slots=True)
class SeedLocation:
    org_code: str
    code: str
    name: str
    address: str


@dataclass(frozen=True, slots=True)
class SeedContact:
    name: str
    email: str | None
    phone: str | None
    is_primary: bool


@dataclass(frozen=True, slots=True)
class SeedSupplier:
    external_id: str
    code: str
    name: str
    status: str
    unified_credit_code: str | None
    contacts: tuple[SeedContact, ...]


SEED_CURRENCIES: tuple[SeedCurrency, ...] = (
    SeedCurrency("CNY", "人民币", 2),
    SeedCurrency("USD", "美元", 2),
    SeedCurrency("EUR", "欧元", 2),
)

SEED_UOMS: tuple[SeedUom, ...] = (
    SeedUom("PCS", "个", 0),
    SeedUom("KG", "千克", 3),
    SeedUom("SET", "套", 0),
    SeedUom("HOUR", "小时", 2),
)

SEED_CATEGORIES: tuple[SeedCategory, ...] = (
    SeedCategory("ORG-HQ", "IT-HARDWARE", "IT 硬件", "GOODS"),
    SeedCategory("ORG-HQ", "IT-SERVICES", "IT 服务", "SERVICE"),
    SeedCategory("ORG-HQ", "OFFICE-SUPPLIES", "办公用品", "GOODS"),
    SeedCategory("ORG2", "OFFICE-SUPPLIES", "办公用品", "GOODS"),
)

SEED_LOCATIONS: tuple[SeedLocation, ...] = (
    SeedLocation("ORG-HQ", "HQ-SH", "上海总部", "上海市浦东新区示例路 1 号"),
    SeedLocation("ORG-HQ", "HQ-BJ", "北京分公司", "北京市朝阳区示例路 2 号"),
    SeedLocation("ORG2", "ORG2-SZ", "深圳办公室", "深圳市南山区示例路 3 号"),
)

SEED_SUPPLIERS: tuple[SeedSupplier, ...] = (
    SeedSupplier(
        "EXT-0001",
        "SUP-0001",
        "示例科技有限公司",
        "ACTIVE",
        "91310000EXAMPLE0001",
        (
            SeedContact("张三", "zhang.san@example.com", "13800000001", True),
            SeedContact("李四", "li.si@example.com", None, False),
        ),
    ),
    SeedSupplier(
        "EXT-0002",
        "SUP-0002",
        "示例贸易有限公司",
        "INACTIVE",
        "91310000EXAMPLE0002",
        (SeedContact("王五", "wang.wu@example.com", "13800000002", True),),
    ),
    SeedSupplier(
        "EXT-0003",
        "SUP-0003",
        "示例黑名单供应商",
        "BLACKLISTED",
        None,
        (),
    ),
)


@dataclass(slots=True)
class SeedBaseDataSummary:
    currencies: int = 0
    currencies_created: int = 0
    uoms: int = 0
    uoms_created: int = 0
    categories: int = 0
    categories_created: int = 0
    delivery_locations: int = 0
    delivery_locations_created: int = 0
    suppliers: int = 0
    suppliers_created: int = 0
    contacts: int = 0
    contacts_created: int = 0


async def seed_base_data(session: AsyncSession) -> SeedBaseDataSummary:
    """在调用方事务内幂等写入基础数据；缺少开发组织时明确失败。"""

    organizations = {
        org.code: org
        for org in (await session.execute(select(Organization))).scalars().all()
    }
    required = {"ORG-HQ", "ORG2"}
    missing = sorted(required.difference(organizations))
    if missing:
        raise ValueError(
            "缺少开发组织，请先执行 python -m caigou.cli.seed_dev: "
            + ", ".join(missing)
        )
    org_ids = {code: organizations[code].id for code in required}

    summary = SeedBaseDataSummary(
        currencies=len(SEED_CURRENCIES),
        uoms=len(SEED_UOMS),
        categories=len(SEED_CATEGORIES),
        delivery_locations=len(SEED_LOCATIONS),
        suppliers=len(SEED_SUPPLIERS),
        contacts=sum(len(supplier.contacts) for supplier in SEED_SUPPLIERS),
    )

    currencies = {
        currency.code: currency
        for currency in (await session.execute(select(Currency))).scalars().all()
    }
    for currency_seed in SEED_CURRENCIES:
        currency = currencies.get(currency_seed.code)
        if currency is None:
            currency = Currency(
                id=uuid.uuid4(),
                code=currency_seed.code,
                name=currency_seed.name,
                minor_unit=currency_seed.minor_unit,
                status="ACTIVE",
            )
            session.add(currency)
            currencies[currency_seed.code] = currency
            summary.currencies_created += 1
        else:
            currency.name = currency_seed.name
            currency.minor_unit = currency_seed.minor_unit

    uoms = {
        uom.code: uom
        for uom in (await session.execute(select(Uom))).scalars().all()
    }
    for uom_seed in SEED_UOMS:
        uom = uoms.get(uom_seed.code)
        if uom is None:
            uom = Uom(
                id=uuid.uuid4(),
                code=uom_seed.code,
                name=uom_seed.name,
                precision=uom_seed.precision,
                status="ACTIVE",
            )
            session.add(uom)
            uoms[uom_seed.code] = uom
            summary.uoms_created += 1
        else:
            uom.name = uom_seed.name
            uom.precision = uom_seed.precision

    categories = {
        (category.org_id, category.code): category
        for category in (await session.execute(select(Category))).scalars().all()
    }
    for category_seed in SEED_CATEGORIES:
        org_id = org_ids[category_seed.org_code]
        key = (org_id, category_seed.code)
        category = categories.get(key)
        if category is None:
            category = Category(
                id=uuid.uuid4(),
                org_id=org_id,
                code=category_seed.code,
                name=category_seed.name,
                goods_or_service=category_seed.goods_or_service,
                status="ACTIVE",
            )
            session.add(category)
            categories[key] = category
            summary.categories_created += 1
        else:
            category.name = category_seed.name
            category.goods_or_service = category_seed.goods_or_service

    locations = {
        (location.org_id, location.code): location
        for location in (
            await session.execute(select(DeliveryLocation))
        ).scalars().all()
    }
    for location_seed in SEED_LOCATIONS:
        org_id = org_ids[location_seed.org_code]
        key = (org_id, location_seed.code)
        location = locations.get(key)
        if location is None:
            location = DeliveryLocation(
                id=uuid.uuid4(),
                org_id=org_id,
                code=location_seed.code,
                name=location_seed.name,
                address=location_seed.address,
                status="ACTIVE",
            )
            session.add(location)
            locations[key] = location
            summary.delivery_locations_created += 1
        else:
            location.name = location_seed.name
            location.address = location_seed.address

    await session.flush()

    suppliers = {
        supplier.external_id: supplier
        for supplier in (await session.execute(select(Supplier))).scalars().all()
    }
    for supplier_seed in SEED_SUPPLIERS:
        supplier = suppliers.get(supplier_seed.external_id)
        if supplier is None:
            supplier = Supplier(
                id=uuid.uuid4(),
                external_id=supplier_seed.external_id,
                code=supplier_seed.code,
                name=supplier_seed.name,
                unified_credit_code=supplier_seed.unified_credit_code,
                status=supplier_seed.status,
                synced_at=SUPPLIER_SYNCED_AT,
                version=1,
            )
            session.add(supplier)
            suppliers[supplier_seed.external_id] = supplier
            summary.suppliers_created += 1
        else:
            supplier.code = supplier_seed.code
            supplier.name = supplier_seed.name
            supplier.unified_credit_code = supplier_seed.unified_credit_code
            supplier.status = supplier_seed.status
            supplier.synced_at = SUPPLIER_SYNCED_AT

    await session.flush()

    contacts = {
        (contact.supplier_id, contact.match_key): contact
        for contact in (
            await session.execute(
                select(SupplierContact).where(
                    SupplierContact.supplier_id.in_(
                        [supplier.id for supplier in suppliers.values()]
                    )
                )
            )
        )
        .scalars()
        .all()
    }
    for supplier_seed in SEED_SUPPLIERS:
        supplier = suppliers[supplier_seed.external_id]
        for contact_seed in supplier_seed.contacts:
            match_key = normalize_contact_match_key(
                contact_seed.name, contact_seed.email
            )
            contact = contacts.get((supplier.id, match_key))
            if contact is None:
                contact = SupplierContact(
                    id=uuid.uuid4(),
                    supplier_id=supplier.id,
                    name=contact_seed.name,
                    email=contact_seed.email,
                    phone=contact_seed.phone,
                    match_key=match_key,
                    is_primary=contact_seed.is_primary,
                    is_current=True,
                    version=1,
                )
                session.add(contact)
                contacts[(supplier.id, match_key)] = contact
                summary.contacts_created += 1
            else:
                contact.name = contact_seed.name
                contact.email = contact_seed.email
                contact.phone = contact_seed.phone
                contact.is_primary = contact_seed.is_primary
                contact.is_current = True

    await session.flush()
    return summary


def format_seed_summary(summary: SeedBaseDataSummary) -> str:
    return (
        "seed_base_data: "
        f"currencies={summary.currencies} "
        f"currencies_created={summary.currencies_created} "
        f"uoms={summary.uoms} "
        f"uoms_created={summary.uoms_created} "
        f"categories={summary.categories} "
        f"categories_created={summary.categories_created} "
        f"delivery_locations={summary.delivery_locations} "
        f"delivery_locations_created={summary.delivery_locations_created} "
        f"suppliers={summary.suppliers} "
        f"suppliers_created={summary.suppliers_created} "
        f"contacts={summary.contacts} "
        f"contacts_created={summary.contacts_created}"
    )
