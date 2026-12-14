"""幂等组件的领域错误。"""

from __future__ import annotations


class IdempotencyError(ValueError):
    """幂等组件错误的基类。"""

    code = "IDEMPOTENCY_ERROR"

    def __init__(self, detail: str) -> None:
        super().__init__(detail)
        self.detail = detail


class InvalidIdempotencyKey(IdempotencyError):
    """``Idempotency-Key`` 缺失或格式非法。"""

    code = "VALIDATION_FAILED"
