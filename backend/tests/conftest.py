"""测试级认证环境：保证导入 ``caigou.main`` 时启动守卫能通过。

这些值只用于单元/API 测试，不是任何共享或生产环境的凭据。
"""

import os


os.environ.setdefault("CAIGOU_AUTH_PROVIDER", "local")
os.environ.setdefault(
    "CAIGOU_LOCAL_JWT_SECRET", "unit-test-local-jwt-key-0123456789abcdef"
)
os.environ.setdefault("CAIGOU_AUTH_CLOCK_SKEW_SECONDS", "0")
