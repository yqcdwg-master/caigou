"""FastAPI 认证依赖：解析 Bearer、调用 provider 并映射 problem+json。"""

from __future__ import annotations

import logging
import uuid
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from caigou.api.errors import ApiError
from caigou.core.config import AuthConfigurationError, get_settings
from caigou.db.session import get_session
from caigou.platform.iam.auth import (
    BEARER_TOKEN_MAX_LENGTH,
    AuthProvider,
    AuthProviderUnavailableError,
    TokenExpiredError,
    TokenInvalidError,
)
from caigou.platform.iam.principal import Principal
from caigou.platform.iam.repository import IamRepository
from caigou.platform.iam.security_audit import (
    ACTION_USER_DISABLED,
    ACTION_USER_NOT_PROVISIONED,
    AGGREGATE_IAM_USER,
    NIL_UUID,
    REASON_USER_DISABLED,
    REASON_USER_NOT_PROVISIONED,
    DatabaseSecurityAuditSink,
    SecurityAuditEvent,
    SecurityAuditSink,
    record_security_audit,
    resolve_client_ip,
)
from caigou.platform.iam.service import (
    UserDisabledError,
    UserNotProvisionedError,
    authenticate,
)


logger = logging.getLogger("caigou.security")


def request_client_ip(request: Request) -> str | None:
    """按可信代理配置解析客户端 IP；默认取直连地址。"""

    return resolve_client_ip(
        direct_ip=request.client.host if request.client else None,
        forwarded_for=request.headers.get("X-Forwarded-For"),
        trusted_proxy_count=get_settings().trusted_proxy_count,
    )


def request_trace_id(request: Request) -> str:
    return getattr(request.state, "trace_id", "")


def build_security_audit_event(
    request: Request,
    *,
    action: str,
    reason: str,
    actor_id: uuid.UUID | None,
    aggregate_id: uuid.UUID,
    after_json: dict[str, object] | None = None,
    aggregate_type: str = AGGREGATE_IAM_USER,
) -> SecurityAuditEvent:
    """从请求上下文构造审计事件，只携带必要的非敏感字段。"""

    return SecurityAuditEvent(
        action=action,
        reason=reason,
        actor_id=actor_id,
        aggregate_id=aggregate_id,
        trace_id=request_trace_id(request),
        path=request.url.path,
        ip_address=request_client_ip(request),
        aggregate_type=aggregate_type,
        after_json=after_json,
    )


def _log_security_event(
    request: Request,
    *,
    event: str,
    reason: str,
    provider: str,
) -> None:
    trace_id = request_trace_id(request)
    logger.warning(
        "security_event",
        extra={
            "event": event,
            "traceId": trace_id,
            "requestId": request.headers.get("X-Request-Id", trace_id),
            "reason": reason,
            "path": request.url.path,
            "ip": request_client_ip(request) or "",
            "provider": provider,
        },
    )


def get_security_audit_sink(request: Request) -> SecurityAuditSink:
    """返回审计写入目标；测试通过 dependency_overrides 注入内存实现。"""

    return DatabaseSecurityAuditSink()


def get_auth_provider(request: Request) -> AuthProvider:
    provider: AuthProvider | None = getattr(
        request.app.state, "auth_provider", None
    )
    if provider is None:
        # 正常启动时在 lifespan 中创建；缺失视为认证服务不可用，不降级放行。
        _log_security_event(
            request,
            event="AUTH_PROVIDER_UNAVAILABLE",
            reason="PROVIDER_NOT_INITIALIZED",
            provider="",
        )
        raise ApiError(
            status_code=503,
            code="AUTH_PROVIDER_UNAVAILABLE",
            title="认证服务暂不可用",
            detail="请稍后重试。",
        )
    return provider


def get_iam_repository(
    session: Annotated[AsyncSession, Depends(get_session)],
) -> IamRepository:
    return IamRepository(session)


