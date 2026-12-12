"""Dex 开发适配器：校验 ``id_token``，用 ``federated_claims.user_id`` 映射身份。

Dex 2.41.1 的 ``sub`` 是 opaque 编码，不等于 ``staticPasswords.userID``，因此
**禁止**使用 ``sub`` 作为 ``iam.app_user.subject``。必须校验
``federated_claims.connector_id == "local"`` 并使用非空 ``user_id``。
"""

from __future__ import annotations

from collections.abc import Mapping

from caigou.platform.iam.auth import (
    JwtVerifier,
    TokenInvalidError,
    identity_from_claims,
)
from caigou.platform.iam.principal import VerifiedIdentity


LOCAL_CONNECTOR_ID = "local"
FEDERATED_CLAIMS_REASON = "FEDERATED_CLAIMS_INVALID"


def _federated_subject(claims: Mapping[str, object]) -> str:
    federated = claims.get("federated_claims")
    if not isinstance(federated, Mapping):
        raise TokenInvalidError(FEDERATED_CLAIMS_REASON, provider="dex")

    connector_id = federated.get("connector_id")
    user_id = federated.get("user_id")
    if connector_id != LOCAL_CONNECTOR_ID:
        raise TokenInvalidError(FEDERATED_CLAIMS_REASON, provider="dex")
    if not isinstance(user_id, str) or not user_id.strip():
        raise TokenInvalidError(FEDERATED_CLAIMS_REASON, provider="dex")
    # 前后空格会导致与 seed_dev 的 subject 映射不一致，统一返回 trim 后的值。
    return user_id.strip()


class DexAuthProvider:
    name = "dex"

    def __init__(self, verifier: JwtVerifier) -> None:
        self._verifier = verifier

    async def verify(self, token: str) -> VerifiedIdentity:
        claims = await self._verifier.verify(token)
        return identity_from_claims(
            claims,
            subject=_federated_subject(claims),
            issuer=self._verifier.issuer,
            audience=self._verifier.audience,
        )
