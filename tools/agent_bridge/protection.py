"""main 分支保护（MGR-05）。

``protect_main`` 通过 ``gh api`` 严格配置 ``main`` 的分支保护：必须经过 PR、
必需 checks 为四个约定名称、分支落后不允许合并、禁止 force push/删除、保留线性
历史，并且管理员同样受约束。本模块不访问真实仓库，测试通过
``AGENT_BRIDGE_GH_BIN`` 注入 fake gh 校验 endpoint 与 payload。
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from . import core, gh
from .delivery_docs import REQUIRED_CHECKS
from .errors import DeliveryError


PROTECTED_BRANCH = "main"
PROTECTION_ENDPOINT = "repos/{owner}/{repo}/branches/main/protection"


def protection_payload() -> dict[str, Any]:
    """构造 GitHub 分支保护 PUT body。

    - ``required_pull_request_reviews`` 存在但审批数为 0：强制走 PR，却不在
      GitHub 层强制自审；业务审批仍由 ``approvals.toml`` 与 PR 记录承担。
    - ``strict=true``：分支落后于 base 时禁止合并。
    - ``enforce_admins=true``：管理员同样受约束。
    - 禁止 force push、删除分支，并要求线性历史。
    """
    return {
        "required_status_checks": {
            "strict": True,
            "contexts": list(REQUIRED_CHECKS),
        },
        "enforce_admins": True,
        "required_pull_request_reviews": {
            "dismiss_stale_reviews": False,
            "require_code_owner_reviews": False,
            "required_approving_review_count": 0,
            "require_last_push_approval": False,
        },
        "restrictions": None,
        "required_linear_history": True,
        "allow_force_pushes": False,
        "allow_deletions": False,
        "block_creations": False,
        "required_conversation_resolution": True,
        "lock_branch": False,
        "allow_fork_syncing": False,
    }


def protect_main(repo_root: str | Path | None = None) -> dict[str, Any]:
    """以幂等方式 PUT 分支保护；失败时返回结构化错误而不是抛出。"""
    worktree = Path(repo_root or core.REPO_ROOT).expanduser().resolve()
    payload = protection_payload()
    try:
        response = gh.gh_api(worktree, "PUT", PROTECTION_ENDPOINT, payload)
    except DeliveryError as exc:
        return {
            "ok": False,
            "branch": PROTECTED_BRANCH,
            "endpoint": PROTECTION_ENDPOINT,
            "payload": payload,
            "error": str(exc),
        }
    return {
        "ok": True,
        "branch": PROTECTED_BRANCH,
        "endpoint": PROTECTION_ENDPOINT,
        "required_checks": list(REQUIRED_CHECKS),
        "payload": payload,
        "response": response,
    }


def format_protect_main(payload: dict[str, Any]) -> str:
    if not payload.get("ok"):
        return f"protect-main failed: {payload.get('error') or '未知错误'}"
    return (
        f"protect-main ok branch={payload['branch']} "
        f"checks={', '.join(payload.get('required_checks') or [])}"
    )


__all__ = [
    "PROTECTED_BRANCH",
    "PROTECTION_ENDPOINT",
    "format_protect_main",
    "protect_main",
    "protection_payload",
]
