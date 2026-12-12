from __future__ import annotations

import time
from typing import Any

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from jwt.exceptions import PyJWKClientConnectionError, PyJWKClientError

from caigou.core.config import (
    AuthConfigurationError,
    Settings,
    normalize_issuer,
)
from caigou.platform.iam import auth as auth_module
from caigou.platform.iam.auth import (
    AuthProviderUnavailableError,
    JwtVerifier,
    TokenExpiredError,
    TokenInvalidError,
)
from caigou.platform.iam.providers.dex import DexAuthProvider
from caigou.platform.iam.providers.local import LocalAuthProvider
from caigou.platform.iam.providers.oidc import OidcAuthProvider
from caigou.platform.iam.security_audit import resolve_client_ip


ISSUER = "https://issuer.test"
AUDIENCE = "caigou-web"
STRONG_LOCAL_SECRET = "unit-test-local-jwt-key-0123456789abcdef"

PRIVATE_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
PUBLIC_KEY = PRIVATE_KEY.public_key()
OTHER_PRIVATE_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)


class _SigningKey:
    def __init__(self, key: Any) -> None:
        self.key = key


class FakeJWKClient:
    def __init__(self, key: Any = None, error: Exception | None = None) -> None:
        self._key = key
        self._error = error

    def get_signing_key_from_jwt(self, token: str) -> _SigningKey:
        if self._error is not None:
            raise self._error
        return _SigningKey(self._key)


class FakeHttpResponse:
    def __init__(
        self,
        *,
        status_code: int = 200,
        payload: Any = None,
        json_error: Exception | None = None,
    ) -> None:
        self.status_code = status_code
        self._payload = payload
        self._json_error = json_error

    def json(self) -> Any:
        if self._json_error is not None:
            raise self._json_error
        return self._payload


class FakeAsyncHttpClient:
    def __init__(self, response: FakeHttpResponse) -> None:
        self._response = response
        self.requested_urls: list[str] = []

    async def __aenter__(self) -> FakeAsyncHttpClient:
        return self

    async def __aexit__(self, *_: object) -> bool:
        return False

    async def get(self, url: str) -> FakeHttpResponse:
        self.requested_urls.append(url)
        return self._response


def _patch_httpx(
    monkeypatch: pytest.MonkeyPatch,
    response: FakeHttpResponse,
    holder: list[FakeAsyncHttpClient] | None = None,
) -> None:
    def factory(**_: Any) -> FakeAsyncHttpClient:
        client = FakeAsyncHttpClient(response)
        if holder is not None:
            holder.append(client)
        return client

    monkeypatch.setattr(auth_module.httpx, "AsyncClient", factory)


def _discovery_verifier() -> JwtVerifier:
    return JwtVerifier(
        issuer=ISSUER,
        audience=AUDIENCE,
        algorithms=("RS256",),
        leeway_seconds=0,
        provider_name="oidc",
        discovery_url="https://issuer.test/.well-known/openid-configuration",
    )


def _claims(**overrides: Any) -> dict[str, Any]:
    now = int(time.time())
    claims: dict[str, Any] = {
        "iss": ISSUER,
        "aud": AUDIENCE,
        "sub": "user-1",
        "iat": now,
        "exp": now + 300,
        "email": "user@example.com",
        "name": "测试用户",
    }
    claims.update(overrides)
    return claims


def _sign(
    claims: dict[str, Any],
    *,
    key: Any = PRIVATE_KEY,
    algorithm: str = "RS256",
) -> str:
    return jwt.encode(claims, key, algorithm=algorithm, headers={"kid": "test-key"})


def _verifier(client: FakeJWKClient, *, issuer: str = ISSUER) -> JwtVerifier:
    return JwtVerifier(
        issuer=issuer,
        audience=AUDIENCE,
        algorithms=("RS256",),
        leeway_seconds=0,
        provider_name="oidc",
        jwk_client=client,
    )


async def test_valid_rs256_token_is_accepted() -> None:
    token = _sign(_claims())
    provider = OidcAuthProvider(_verifier(FakeJWKClient(PUBLIC_KEY)))

    identity = await provider.verify(token)

    assert identity.subject == "user-1"
    assert identity.email == "user@example.com"
    assert identity.display_name == "测试用户"
    assert identity.issuer == ISSUER
    assert identity.audience == AUDIENCE


