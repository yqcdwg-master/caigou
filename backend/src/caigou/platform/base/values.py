"""``base`` 领域值对象：状态枚举、编码/十进制/联系人匹配键校验。

本模块不依赖 SQLAlchemy、FastAPI 或 API 层，供模型、服务和测试共同复用。
"""

from __future__ import annotations

import hashlib
import re
from decimal import Decimal, InvalidOperation
from enum import StrEnum


class SupplierStatus(StrEnum):
    """供应商快照状态。"""

    ACTIVE = "ACTIVE"
    INACTIVE = "INACTIVE"
    BLACKLISTED = "BLACKLISTED"

    def can_invite(self) -> bool:
        """停用或黑名单供应商不得用于新邀请。"""

        return self is SupplierStatus.ACTIVE

    def can_award(self) -> bool:
        """停用或黑名单供应商不得被授标。"""

        return self is SupplierStatus.ACTIVE


class BaseDataStatus(StrEnum):
    ACTIVE = "ACTIVE"
    INACTIVE = "INACTIVE"


class GoodsOrService(StrEnum):
    GOODS = "GOODS"
    SERVICE = "SERVICE"


SUPPLIER_STATUS_VALUES = frozenset(status.value for status in SupplierStatus)
BASE_DATA_STATUS_VALUES = frozenset(status.value for status in BaseDataStatus)
GOODS_OR_SERVICE_VALUES = frozenset(item.value for item in GoodsOrService)

CURRENCY_CODE_PATTERN = re.compile(r"^[A-Z]{3}$")
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE_PATTERN = re.compile(r"^[0-9 +()\-]+$")

RATE_PATTERN = re.compile(r"^(?P<integer>\d{1,10})(?:\.(?P<fraction>\d{1,10}))?$")
RATE_SCALE = Decimal("0.0000000001")
RATE_QUANTUM = Decimal(1).scaleb(-10)


class ValueValidationError(ValueError):
    """值对象校验失败；``field`` 用于映射到 API 字段错误。"""

    def __init__(self, message: str, *, field: str | None = None) -> None:
        super().__init__(message)
        self.field = field


def normalize_contact_match_key(name: str, email: str | None) -> str:
    """联系人去重键：有邮箱按小写邮箱，否则按规范化姓名。"""

    normalized_email = (email or "").strip().lower()
    if normalized_email:
        return f"EMAIL:{normalized_email}"
    normalized_name = " ".join(name.split()).casefold()
    return f"NAME:{normalized_name}"


def source_digest(source: str) -> str:
    """汇率来源摘要，用于长文本唯一键。"""

    return hashlib.sha256(source.strip().encode("utf-8")).hexdigest()


def parse_decimal_string(value: str) -> Decimal:
    """解析十进制字符串；拒绝指数、NaN、Infinity 与超精度输入。"""

    if not isinstance(value, str):
        raise ValueValidationError("必须是十进制字符串", field="rate")
    text = value.strip()
    if RATE_PATTERN.fullmatch(text) is None:
        raise ValueValidationError(
            "必须是正数，整数位不超过 10 位、小数位不超过 10 位，且不能使用指数形式",
            field="rate",
        )
    try:
        parsed = Decimal(text)
    except InvalidOperation as exc:  # pragma: no cover - 正则已限制字符集
        raise ValueValidationError("不是合法的十进制数值", field="rate") from exc
    if parsed <= 0:
        raise ValueValidationError("必须大于 0", field="rate")
    return parsed


def format_rate(value: Decimal) -> str:
    """输出固定 10 位小数的汇率字符串。"""

    return f"{value.quantize(RATE_QUANTUM):.10f}"


def validate_code(value: str, *, field: str = "code", max_length: int = 64) -> str:
    """编码去空格后必须非空且不超过长度上限。"""

    if not isinstance(value, str):
        raise ValueValidationError("必须是字符串", field=field)
    text = value.strip()
    if not text:
        raise ValueValidationError("不能为空", field=field)
    if len(text) > max_length:
        raise ValueValidationError(f"长度不能超过 {max_length}", field=field)
    return text


def validate_currency_code(value: str, *, field: str = "code") -> str:
    if not isinstance(value, str):
        raise ValueValidationError("必须是字符串", field=field)
    text = value.strip()
    if CURRENCY_CODE_PATTERN.fullmatch(text) is None:
        raise ValueValidationError("必须是 ISO 4217 三位大写代码", field=field)
    return text
