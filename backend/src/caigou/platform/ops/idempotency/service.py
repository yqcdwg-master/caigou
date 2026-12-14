"""幂等键的纯函数：规范化、请求哈希与格式校验。"""

from __future__ import annotations

import hashlib
import re

from caigou.platform.ops.idempotency.errors import InvalidIdempotencyKey


IDEMPOTENCY_HEADER = "Idempotency-Key"
KEY_MIN_LENGTH = 8
KEY_MAX_LENGTH = 128
KEY_PATTERN = re.compile(r"^[A-Za-z0-9._~:-]+$")
OPERATION_MAX_LENGTH = 160


def normalize_path(path: str) -> str:
    """规范化请求路径：合并重复斜杠、去除末尾斜杠。"""

    stripped = path.strip()
    if not stripped:
        return "/"
    normalized = re.sub(r"/{2,}", "/", stripped)
    if not normalized.startswith("/"):
        normalized = f"/{normalized}"
    normalized = normalized.rstrip("/")
    return normalized or "/"


def operation_for(method: str, path: str) -> str:
    """幂等范围中的 ``operation``：``METHOD normalized-path``。"""

    operation = f"{method.strip().upper()} {normalize_path(path)}"
    if len(operation) > OPERATION_MAX_LENGTH:
        operation = operation[:OPERATION_MAX_LENGTH]
    return operation


def hash_request_body(body: bytes) -> str:
    """计算请求体的 SHA-256；空请求体同样返回稳定哈希。"""

    return hashlib.sha256(body).hexdigest()


def validate_idempotency_key(value: str) -> str:
    """校验并返回 ``Idempotency-Key``；非法时抛出 ``InvalidIdempotencyKey``。"""

    candidate = value.strip()
    if not candidate:
        raise InvalidIdempotencyKey("Idempotency-Key 不能为空。")
    if not KEY_MIN_LENGTH <= len(candidate) <= KEY_MAX_LENGTH:
        raise InvalidIdempotencyKey(
            f"Idempotency-Key 长度必须在 {KEY_MIN_LENGTH}～{KEY_MAX_LENGTH} 之间。"
        )
    if not KEY_PATTERN.match(candidate):
        raise InvalidIdempotencyKey(
            "Idempotency-Key 只能包含字母、数字和 . _ ~ : - 字符。"
        )
    return candidate