async def test_issuer_trailing_slash_is_normalized() -> None:
    token = _sign(_claims())
    verifier = _verifier(FakeJWKClient(PUBLIC_KEY), issuer=ISSUER + "/")

    claims = await verifier.verify(token)

    assert claims["iss"] == ISSUER
    assert normalize_issuer(ISSUER + "/") == ISSUER


async def test_invalid_signature_is_rejected() -> None:
    token = _sign(_claims(), key=OTHER_PRIVATE_KEY)
    verifier = _verifier(FakeJWKClient(PUBLIC_KEY))

    with pytest.raises(TokenInvalidError):
        await verifier.verify(token)


async def test_expired_token_maps_to_token_expired() -> None:
    now = int(time.time())
    token = _sign(_claims(iat=now - 300, exp=now - 10))

    with pytest.raises(TokenExpiredError):
        await _verifier(FakeJWKClient(PUBLIC_KEY)).verify(token)


async def test_not_yet_valid_nbf_maps_to_token_expired() -> None:
    token = _sign(_claims(nbf=int(time.time()) + 60))

    with pytest.raises(TokenExpiredError):
        await _verifier(FakeJWKClient(PUBLIC_KEY)).verify(token)


async def test_future_iat_maps_to_token_expired() -> None:
    now = int(time.time())
    token = _sign(_claims(iat=now + 120, exp=now + 300))

    with pytest.raises(TokenExpiredError):
        await _verifier(FakeJWKClient(PUBLIC_KEY)).verify(token)


async def test_wrong_issuer_is_rejected() -> None:
    token = _sign(_claims(iss="https://evil.test"))

    with pytest.raises(TokenInvalidError):
        await _verifier(FakeJWKClient(PUBLIC_KEY)).verify(token)


async def test_wrong_audience_is_rejected() -> None:
    token = _sign(_claims(aud="another-api"))

    with pytest.raises(TokenInvalidError):
        await _verifier(FakeJWKClient(PUBLIC_KEY)).verify(token)


async def test_alg_none_is_rejected() -> None:
    token = jwt.encode(_claims(), key=None, algorithm="none")

    with pytest.raises(TokenInvalidError):
        await _verifier(FakeJWKClient(PUBLIC_KEY)).verify(token)


async def test_hs256_token_is_rejected_by_rs256_whitelist() -> None:
    token = _sign(
        _claims(), key="shared-secret-for-testing-0123456789", algorithm="HS256"
    )

    with pytest.raises(TokenInvalidError):
        await _verifier(FakeJWKClient(PUBLIC_KEY)).verify(token)


async def test_jwks_unavailable_maps_to_provider_unavailable() -> None:
    client = FakeJWKClient(error=PyJWKClientConnectionError("connection refused"))

    with pytest.raises(AuthProviderUnavailableError):
        await _verifier(client).verify(_sign(_claims()))


async def test_unknown_kid_is_token_invalid_not_unavailable() -> None:
    client = FakeJWKClient(
        error=PyJWKClientError('Unable to find a signing key that matches: "test-key"')
    )

    with pytest.raises(TokenInvalidError):
        await _verifier(client).verify(_sign(_claims()))


async def test_generic_jwks_client_error_maps_to_provider_unavailable() -> None:
    client = FakeJWKClient(error=PyJWKClientError("JWKS endpoint returned 500"))

    with pytest.raises(AuthProviderUnavailableError):
        await _verifier(client).verify(_sign(_claims()))


