from __future__ import annotations

import os
import subprocess
from pathlib import Path
from typing import Any

from .errors import WorktreeError


def worktree_root() -> Path:
    configured = os.environ.get("AGENT_BRIDGE_WORKTREE_ROOT")
    root = Path(configured).expanduser() if configured else Path.home() / ".codex" / "worktrees"
    root.mkdir(parents=True, exist_ok=True)
    return root.resolve()


def branch_name(task_id: str) -> str:
    return f"task/{task_id}"


def default_worktree_path(repo_root: Path, task_id: str) -> Path:
    return worktree_root() / task_id / repo_root.name


def resolve_repo_root(repo_root: str | Path) -> Path:
    candidate = Path(repo_root).expanduser()
    if not candidate.is_dir():
        raise WorktreeError(f"仓库目录不存在: {candidate}")
    try:
        toplevel = _git(candidate, "rev-parse", "--show-toplevel")
    except WorktreeError as exc:
        raise WorktreeError(f"不是有效的 Git 仓库: {candidate}") from exc
    return Path(toplevel).resolve()


def resolve_commit(repo_root: Path, ref: str) -> str:
    try:
        return _git(repo_root, "rev-parse", "--verify", f"{ref}^{{commit}}")
    except WorktreeError as exc:
        raise WorktreeError(f"找不到提交或分支: {ref}") from exc


def branch_exists(repo_root: Path, branch: str) -> bool:
    process = subprocess.run(
        ["git", "-C", str(repo_root), "show-ref", "--verify", "--quiet", f"refs/heads/{branch}"],
        capture_output=True,
        text=True,
        check=False,
    )
    return process.returncode == 0


def ensure_worktree(
    repo_root: str | Path,
    task_id: str,
    base_branch: str,
    existing: dict[str, Any] | None = None,
) -> dict[str, str]:
    """创建或复用任务 worktree；不一致时拒绝而不是静默覆盖。"""
    root = resolve_repo_root(repo_root)
    branch = branch_name(task_id)
    resolve_commit(root, base_branch)

    if existing is not None:
        return _reuse_worktree(root, task_id, branch, existing)

    path = default_worktree_path(root, task_id)
    if path.exists():
        raise WorktreeError(f"worktree 路径已存在但未在交付中登记: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    if branch_exists(root, branch):
        base_sha = resolve_commit(root, branch)
        _git(root, "worktree", "add", str(path), branch)
    else:
        base_sha = resolve_commit(root, base_branch)
        _git(root, "worktree", "add", "-b", branch, str(path), base_sha)
    return {"branch": branch, "worktree": str(path.resolve()), "base_sha": base_sha}


def current_branch(worktree: Path) -> str:
    return _git(worktree, "rev-parse", "--abbrev-ref", "HEAD")


def _reuse_worktree(
    repo_root: Path,
    task_id: str,
    branch: str,
    existing: dict[str, Any],
) -> dict[str, str]:
    recorded_task = existing.get("task_id")
    recorded_branch = existing.get("branch")
    recorded_worktree = existing.get("worktree")
    if recorded_task != task_id:
        raise WorktreeError(f"交付记录的 task_id 不一致: {recorded_task} != {task_id}")
    if recorded_branch != branch:
        raise WorktreeError(f"交付记录的分支不一致: {recorded_branch} != {branch}")
    if not recorded_worktree:
        raise WorktreeError("交付缺少 worktree 记录，不能复用")

    path = Path(str(recorded_worktree)).expanduser()
    if not path.is_dir():
        raise WorktreeError(f"交付记录的 worktree 不存在: {path}")
    resolved = path.resolve()
    if resolved not in _registered_worktrees(repo_root):
        raise WorktreeError(f"worktree 未注册到当前仓库: {resolved}")
    actual_branch = current_branch(resolved)
    if actual_branch != branch:
        raise WorktreeError(f"worktree 当前分支不一致: {actual_branch} != {branch}")

    recorded_sha = existing.get("base_sha")
    base_sha = str(recorded_sha) if recorded_sha else resolve_commit(repo_root, branch)
    return {"branch": branch, "worktree": str(resolved), "base_sha": base_sha}


def _registered_worktrees(repo_root: Path) -> set[Path]:
    output = _git(repo_root, "worktree", "list", "--porcelain")
    paths: set[Path] = set()
    for line in output.splitlines():
        if line.startswith("worktree "):
            paths.add(Path(line[len("worktree ") :]).resolve())
    return paths


def _git(repo_root: Path, *args: str) -> str:
    process = subprocess.run(
        ["git", "-C", str(repo_root), *args],
        capture_output=True,
        text=True,
        check=False,
    )
    if process.returncode != 0:
        detail = (process.stderr or process.stdout).strip()
        raise WorktreeError(f"git {' '.join(args)} 失败: {detail}")
    return process.stdout.strip()
