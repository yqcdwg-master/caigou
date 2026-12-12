"""基础数据与供应商领域包。

导入本包即触发 SPEC-03 权限注册，保证 Web 进程与引导命令看到相同权限集合。
"""

from caigou.platform.base import permissions as _permissions


__all__ = ["_permissions"]
