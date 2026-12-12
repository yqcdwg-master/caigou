"""生产 OIDC provider：校验 JWT access token，使用标准 ``sub`` 作为身份键。"""

from __future__ import annotations

from caigou.platform.iam.auth import (
    JwtVerifier,
    identity_from_claims,
    subject_from_claims,
)
from caigou.platform.iam.principal import VerifiedIdentity


class OidcAuthProvider:
    name = "oidc"

    def __init__(self, verifier: JwtVerifier) -> None:
        self._verifier = verifier

    async def verify(self, token: str) -> VerifiedIdentity:
        claims = await self._verifier.verify(token)
        return identity_from_claims(
            claims,
            subject=subject_from_claims(claims, provider=self.name),
            issuer=self._verifier.issuer,
            audience=self._verifier.audience,
        )
