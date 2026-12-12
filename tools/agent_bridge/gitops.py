"""受控 Git 网关（MGR-04）。

所有 Git 调用都使用 argv 数组、``check=False``、显式超时和结构化错误；
在参数层面拒绝 merge/rebase/reset/clean、main 推送、force push 以及删除非任务分支。
上层（publish）只能通过本模块执行 Git 读写，避免散落的 subprocess 调用。
"""

from __future__ import annotations

import os
import subprocess
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .errors import BridgeError


DEFAULT_TIMEOUT_SECONDS = 60
TASK_BRANCH_PREFIX = "task/"
FORBIDDEN_SUBCOMMANDS = (
    "merge",
    "rebase",
    "reset",
    "clean",
    "filter-branch",
    "cherry-pick",
    "revert",
    "update-ref",
)
FORBIDDEN_PUSH_FLAGS = (
    "-f",
    "--force",
    "--force-with-lease",
    "--force-if-includes",
    "--mirror",
    "--all",
    "--tags",
    "--prune",
)


class GitError(BridgeError):
    """受控 Git 命令被拒绝或执行失败。"""


@dataclass(frozen=True)
class GitResult:
    args: tuple[str, ...]
    returncode: int
    stdout: str
    stderr: str


@dataclass(frozen=True)
class Change:
    status: str
    path: str
    original: str | None = None

    @property
    def deleted(self) -> bool:
        return "D" in self.status

    @property
    def renamed(self) -> bool:
        return "R" in self.status


def _validate_git_args(args: Sequence[str]) -> None:
    if not args:
        raise GitError("Git 命令不能为空")
    subcommand = args[0]
    if subcommand in FORBIDDEN_SUBCOMMANDS:
        raise GitError(f"禁止执行 git {subcommand}")

    if subcommand == "push":
        for arg in args[1:]:
            if arg in FORBIDDEN_PUSH_FLAGS:
                raise GitError(f"禁止 force push 或删除远端引用: {arg}")
            if arg.startswith("+"):
                raise GitError(f"禁止 force refspec: {arg}")
            if _references_main(arg):
                raise GitError("禁止向 main 推送")

    if subcommand == "branch" and any(
        arg in {"-D", "-d", "--delete"} for arg in args[1:]
    ):
        names = [arg for arg in args[1:] if not arg.startswith("-")]
        if len(names) != 1 or not is_task_branch(names[0]):
            raise GitError("只允许删除 task/<TASK-ID> 分支")


def _references_main(value: str) -> bool:
    cleaned = value.strip()
    if cleaned in {"main", "refs/heads/main", "heads/main"}:
        return True
    if cleaned.startswith("refs/heads/main"):
        return True
    if ":" in cleaned:
        _, destination = cleaned.rsplit(":", 1)
        if destination.strip() in {"main", "refs/heads/main"}:
            return True
    return False


def is_task_branch(branch: str) -> bool:
    if not branch.startswith(TASK_BRANCH_PREFIX):
        return False
    task_id = branch[len(TASK_BRANCH_PREFIX) :]
    return bool(task_id) and "/" not in task_id and ".." not in task_id and task_id != "main"


def require_task_branch(branch: str) -> str:
    if not is_task_branch(branch):
        raise GitError(f"分支必须是 task/<TASK-ID>，不能是 main 或其他分支: {branch}")
    return branch


def run_git(
    worktree: str | Path,
    args: Sequence[str],
    *,
    timeout: float = DEFAULT_TIMEOUT_SECONDS,
    env: Mapping[str, str] | None = None,
) -> GitResult:
    argv = list(args)
    _validate_git_args(argv)
    environment = os.environ.copy()
    if env:
        environment.update(env)
    try:
        process = subprocess.run(
            ["git", "-C", str(Path(worktree).expanduser()), *argv],
            capture_output=True,
            text=True,
            check=False,
            timeout=timeout,
            env=environment,
        )
    except subprocess.TimeoutExpired as exc:
        raise GitError(f"git {' '.join(argv)} 超时（{timeout}s）") from exc
    except OSError as exc:
        raise GitError(f"无法执行 git {' '.join(argv)}: {exc}") from exc
    return GitResult(
        args=tuple(argv),
        returncode=process.returncode,
        stdout=process.stdout or "",
        stderr=process.stderr or "",
    )