async def test_discovery_success_resolves_jwks_and_verifies_token(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    holder: list[FakeAsyncHttpClient] = []
    _patch_httpx(
        monkeypatch,
        FakeHttpResponse(payload={"jwks_uri": "https://issuer.test/keys"}),
        holder,
    )
    created_urls: list[str] = []

    class RecordingJWKClient:
        def __init__(self, uri: str, **_: Any) -> None:
            created_urls.append(uri)

        def get_signing_key_from_jwt(self, token: str) -> _SigningKey:
            return _SigningKey(PUBLIC_KEY)

    monkeypatch.setattr(auth_module, "PyJWKClient", RecordingJWKClient)

    claims = await _discovery_verifier().verify(_sign(_claims()))

    assert claims["sub"] == "user-1"
    assert holder[0].requested_urls == [
        "https://issuer.test/.well-known/openid-configuration"
    ]
    assert created_urls == ["https://issuer.test/keys"]


@pytest.mark.parametrize(
    "response",
    [
        FakeHttpResponse(status_code=500),
        FakeHttpResponse(json_error=ValueError("invalid json")),
        FakeHttpResponse(payload={}),
        FakeHttpResponse(payload={"jwks_uri": ""}),
        FakeHttpResponse(payload={"jwks_uri": 123}),
    ],
)
async def test_discovery_failures_map_to_provider_unavailable(
    monkeypatch: pytest.MonkeyPatch,
    response: FakeHttpResponse,
) -> None:
    _patch_httpx(monkeypatch, response)

    with pytest.raises(AuthProviderUnavailableError):
        await _discovery_verifier().verify(_sign(_claims()))


async def test_dex_maps_federated_user_id_and_never_uses_opaque_sub() -> None:
    opaque_sub = "CglkZXYtYWRtaW4SBWxvY2Fs"
    token = _sign(
        _claims(
            sub=opaque_sub,
            federated_claims={"connector_id": "local", "user_id": "dev-admin"},
        )
    )
    provider = DexAuthProvider(_verifier(FakeJWKClient(PUBLIC_KEY)))

    identity = await provider.verify(token)

    assert identity.subject == "dev-admin"
    assert identity.subject != opaque_sub


async def test_dex_trims_federated_user_id() -> None:
    token = _sign(
        _claims(
            sub="CglkZXYtYWRtaW4SBWxvY2Fs",
            federated_claims={"connector_id": "local", "user_id": " dev-admin "},
        )
    )
    provider = DexAuthProvider(_verifier(FakeJWKClient(PUBLIC_KEY)))

    identity = await provider.verify(token)

    assert identity.subject == "dev-admin"


@pytest.mark.parametrize(
    "federated_claims",
    [
        None,
        {"connector_id": "github", "user_id": "dev-admin"},
        {"connector_id": "local", "user_id": ""},
        {"connector_id": "local", "user_id": "   "},
        {"connector_id": "local", "user_id": 123},
    ],
)
async def test_dex_invalid_federated_claims_are_token_invalid(
    federated_claims: Any,
) -> None:
    claims = _claims(sub="CglkZXYtYWRtaW4SBWxvY2Fs")
    if federated_claims is not None:
        claims["federated_claims"] = federated_claims
    token = _sign(claims)
    provider = DexAuthProvider(_verifier(FakeJWKClient(PUBLIC_KEY)))

    with pytest.raises(TokenInvalidError) as exc_info:
        await provider.verify(token)

    assert exc_info.value.reason == "FEDERATED_CLAIMS_INVALID"


async def test_dex_requires_federated_claims_even_with_valid_sub() -> None:
    token = _sign(_claims(sub="dev-admin"))
    provider = DexAuthProvider(_verifier(FakeJWKClient(PUBLIC_KEY)))

    with pytest.raises(TokenInvalidError):
        await provider.verify(token)


async def test_local_provider_accepts_hs256() -> None:
    token = jwt.encode(_claims(), STRONG_LOCAL_SECRET, algorithm="HS256")
    provider = LocalAuthProvider(
        secret=STRONG_LOCAL_SECRET,
        issuer=ISSUER,
        audience=AUDIENCE,
        leeway_seconds=0,
    )

    identity = await provider.verify(token)

    assert identity.subject == "user-1"


async def test_local_provider_rejects_non_hs256() -> None:
    token = _sign(_claims())
    provider = LocalAuthProvider(
        secret=STRONG_LOCAL_SECRET,
        issuer=ISSUER,
        audience=AUDIENCE,
        leeway_seconds=0,
    )

    with pytest.raises(TokenInvalidError):
        await provider.verify(token)


def _settings(**overrides: Any) -> Settings:
    values: dict[str, Any] = {
        "environment": "local",
        "auth_provider": "local",
        "local_jwt_secret": STRONG_LOCAL_SECRET,
    }
    values.update(overrides)
    return Settings(_env_file=None, **values)


def _dex_settings(**overrides: Any) -> Settings:
    values: dict[str, Any] = {
        "environment": "local",
        "auth_provider": "dex",
        "auth_token_kind": "id_token",
        "oidc_issuer": ISSUER,
        "oidc_audience": AUDIENCE,
        "oidc_jwks_url": "https://issuer.test/keys",
        "oidc_algorithms": ["RS256"],
        "local_jwt_secret": "",
    }
    values.update(overrides)
    return _settings(**values)


def _prod_oidc_settings(**overrides: Any) -> Settings:
    values: dict[str, Any] = {
        "environment": "prod",
        "debug": False,
        "auth_provider": "oidc",
        "auth_token_kind": "access_token_jwt",
        "oidc_issuer": "https://sso.internal.corp",
        "oidc_audience": "caigou-api",
        "oidc_jwks_url": "https://sso.internal.corp/jwks",
        "oidc_algorithms": ["RS256"],
        "local_jwt_secret": "",
    }
    values.update(overrides)
    return _settings(**values)


@pytest.mark.parametrize("provider", ["dex", "local"])
def test_production_rejects_non_oidc_providers(provider: str) -> None:
    settings = _prod_oidc_settings(auth_provider=provider)

    with pytest.raises(AuthConfigurationError):
        settings.validate_auth_settings()


def test_production_rejects_debug_true() -> None:
    settings = _prod_oidc_settings(debug=True)

    with pytest.raises(AuthConfigurationError):
        settings.validate_auth_settings()


def test_production_rejects_example_issuer() -> None:
    settings = _prod_oidc_settings(oidc_issuer="https://example.com/sso")

    with pytest.raises(AuthConfigurationError):
        settings.validate_auth_settings()


def test_production_accepts_complete_oidc_config() -> None:
    _prod_oidc_settings().validate_auth_settings()


def test_production_rejects_weak_local_secret() -> None:
    settings = _prod_oidc_settings(local_jwt_secret="secret")

    with pytest.raises(AuthConfigurationError):
        settings.validate_auth_settings()


def test_local_provider_requires_non_empty_secret() -> None:
    settings = _settings(local_jwt_secret="")

    with pytest.raises(AuthConfigurationError):
        settings.validate_auth_settings()


def test_local_provider_rejects_example_secret() -> None:
    settings = _settings(local_jwt_secret="change-me")

    with pytest.raises(AuthConfigurationError):
        settings.validate_auth_settings()


def test_local_provider_rejected_outside_local_or_test() -> None:
    settings = _settings(environment="staging")

    with pytest.raises(AuthConfigurationError):
        settings.validate_auth_settings()


def test_dex_requires_issuer_audience_and_jwks() -> None:
    with pytest.raises(AuthConfigurationError):
        _dex_settings(oidc_issuer="").validate_auth_settings()
    with pytest.raises(AuthConfigurationError):
        _dex_settings(oidc_audience="").validate_auth_settings()
    with pytest.raises(AuthConfigurationError):
        _dex_settings(oidc_jwks_url="", oidc_discovery_url="").validate_auth_settings()


def test_oidc_rejects_hs256_and_none_algorithms() -> None:
    for algorithm in ("HS256", "none", "RS512"):
        settings = _prod_oidc_settings(oidc_algorithms=[algorithm])
        with pytest.raises(AuthConfigurationError):
            settings.validate_auth_settings()


def test_oidc_requires_explicit_token_kind() -> None:
    settings = _prod_oidc_settings(auth_token_kind="id_token")

    with pytest.raises(AuthConfigurationError):
        settings.validate_auth_settings()


def test_resolve_client_ip_defaults_to_direct_address() -> None:
    assert (
        resolve_client_ip(
            direct_ip="198.51.100.10",
            forwarded_for="203.0.113.9",
            trusted_proxy_count=0,
        )
        == "198.51.100.10"
    )


def test_resolve_client_ip_uses_trusted_proxy_chain() -> None:
    forwarded = "203.0.113.7, 10.0.0.9"
    assert (
        resolve_client_ip(
            direct_ip="10.0.0.1", forwarded_for=forwarded, trusted_proxy_count=1
        )
        == "10.0.0.9"
    )
    assert (
        resolve_client_ip(
            direct_ip="10.0.0.1", forwarded_for=forwarded, trusted_proxy_count=2
        )
        == "203.0.113.7"
    )


def test_resolve_client_ip_falls_back_when_chain_too_short() -> None:
    assert (
        resolve_client_ip(
            direct_ip="10.0.0.1",
            forwarded_for="203.0.113.7",
            trusted_proxy_count=3,
        )
        == "10.0.0.1"
    )


def test_resolve_client_ip_handles_missing_values() -> None:
    assert (
        resolve_client_ip(
            direct_ip=None, forwarded_for=None, trusted_proxy_count=0
        )
        is None
    )
