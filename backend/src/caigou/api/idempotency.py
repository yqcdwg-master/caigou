"""幂等键的 FastAPI 依赖。"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Annotated
from uuid import UUID

from fastapi import Depends, Request

from caigou.api.auth import get_current_principal
from caigou.api.errors import ApiError
from caigou.platform.iam.principal import Principal
from caigou.platform.ops.idempotency.errors import InvalidIdempotencyKey
from caigou.platform.ops.idempotency.service import (
    IDEMPOTENCY_HEADER,
    hash_request_body,
    operation_for,
    validate_idempotency_key,
)


@dataclass(frozen=True, slots=True)
class IdempotencyContext:
    """一次关键命令的幂等作用域。"""

    actor_id: UUID
    operation: str
    key: str
    request_hash: str


async def get_idempotency_context(
    request: Request,
    principal: Annotated[Principal, Depends(get_current_principal)],
) -> IdempotencyContext:
    """解析并校验 ``Idempotency-Key``；只在认证通过后执行。"""

    raw_key = request.headers.get(IDEMPOTENCY_HEADER)
    if raw_key is None:
        raise ApiError(
            status_code=400,
            code="VALIDATION_FAILED",
            title="缺少幂等键",
            detail="关键命令必须携带 Idempotency-Key 请求头。",
            field_errors=[{"field": IDEMPOTENCY_HEADER, "message": "必填"}],
        )
    try:
        key = validate_idempotency_key(raw_key)
    except InvalidIdempotencyKey as exc:
        raise ApiError(
            status_code=400,
            code="VALIDATION_FAILED",
            title="幂等键非法",
            detail=exc.detail,
            field_errors=[{"field": IDEMPOTENCY_HEADER, "message": exc.detail}],
        ) from exc

    body = await request.body()
    return IdempotencyContext(
        actor_id=principal.user_id,
        operation=operation_for(request.method, request.url.path),
        key=key,
        request_hash=hash_request_body(body),
    )


__all__ = ["IdempotencyContext", "get_idempotency_context"]