def read_bearer_token(request: Request) -> str:
    header = request.headers.get("Authorization")
    if not header:
        _log_security_event(
            request,
            event="AUTH_TOKEN_REJECTED",
            reason="MISSING_AUTHORIZATION",
            provider="",
        )
        raise ApiError(
            status_code=401,
            code="UNAUTHENTICATED",
            title="未提供认证信息",
            detail="请先登录。",
        )

    scheme, _, token = header.partition(" ")
    token = token.strip()
    if scheme.lower() != "bearer" or not token:
        _log_security_event(
            request,
            event="AUTH_TOKEN_REJECTED",
            reason="MALFORMED_AUTHORIZATION",
            provider="",
        )
        raise ApiError(
            status_code=401,
            code="UNAUTHENTICATED",
            title="未提供认证信息",
            detail="Authorization 必须使用 Bearer 令牌。",
        )
    if len(token) > BEARER_TOKEN_MAX_LENGTH:
        _log_security_event(
            request,
            event="AUTH_TOKEN_REJECTED",
            reason="TOKEN_TOO_LONG",
            provider="",
        )
        raise ApiError(
            status_code=401,
            code="TOKEN_INVALID",
            title="令牌无效",
            detail="请重新登录。",
        )
    return token


async def get_current_principal(
    request: Request,
    provider: Annotated[AuthProvider, Depends(get_auth_provider)],
    repository: Annotated[IamRepository, Depends(get_iam_repository)],
    sink: Annotated[SecurityAuditSink, Depends(get_security_audit_sink)],
) -> Principal:
    token = read_bearer_token(request)
    try:
        return await authenticate(provider, repository, token)
    except TokenExpiredError as exc:
        _log_security_event(
            request,
            event="AUTH_TOKEN_REJECTED",
            reason=exc.reason,
            provider=exc.provider or provider.name,
        )
        raise ApiError(
            status_code=401,
            code="TOKEN_EXPIRED",
            title="令牌已过期",
            detail="请重新登录。",
        ) from exc
    except TokenInvalidError as exc:
        _log_security_event(
            request,
            event="AUTH_TOKEN_REJECTED",
            reason=exc.reason,
            provider=exc.provider or provider.name,
        )
        raise ApiError(
            status_code=401,
            code="TOKEN_INVALID",
            title="令牌无效",
            detail="请重新登录。",
        ) from exc
    except AuthProviderUnavailableError as exc:
        _log_security_event(
            request,
            event="AUTH_PROVIDER_UNAVAILABLE",
            reason=exc.reason,
            provider=exc.provider or provider.name,
        )
        raise ApiError(
            status_code=503,
            code="AUTH_PROVIDER_UNAVAILABLE",
            title="认证服务暂不可用",
            detail="请稍后重试。",
        ) from exc
    except AuthConfigurationError as exc:
        logger.exception("认证配置错误", extra={"event": "AUTH_CONFIGURATION_ERROR"})
        raise ApiError(
            status_code=503,
            code="AUTH_PROVIDER_UNAVAILABLE",
            title="认证服务暂不可用",
            detail="请稍后重试。",
        ) from exc
    except UserDisabledError as exc:
        await record_security_audit(
            sink,
            build_security_audit_event(
                request,
                action=ACTION_USER_DISABLED,
                reason=REASON_USER_DISABLED,
                actor_id=exc.user_id,
                aggregate_id=exc.user_id,
            ),
        )
        _log_security_event(
            request,
            event="AUTH_USER_DISABLED",
            reason="USER_DISABLED",
            provider=provider.name,
        )
        raise ApiError(
            status_code=403,
            code="USER_DISABLED",
            title="用户已停用",
            detail="当前账号不可用，请联系管理员。",
        ) from exc
    except UserNotProvisionedError as exc:
        await record_security_audit(
            sink,
            build_security_audit_event(
                request,
                action=ACTION_USER_NOT_PROVISIONED,
                reason=REASON_USER_NOT_PROVISIONED,
                actor_id=NIL_UUID,
                aggregate_id=NIL_UUID,
            ),
        )
        _log_security_event(
            request,
            event="AUTH_USER_NOT_PROVISIONED",
            reason="USER_NOT_PROVISIONED",
            provider=provider.name,
        )
        raise ApiError(
            status_code=403,
            code="USER_NOT_PROVISIONED",
            title="用户未开通",
            detail="当前账号尚未开通系统访问权限，请联系管理员。",
        ) from exc
