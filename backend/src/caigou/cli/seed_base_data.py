"""幂等写入开发/测试基础数据种子。

用法::

    CAIGOU_ENVIRONMENT=local uv run python -m caigou.cli.seed_base_data

生产环境（``prod``/``production``）直接拒绝执行。依赖 ``seed_dev`` 已创建组织。
"""

from __future__ import annotations

import asyncio
import sys

from caigou.core.config import get_settings
from caigou.db.session import async_session_factory
from caigou.platform.base.seed import SeedBaseDataSummary, format_seed_summary, seed_base_data


PRODUCTION_ENVIRONMENTS = frozenset({"prod", "production"})


async def _run() -> SeedBaseDataSummary:
    async with async_session_factory() as session:
        async with session.begin():
            return await seed_base_data(session)


def main() -> int:
    environment = get_settings().environment.strip().lower()
    if environment in PRODUCTION_ENVIRONMENTS:
        print(
            f"seed_base_data 拒绝在 environment={environment} 下执行；"
            "开发种子不得写入生产库。",
            file=sys.stderr,
        )
        return 2

    try:
        summary = asyncio.run(_run())
    except Exception as exc:  # noqa: BLE001 - CLI 边界需要统一转成非零退出码
        print(f"seed_base_data 失败: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1

    print(format_seed_summary(summary))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