def git(
    worktree: str | Path,
    *args: str,
    timeout: float = DEFAULT_TIMEOUT_SECONDS,
    env: Mapping[str, str] | None = None,
) -> str:
    result = run_git(worktree, args, timeout=timeout, env=env)
    if result.returncode != 0:
        detail = (result.stderr or result.stdout).strip()
        raise GitError(f"git {' '.join(args)} 失败: {detail}")
    return result.stdout.rstrip("\n")


def head_sha(worktree: str | Path) -> str:
    return git(worktree, "rev-parse", "HEAD")


def current_branch(worktree: str | Path) -> str:
    return git(worktree, "rev-parse", "--abbrev-ref", "HEAD")


def status_changes(worktree: str | Path) -> list[Change]:
    """解析 `git status --porcelain -z`，覆盖 tracked、untracked 和 deleted。"""
    result = run_git(
        worktree,
        ["status", "--porcelain", "-z", "--untracked-files=all"],
    )
    if result.returncode != 0:
        detail = (result.stderr or result.stdout).strip()
        raise GitError(f"git status 失败: {detail}")
    tokens = result.stdout.split("\0")
    changes: list[Change] = []
    index = 0
    while index < len(tokens):
        entry = tokens[index]
        index += 1
        if not entry:
            continue
        if len(entry) < 4:
            continue
        status = entry[:2]
        path = entry[3:]
        original: str | None = None
        if "R" in status or "C" in status:
            if index < len(tokens):
                original = tokens[index]
                index += 1
        changes.append(Change(status=status, path=path, original=original))
    return changes


def staged_paths(worktree: str | Path) -> list[str]:
    result = run_git(worktree, ["diff", "--cached", "--name-only", "-z"])
    if result.returncode != 0:
        detail = (result.stderr or result.stdout).strip()
        raise GitError(f"git diff --cached 失败: {detail}")
    return [item for item in result.stdout.split("\0") if item]


def diff_check(worktree: str | Path) -> str | None:
    """执行 `git diff --check`；有空白错误时返回错误详情，否则返回 None。"""
    for args in (["diff", "--check"], ["diff", "--cached", "--check"]):
        result = run_git(worktree, args)
        if result.returncode != 0:
            return (result.stdout or result.stderr).strip() or "git diff --check 失败"
    return None


def add_paths(worktree: str | Path, paths: Sequence[str]) -> None:
    if not paths:
        return
    git(worktree, "add", "-A", "--", *sorted(paths))


def role_identity(role: str) -> dict[str, str]:
    name = f"Claude Code {role}"
    email = f"claude-code+{role}@localhost"
    return {
        "GIT_AUTHOR_NAME": name,
        "GIT_AUTHOR_EMAIL": email,
        "GIT_COMMITTER_NAME": name,
        "GIT_COMMITTER_EMAIL": email,
    }


def commit_as(worktree: str | Path, role: str, message: str) -> str:
    cleaned = message.strip()
    if not cleaned:
        raise GitError("提交说明不能为空")
    git(worktree, "commit", "-m", cleaned, env=role_identity(role))
    return head_sha(worktree)


def remote_exists(worktree: str | Path, remote: str = "origin") -> bool:
    result = run_git(worktree, ["remote", "get-url", remote])
    return result.returncode == 0


def push_branch(
    worktree: str | Path,
    branch: str,
    *,
    remote: str = "origin",
    set_upstream: bool = True,
) -> str:
    require_task_branch(branch)
    if not remote_exists(worktree, remote):
        raise GitError(f"未配置远端 {remote}，不能推送任务分支")
    args = ["push"]
    if set_upstream:
        args.append("--set-upstream")
    args.extend([remote, branch])
    git(worktree, *args)
    return head_sha(worktree)


