"""认证适配器实现：``local``、``dex``、``oidc``。

适配器只负责校验令牌并返回 :class:`~caigou.platform.iam.principal.VerifiedIdentity`；
系统内用户映射和 Principal 构建由 ``service.py`` 完成。
"""

from caigou.platform.iam.providers.dex import DexAuthProvider
from caigou.platform.iam.providers.local import LocalAuthProvider
from caigou.platform.iam.providers.oidc import OidcAuthProvider


__all__ = ["DexAuthProvider", "LocalAuthProvider", "OidcAuthProvider"]
