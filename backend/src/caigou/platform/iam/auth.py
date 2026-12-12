"""认证适配器协议、JWT 校验与工厂。

本模块不依赖 FastAPI；API 层负责把 :class:`AuthError` 映射为 problem+json。
仅使用 PyJWT + ``PyJWKClient`` 校验签名，不引入完整 OIDC 框架。
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Mapping, Sequence
from typing import Any, Protocol

import httpx
import jwt
from jwt import PyJWKClient
from jwt.exceptions import (
    ExpiredSignatureError,
    ImmatureSignatureError,
    InvalidAlgorithmError,
    InvalidAudienceError,
    InvalidIssuerError,
    InvalidSignatureError,
    MissingRequiredClaimError,
    PyJWKClientConnectionError,
    PyJWKClientError,
    PyJWTError,
)
from jwt.types import Options

from caigou.core.config import Settings, normalize_issuer
from caigou.platform.iam.principal import (
    VerifiedIdentity,
    immutable_claims,
)


logger = logging.getLogger(__name__)

JWKS_HTTP_TIMEOUT_SECONDS = 5
BEARER_TOKEN_MAX_LENGTH = 8192


class AuthError(Exception):
    """认证失败基类；``code`` 与 ``reason`` 用于 API 映射和结构化日志。"""

    code = "TOKEN_INVALID"

    def __init__(
        self,
        reason: str,
        *,
        provider: str = "",
        detail: str | None = None,
    ) -> None:
        super().__init__(reason)
        self.reason = reason
        self.provider = provider
        self.detail = detail


class TokenInvalidError(AuthError):
    code = "TOKEN_INVALID"


class TokenExpiredError(AuthError):
    code = "TOKEN_EXPIRED"


class AuthProviderUnavailableError(AuthError):
    code = "AUTH_PROVIDER_UNAVAILABLE"


class AuthProvider(Protocol):
    name: str

    async def verify(self, token: str) -> VerifiedIdentity: ...


class SigningKeyLike(Protocol):
    key: Any


class JWKClientProtocol(Protocol):
    def get_signing_key_from_jwt(self, token: str) -> SigningKeyLike: ...


def algorithm_from_token(token: str, allowed: Sequence[str], *, provider: str) -> str:
    try:
        header = jwt.get_unverified_header(token)
    except PyJWTError as exc:
        raise TokenInvalidError("MALFORMED_TOKEN", provider=provider) from exc

    algorithm = header.get("alg")
    if not isinstance(algorithm, str) or algorithm not in allowed:
        raise TokenInvalidError("ALGORITHM_NOT_ALLOWED", provider=provider)
    return algorithm


def decode_token(
    token: str,
    key: Any,
    *,
    algorithms: Sequence[str],
    issuer: str,
    audience: str,
    leeway_seconds: int,
    require_subject: bool = True,
    provider: str = "",
) -> Mapping[str, object]:
    """校验签名、exp/nbf/iat、iss、aud，并返回只读 claims。"""

    required_claims = ["exp"]
    if require_subject:
        required_claims.append("sub")

    options: Options = {
        "require": required_claims,
        "verify_signature": True,
        "verify_exp": True,
        "verify_nbf": True,
        "verify_iat": True,
        "verify_aud": bool(audience),
        "verify_iss": False,
    }

    try:
        payload = jwt.decode(
            token,
            key,
            algorithms=list(algorithms),
            audience=audience or None,
            leeway=leeway_seconds,
            options=options,
        )
    except ExpiredSignatureError as exc:
        raise TokenExpiredError("TOKEN_EXPIRED", provider=provider) from exc
    except ImmatureSignatureError as exc:
        raise TokenExpiredError("TOKEN_NOT_YET_VALID", provider=provider) from exc
    except InvalidSignatureError as exc:
        raise TokenInvalidError("INVALID_SIGNATURE", provider=provider) from exc
    except InvalidAudienceError as exc:
        raise TokenInvalidError("AUDIENCE_MISMATCH", provider=provider) from exc
    except InvalidIssuerError as exc:
        raise TokenInvalidError("ISSUER_MISMATCH", provider=provider) from exc
    except InvalidAlgorithmError as exc:
        raise TokenInvalidError("ALGORITHM_NOT_ALLOWED", provider=provider) from exc
    except MissingRequiredClaimError as exc:
        raise TokenInvalidError("MISSING_REQUIRED_CLAIM", provider=provider) from exc
    except PyJWTError as exc:
        raise TokenInvalidError("MALFORMED_TOKEN", provider=provider) from exc

    if issuer:
        token_issuer = payload.get("iss")
        if not isinstance(token_issuer, str) or normalize_issuer(
            token_issuer
        ) != normalize_issuer(issuer):
            raise TokenInvalidError("ISSUER_MISMATCH", provider=provider)

    return immutable_claims(payload)


def _claim_text(claims: Mapping[str, object], *names: str) -> str | None:
    for name in names:
        value = claims.get(name)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return None


class JwtVerifier:
    """基于 JWKS（或 discovery）的 RS256 JWT 校验器。"""

    def __init__(
        self,
        *,
        issuer: str,
        audience: str,
        algorithms: Sequence[str],
        leeway_seconds: int,
        provider_name: str,
        jwks_url: str = "",
        discovery_url: str = "",
        cache_ttl_seconds: int = 300,
        jwk_client: JWKClientProtocol | None = None,
    ) -> None:
        self.issuer = issuer
        self.audience = audience
        self.algorithms = tuple(algorithms)
        self.leeway_seconds = leeway_seconds
        self.provider_name = provider_name
        self._jwks_url = jwks_url
        self._discovery_url = discovery_url
        self._cache_ttl_seconds = cache_ttl_seconds
        self._jwk_client = jwk_client
        self._lock = asyncio.Lock()

    async def verify(self, token: str) -> Mapping[str, object]:
        algorithm_from_token(token, self.algorithms, provider=self.provider_name)
        key = await self._get_signing_key(token)
        return decode_token(
            token,
            key,
            algorithms=self.algorithms,
            issuer=self.issuer,
            audience=self.audience,
            leeway_seconds=self.leeway_seconds,
            provider=self.provider_name,
        )

    async def _get_signing_key(self, token: str) -> Any:
        client = await self._ensure_client()
        try:
            signing_key = await asyncio.to_thread(
                client.get_signing_key_from_jwt, token
            )
        # PyJWKClientError 继承 PyJWTError，必须先于 PyJWTError 捕获；
        # 否则普通 JWKS 故障会被误映射为 401，而规格要求 503。
        except PyJWKClientConnectionError as exc:
            raise AuthProviderUnavailableError(
                "JWKS_UNAVAILABLE", provider=self.provider_name
            ) from exc
        except PyJWKClientError as exc:
            message = str(exc).lower()
            if "unable to find a signing key" in message or "did not contain any" in message:
                raise TokenInvalidError("KEY_NOT_FOUND", provider=self.provider_name) from exc
            raise AuthProviderUnavailableError(
                "JWKS_UNAVAILABLE", provider=self.provider_name
            ) from exc
        except PyJWTError as exc:
            raise TokenInvalidError("MALFORMED_TOKEN", provider=self.provider_name) from exc
        return signing_key.key

    async def _ensure_client(self) -> JWKClientProtocol:
        if self._jwk_client is not None:
            return self._jwk_client
        async with self._lock:
            if self._jwk_client is None:
                jwks_url = self._jwks_url.strip()
                if not jwks_url:
                    jwks_url = await self._discover_jwks_url()
                self._jwk_client = PyJWKClient(
                    jwks_url,
                    cache_keys=True,
                    lifespan=self._cache_ttl_seconds,
                    timeout=JWKS_HTTP_TIMEOUT_SECONDS,
                )
        return self._jwk_client

    async def _discover_jwks_url(self) -> str:
        if not self._discovery_url.strip():
            raise AuthProviderUnavailableError(
                "JWKS_NOT_CONFIGURED", provider=self.provider_name
            )
        try:
            async with httpx.AsyncClient(timeout=JWKS_HTTP_TIMEOUT_SECONDS) as client:
                response = await client.get(self._discovery_url.strip())
        except httpx.HTTPError as exc:
            raise AuthProviderUnavailableError(
                "JWKS_UNAVAILABLE", provider=self.provider_name
            ) from exc

        if response.status_code != 200:
            raise AuthProviderUnavailableError(
                "JWKS_UNAVAILABLE", provider=self.provider_name
            )
        try:
            document = response.json()
        except ValueError as exc:
            raise AuthProviderUnavailableError(
                "JWKS_UNAVAILABLE", provider=self.provider_name
            ) from exc

        jwks_uri = document.get("jwks_uri") if isinstance(document, dict) else None
        if not isinstance(jwks_uri, str) or not jwks_uri.strip():
            raise AuthProviderUnavailableError(
                "JWKS_UNAVAILABLE", provider=self.provider_name
            )
        return jwks_uri


def subject_from_claims(claims: Mapping[str, object], *, provider: str) -> str:
    subject = claims.get("sub")
    if not isinstance(subject, str) or not subject.strip():
        raise TokenInvalidError("SUBJECT_MISSING", provider=provider)
    return subject


def identity_from_claims(
    claims: Mapping[str, object],
    *,
    subject: str,
    issuer: str,
    audience: str,
) -> VerifiedIdentity:
    return VerifiedIdentity(
        subject=subject,
        issuer=issuer,
        audience=audience,
        email=_claim_text(claims, "email"),
        display_name=_claim_text(claims, "name", "preferred_username"),
        claims=claims,
    )


def create_auth_provider(settings: Settings) -> AuthProvider:
    """按配置创建认证适配器；配置非法时抛出 :class:`AuthConfigurationError`。"""

    settings.validate_auth_settings()
    provider_name = settings.provider_name

    if provider_name == "local":
        from caigou.platform.iam.providers.local import LocalAuthProvider

        return LocalAuthProvider(
            secret=settings.local_jwt_secret,
            issuer=settings.oidc_issuer,
            audience=settings.oidc_audience,
            leeway_seconds=settings.auth_clock_skew_seconds,
        )

    verifier = JwtVerifier(
        issuer=settings.oidc_issuer,
        audience=settings.oidc_audience,
        algorithms=settings.oidc_algorithms,
        leeway_seconds=settings.auth_clock_skew_seconds,
        provider_name=provider_name,
        jwks_url=settings.oidc_jwks_url,
        discovery_url=settings.oidc_discovery_url,
        cache_ttl_seconds=settings.jwks_cache_ttl_seconds,
    )

    if provider_name == "dex":
        from caigou.platform.iam.providers.dex import DexAuthProvider

        logger.warning(
            "认证使用 Dex 开发适配器（仅限开发/测试环境，生产必须切换 oidc）",
            extra={"event": "AUTH_PROVIDER_DEX_ENABLED", "provider": "dex"},
        )
        return DexAuthProvider(verifier)

    from caigou.platform.iam.providers.oidc import OidcAuthProvider

    return OidcAuthProvider(verifier)
