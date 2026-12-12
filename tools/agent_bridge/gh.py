"""gh CLI 网关（MGR-05）：PR 读取、checks 校验和分支保护。

所有 gh 调用都使用 argv 数组、``check=False``、显式超时和结构化错误；
不直接调用 GitHub REST API，也不读写令牌。本模块不修改工作树文件。
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

from . import core
from .errors import DeliveryError


PR_VIEW_FIELDS = (
    "number,url,headRefOid,headRefName,baseRefName,isDraft,state,"
    "mergeable,statusCheckRollup,mergeCommit"
)
GH_TIMEOUT_SECONDS = 120


def run_gh(
    worktree: str | Path,
    args: list[str],
    *,
    timeout: float = GH_TIMEOUT_SECONDS,
    input_text: str | None = None,
) -> subprocess.CompletedProcess[str]:
    binary = core.gh_bin()
    try:
        return subprocess.run(
            [binary, *args],
            cwd=str(Path(worktree).expanduser()),
            capture_output=True,
            text=True,
            check=False,
            timeout=timeout,
            input=input_text,
        )
    except subprocess.TimeoutExpired as exc:
        raise DeliveryError(f"gh {' '.join(args)} 超时") from exc
    except OSError as exc:
        raise DeliveryError(f"无法执行 gh: {exc}") from exc


def gh_json(worktree: str | Path, args: list[str]) -> Any:
    process = run_gh(worktree, args)
    if process.returncode != 0:
        detail = (process.stderr or process.stdout).strip()
        raise DeliveryError(f"gh {' '.join(args)} 失败: {detail}")
    try:
        return json.loads(process.stdout)
    except json.JSONDecodeError as exc:
        raise DeliveryError(f"gh {' '.join(args)} 未返回合法 JSON: {exc}") from exc


def view_pr(
    worktree: str | Path,
    branch: str,
    *,
    allow_missing: bool,
) -> dict[str, Any] | None:
    process = run_gh(worktree, ["pr", "view", branch, "--json", PR_VIEW_FIELDS])
    if process.returncode != 0:
        if allow_missing:
            return None
        detail = (process.stderr or process.stdout).strip()
        raise DeliveryError(f"gh pr view {branch} 失败: {detail}")
    try:
        payload = json.loads(process.stdout)
    except json.JSONDecodeError as exc:
        raise DeliveryError(f"gh pr view 未返回合法 JSON: {exc}") from exc
    if not isinstance(payload, dict):
        raise DeliveryError("gh pr view 返回值必须是 JSON 对象")
    return payload


def require_pr_shape(view: dict[str, Any], branch: str) -> None:
    head = view.get("headRefName")
    base = view.get("baseRefName")
    if head is not None and head != branch:
        raise DeliveryError(f"PR head 必须是 {branch}，实际 {head}")
    if base is not None and base != "main":
        raise DeliveryError(f"PR base 必须是 main，实际 {base}")
    if view.get("state") not in {None, "OPEN"}:
        raise DeliveryError(f"PR 状态不是 OPEN: {view.get('state')}")


def check_entry_state(entry: dict[str, Any]) -> str:
    conclusion = entry.get("conclusion")
    if conclusion:
        return str(conclusion).upper()
    state = entry.get("state")
    if state:
        return str(state).upper()
    return ""


def verify_required_checks(
    view: dict[str, Any],
    required: list[str],
) -> list[str]:
    """校验 PR statusCheckRollup 中每个必需 check 均成功，返回必需名称列表。"""
    rollup = view.get("statusCheckRollup") or []
    observed: dict[str, dict[str, Any]] = {}
    for entry in rollup:
        if not isinstance(entry, dict):
            continue
        name = entry.get("name") or entry.get("context")
        if name:
            observed[str(name)] = entry
    missing = [name for name in required if name not in observed]
    if missing:
        raise DeliveryError(f"必需的 checks 尚未出现: {', '.join(missing)}")
    failed: list[str] = []
    for name in required:
        state = check_entry_state(observed[name])
        if state != "SUCCESS":
            failed.append(f"{name}={state or 'UNKNOWN'}")
    if failed:
        raise DeliveryError(f"必需 checks 未全部成功: {', '.join(failed)}")
    return list(required)


def gh_api(
    worktree: str | Path,
    method: str,
    endpoint: str,
    payload: dict[str, Any],
) -> Any:
    """调用 ``gh api``，payload 通过 stdin 传入，避免命令行泄漏或转义问题。"""
    args = [
        "api",
        "--method",
        method,
        "-H",
        "Accept: application/vnd.github+json",
        "--input",
        "-",
        endpoint,
    ]
    try:
        process = run_gh(worktree, args, input_text=json.dumps(payload, ensure_ascii=False))
    except DeliveryError:
        raise
    if process.returncode != 0:
        detail = (process.stderr or process.stdout).strip()
        raise DeliveryError(f"gh api {method} {endpoint} 失败: {detail}")
    output = (process.stdout or "").strip()
    if not output:
        return {}
    try:
        return json.loads(output)
    except json.JSONDecodeError as exc:
        raise DeliveryError(f"gh api {method} {endpoint} 未返回合法 JSON: {exc}") from exc


__all__ = [
    "GH_TIMEOUT_SECONDS",
    "PR_VIEW_FIELDS",
    "check_entry_state",
    "gh_api",
    "gh_json",
    "require_pr_shape",
    "run_gh",
    "verify_required_checks",
    "view_pr",
]
