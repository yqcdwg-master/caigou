"""本地/测试 provider：仅 HS256，禁止用于生产。"""

from __future__ import annotations

from caigou.platform.iam.auth import (
    algorithm_from_token,
    decode_token,
    identity_from_claims,
    subject_from_claims,
)
from caigou.platform.iam.principal import VerifiedIdentity


LOCAL_ALGORITHMS = ("HS256",)


class LocalAuthProvider:
    name = "local"

    def __init__(
        self,
        *,
        secret: str,
        issuer: str = "",
        audience: str = "",
        leeway_seconds: int = 60,
    ) -> None:
        self._secret = secret
        self._issuer = issuer
        self._audience = audience
        self._leeway_seconds = leeway_seconds

    async def verify(self, token: str) -> VerifiedIdentity:
        algorithm_from_token(token, LOCAL_ALGORITHMS, provider=self.name)
        claims = decode_token(
            token,
            self._secret,
            algorithms=LOCAL_ALGORITHMS,
            issuer=self._issuer,
            audience=self._audience,
            leeway_seconds=self._leeway_seconds,
            provider=self.name,
        )
        return identity_from_claims(
            claims,
            subject=subject_from_claims(claims, provider=self.name),
            issuer=self._issuer,
            audience=self._audience,
        )