def branch_exists(repo_root: str | Path, branch: str) -> bool:
    result = run_git(
        repo_root,
        ["show-ref", "--verify", "--quiet", f"refs/heads/{branch}"],
    )
    return result.returncode == 0


def remote_branch_exists(
    repo_root: str | Path, branch: str, remote: str = "origin"
) -> bool:
    require_task_branch(branch)
    if not remote_exists(repo_root, remote):
        return False
    result = run_git(repo_root, ["ls-remote", "--heads", remote, branch])
    return bool(result.stdout.strip())


def registered_worktrees(repo_root: str | Path) -> set[Path]:
    output = git(repo_root, "worktree", "list", "--porcelain")
    paths: set[Path] = set()
    for line in output.splitlines():
        if line.startswith("worktree "):
            paths.add(Path(line[len("worktree ") :]).resolve())
    return paths


def is_registered_worktree(repo_root: str | Path, worktree: str | Path) -> bool:
    return Path(worktree).expanduser().resolve() in registered_worktrees(repo_root)


def remove_worktree(repo_root: str | Path, worktree: str | Path, *, force: bool = True) -> None:
    args = ["worktree", "remove"]
    if force:
        args.append("--force")
    args.append(str(Path(worktree).expanduser().resolve()))
    git(repo_root, *args)


def delete_local_branch(repo_root: str | Path, branch: str) -> None:
    require_task_branch(branch)
    git(repo_root, "branch", "-D", branch)


def delete_remote_branch(
    repo_root: str | Path, branch: str, remote: str = "origin"
) -> None:
    require_task_branch(branch)
    if not remote_branch_exists(repo_root, branch, remote):
        return
    git(repo_root, "push", remote, "--delete", branch)


def diff_against(worktree: str | Path, base_sha: str, *args: str) -> str:
    return git(worktree, "diff", *args, base_sha)


def diff_name_only(worktree: str | Path, base_sha: str) -> list[str]:
    result = run_git(worktree, ["diff", "--name-only", base_sha])
    if result.returncode != 0:
        detail = (result.stderr or result.stdout).strip()
        raise GitError(f"git diff --name-only 失败: {detail}")
    return [line for line in result.stdout.splitlines() if line.strip()]


def diff_stat(worktree: str | Path, base_sha: str) -> str:
    return git(worktree, "diff", "--stat", base_sha)


def diff_text(worktree: str | Path, base_sha: str) -> str:
    return git(worktree, "diff", base_sha)


def describe_git_version() -> tuple[bool, str]:
    try:
        process = subprocess.run(
            ["git", "--version"],
            capture_output=True,
            text=True,
            check=False,
            timeout=10,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return False, str(exc)
    if process.returncode != 0:
        return False, (process.stderr or process.stdout).strip()
    return True, process.stdout.strip()


def as_dict(result: GitResult) -> dict[str, Any]:
    return {
        "args": list(result.args),
        "returncode": result.returncode,
        "stdout": result.stdout,
        "stderr": result.stderr,
    }


__all__ = [
    "Change",
    "GitError",
    "GitResult",
    "add_paths",
    "as_dict",
    "branch_exists",
    "commit_as",
    "current_branch",
    "delete_local_branch",
    "delete_remote_branch",
    "describe_git_version",
    "diff_against",
    "diff_check",
    "diff_name_only",
    "diff_stat",
    "diff_text",
    "git",
    "head_sha",
    "is_registered_worktree",
    "is_task_branch",
    "push_branch",
    "registered_worktrees",
    "remote_branch_exists",
    "remote_exists",
    "remove_worktree",
    "require_task_branch",
    "role_identity",
    "run_git",
    "staged_paths",
    "status_changes",
]
