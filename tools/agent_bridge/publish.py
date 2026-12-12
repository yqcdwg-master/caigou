"""受控发布流程（MGR-04）：publish-stage、Draft PR、合并、清理与 diff。

角色不能直接执行 Git 写操作。本模块在提交前解析 ``git status --porcelain -z``，
校验全部 tracked/untracked/deleted 变更都在 ``allowed_paths`` 内且不命中
``forbidden_paths``，然后以角色身份提交并只推送 ``task/<TASK-ID>`` 分支。
PR 的创建、更新和合并只通过 ``gh`` 完成，不直接调用 GitHub API。
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

from . import core, delivery, delivery_docs, gitops
from .contract import ROLES
from .errors import DeliveryError


MAX_FILE_BYTES = 5 * 1024 * 1024
DELIVERY_DOC_NAMES = ("manifest.toml", "approvals.toml")
BUILTIN_FORBIDDEN_PREFIXES = (".agent-bridge/", ".git/")
SECRET_SUFFIXES = (".pem", ".key", ".p12", ".pfx", ".jks", ".keystore", ".p8")
SECRET_NAMES = {
    ".netrc",
    "credentials",
    "id_dsa",
    "id_ecdsa",
    "id_ed25519",
    "id_rsa",
}
PR_VIEW_FIELDS = (
    "number,url,headRefOid,headRefName,baseRefName,isDraft,state,"
    "mergeable,statusCheckRollup,mergeCommit"
)
SUCCESS_CONCLUSIONS = {"SUCCESS", "NEUTRAL", "SKIPPED"}


# ---------------------------------------------------------------------------
# 路径校验
# ---------------------------------------------------------------------------


def _normalize(path: str) -> str:
    cleaned = path.replace("\\", "/")
    while cleaned.startswith("./"):
        cleaned = cleaned[2:]
    return cleaned


def path_matches(path: str, patterns: list[str] | tuple[str, ...]) -> bool:
    """目录模式保留尾部斜杠；目录前缀与其下全部文件匹配，forbidden 优先。"""
    normalized = _normalize(path)
    for raw in patterns:
        pattern = _normalize(str(raw).strip())
        if not pattern:
            continue
        if pattern.endswith("/"):
            if normalized == pattern[:-1] or normalized.startswith(pattern):
                return True
        elif normalized == pattern:
            return True
    return False


def _auto_allowed(task_id: str, path: str) -> bool:
    normalized = _normalize(path)
    for name in DELIVERY_DOC_NAMES:
        if normalized == f"docs/delivery/{task_id}/{name}":
            return True
    return False


def _builtin_forbidden(path: str) -> bool:
    normalized = _normalize(path)
    if any(normalized.startswith(prefix) for prefix in BUILTIN_FORBIDDEN_PREFIXES):
        return True
    parts = normalized.split("/")
    if any(part in {"..", ""} for part in parts[:-1]):
        return True
    name = parts[-1]
    lower = name.lower()
    if lower == ".env" or lower.startswith(".env."):
        return True
    if lower in SECRET_NAMES or lower.endswith(SECRET_SUFFIXES):
        return True
    if lower.startswith("id_rsa") or lower.startswith("id_ed25519"):
        return True
    return False


def _require_regular_small_file(worktree: Path, path: str) -> None:
    full = worktree / path
    if not full.exists():
        return
    if not full.is_file():
        raise DeliveryError(f"变更不是普通文件，拒绝提交: {path}")
    size = full.stat().st_size
    if size > MAX_FILE_BYTES:
        raise DeliveryError(
            f"文件过大（{size} bytes > {MAX_FILE_BYTES}），拒绝提交: {path}"
        )
    with full.open("rb") as handle:
        chunk = handle.read(8192)
    if b"\0" in chunk:
        raise DeliveryError(f"检测到二进制文件，拒绝提交: {path}")


def validate_changes(
    worktree: Path,
    task_id: str,
    allowed_paths: list[str],
    forbidden_paths: list[str],
    changes: list[gitops.Change],
) -> list[str]:
    """校验全部变更并返回需要加入暂存区的路径（含重命名原路径）。"""
    if not changes:
        raise DeliveryError("没有可提交的变更")
    paths: list[str] = []
    for change in changes:
        candidates = [_normalize(change.path)]
        if change.original:
            candidates.append(_normalize(change.original))
        for path in candidates:
            if path.startswith("/") or ".." in path.split("/"):
                raise DeliveryError(f"非法变更路径: {path}")
            if _builtin_forbidden(path):
                raise DeliveryError(f"变更命中安全禁止项: {path}")
            if path_matches(path, forbidden_paths):
                raise DeliveryError(f"变更命中 forbidden_paths: {path}")
            if not (
                path_matches(path, allowed_paths) or _auto_allowed(task_id, path)
            ):
                raise DeliveryError(f"变更不在 allowed_paths: {path}")
            _require_regular_small_file(worktree, path)
        paths.extend(candidates)
    return sorted(set(paths))


def _ensure_staged_allowed(
    worktree: Path,
    task_id: str,
    allowed_paths: list[str],
    forbidden_paths: list[str],
) -> None:
    for path in gitops.staged_paths(worktree):
        normalized = _normalize(path)
        if _builtin_forbidden(normalized) or path_matches(
            normalized, forbidden_paths
        ):
            raise DeliveryError(f"暂存区包含禁止路径: {normalized}")
        if not (
            path_matches(normalized, allowed_paths)
            or _auto_allowed(task_id, normalized)
        ):
            raise DeliveryError(f"暂存区包含 allowed_paths 之外的路径: {normalized}")
        _require_regular_small_file(worktree, normalized)


# ---------------------------------------------------------------------------
# 交付上下文与 job 校验
# ---------------------------------------------------------------------------


def _resolve_context(task_id: str, role: str) -> tuple[dict[str, Any], Path, str, Path]:
    delivery.validate_task_id(task_id)
    if role not in ROLES:
        raise DeliveryError(f"非法角色: {role}；必须是 {', '.join(ROLES)}")
    record = delivery.get_delivery(task_id)
    worktree = Path(str(record.get("worktree") or ""))
    repo_root = Path(str(record.get("repo_root") or ""))
    branch = f"task/{task_id}"
    if record.get("branch") != branch:
        raise DeliveryError(
            f"交付分支记录不一致: {record.get('branch')} != {branch}"
        )
    if not worktree.is_dir():
        raise DeliveryError(f"交付 worktree 不存在: {worktree}")
    if not repo_root.is_dir() or not gitops.is_registered_worktree(repo_root, worktree):
        raise DeliveryError(f"worktree 未注册到交付仓库: {worktree}")
    actual = gitops.current_branch(worktree)
    if actual != branch:
        raise DeliveryError(f"worktree 当前分支不是 {branch}: {actual}")
    return record, worktree, branch, repo_root


def _guard_no_active_jobs(task_id: str) -> None:
    active = delivery.active_job_ids(task_id)
    if active:
        raise DeliveryError(
            f"交付 {task_id} 仍有 QUEUED/RUNNING job: {', '.join(active)}；"
            "请等待 job 结束后再发布"
        )


def _latest_role_job(record: dict[str, Any], role: str) -> dict[str, Any]:
    matched: list[dict[str, Any]] = []
    for job_id in record.get("job_ids") or []:
        status = core.read_json(core.jobs_dir() / str(job_id) / "status.json", {})
        if status.get("role") == role:
            matched.append(status)
    if not matched:
        raise DeliveryError(f"交付 {record.get('task_id')} 没有 {role} 的 job")
    return matched[-1]


def _require_start_sha(record: dict[str, Any], role: str, head: str) -> str:
    job = _latest_role_job(record, role)
    start_sha = str(job.get("start_sha") or "")
    if not start_sha:
        raise DeliveryError(
            f"job {job.get('id')} 缺少 start_sha；请重新 dispatch 后再发布"
        )
    # bridge 自己的历史发布提交可以作为基线；员工自行 commit 的 SHA 不在其中。
    allowed = {start_sha}
    for entry in record.get("publishes") or []:
        if isinstance(entry, dict) and entry.get("role") == role:
            commit_sha = str(entry.get("commit_sha") or "")
            if commit_sha:
                allowed.add(commit_sha)
    if head not in allowed:
        raise DeliveryError(
            "worktree HEAD 与 job start_sha 不一致，员工不得自行 commit："
            f"{head} 不在 {sorted(allowed)} 中"
        )
    return start_sha


# ---------------------------------------------------------------------------
# 提交与推送
# ---------------------------------------------------------------------------


def _record_publish(
    record: dict[str, Any],
    role: str,
    commit_sha: str,
    message: str,
    changed_files: list[str],
) -> None:
    published_at = core.now()
    entry = {
        "role": role,
        "commit_sha": commit_sha,
        "pushed_at": published_at,
        "message": message.strip(),
        "changed_files": list(changed_files),
    }
    record.setdefault("publishes", []).append(entry)
    record["last_publish"] = entry
    delivery.save_delivery(record)


def _commit_and_push(
    record: dict[str, Any],
    worktree: Path,
    branch: str,
    task_id: str,
    role: str,
    message: str,
    *,
    enforce_start_sha: bool,
    allow_empty: bool,
) -> dict[str, Any]:
    head = gitops.head_sha(worktree)
    if enforce_start_sha:
        _require_start_sha(record, role, head)

    changes = gitops.status_changes(worktree)
    if not changes:
        if not allow_empty:
            raise DeliveryError("没有可提交的变更；员工未产出任何文件")
        gitops.push_branch(worktree, branch)
        return {
            "task_id": task_id,
            "role": role,
            "branch": branch,
            "commit_sha": head,
            "changed_files": [],
            "pushed": True,
            "empty": True,
        }

    allowed_paths = list(record.get("allowed_paths") or [])
    forbidden_paths = list(record.get("forbidden_paths") or [])
    paths = validate_changes(
        worktree, task_id, allowed_paths, forbidden_paths, changes
    )
    whitespace_problem = gitops.diff_check(worktree)
    if whitespace_problem:
        raise DeliveryError(f"git diff --check 未通过:\n{whitespace_problem}")

    gitops.add_paths(worktree, paths)
    _ensure_staged_allowed(worktree, task_id, allowed_paths, forbidden_paths)
    staged_problem = gitops.diff_check(worktree)
    if staged_problem:
        raise DeliveryError(f"暂存区未通过 git diff --check:\n{staged_problem}")
    commit_sha = gitops.commit_as(worktree, role, message)
    gitops.push_branch(worktree, branch)
    _record_publish(record, role, commit_sha, message, paths)
    return {
        "task_id": task_id,
        "role": role,
        "branch": branch,
        "commit_sha": commit_sha,
        "changed_files": paths,
        "pushed": True,
        "empty": False,
    }


def publish_stage(task_id: str, role: str, message: str) -> dict[str, Any]:
    if not message or not message.strip():
        raise DeliveryError("publish-stage 需要非空 --message")
    record, worktree, branch, _repo_root = _resolve_context(task_id, role)
    _guard_no_active_jobs(task_id)
    return _commit_and_push(
        record,
        worktree,
        branch,
        task_id,
        role,
        message,
        enforce_start_sha=True,
        allow_empty=False,
    )


# ---------------------------------------------------------------------------
# gh 调用
# ---------------------------------------------------------------------------


def _run_gh(worktree: Path, args: list[str]) -> subprocess.CompletedProcess[str]:
    binary = core.gh_bin()
    try:
        return subprocess.run(
            [binary, *args],
            cwd=str(worktree),
            capture_output=True,
            text=True,
            check=False,
            timeout=120,
        )
    except subprocess.TimeoutExpired as exc:
        raise DeliveryError(f"gh {' '.join(args)} 超时") from exc
    except OSError as exc:
        raise DeliveryError(f"无法执行 gh: {exc}") from exc


def _gh_json(worktree: Path, args: list[str]) -> Any:
    process = _run_gh(worktree, args)
    if process.returncode != 0:
        detail = (process.stderr or process.stdout).strip()
        raise DeliveryError(f"gh {' '.join(args)} 失败: {detail}")
    try:
        return json.loads(process.stdout)
    except json.JSONDecodeError as exc:
        raise DeliveryError(
            f"gh {' '.join(args)} 未返回合法 JSON: {exc}"
        ) from exc


def _view_pr(worktree: Path, branch: str, *, allow_missing: bool) -> dict[str, Any] | None:
    process = _run_gh(
        worktree, ["pr", "view", branch, "--json", PR_VIEW_FIELDS]
    )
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


def _require_pr_shape(view: dict[str, Any], branch: str) -> None:
    head = view.get("headRefName")
    base = view.get("baseRefName")
    if head is not None and head != branch:
        raise DeliveryError(f"PR head 必须是 {branch}，实际 {head}")
    if base is not None and base != "main":
        raise DeliveryError(f"PR base 必须是 main，实际 {base}")
    if view.get("state") not in {None, "OPEN"}:
        raise DeliveryError(f"PR 状态不是 OPEN: {view.get('state')}")


def _create_or_update_pr(
    worktree: Path,
    branch: str,
    title: str,
    message: str,
    body: str | None,
) -> dict[str, Any]:
    view = _view_pr(worktree, branch, allow_missing=True)
    if view is None:
        create_body = body if body is not None else message
        process = _run_gh(
            worktree,
            [
                "pr",
                "create",
                "--draft",
                "--base",
                "main",
                "--head",
                branch,
                "--title",
                title,
                "--body",
                create_body,
            ],
        )
        if process.returncode != 0:
            detail = (process.stderr or process.stdout).strip()
            raise DeliveryError(f"gh pr create 失败: {detail}")
        view = _view_pr(worktree, branch, allow_missing=False)
        if view is None:
            raise DeliveryError("Draft PR 创建后无法读取 PR 信息")
    else:
        _require_pr_shape(view, branch)
        edit_args = ["pr", "edit", branch, "--title", title]
        if body is not None:
            edit_args.extend(["--body", body])
        process = _run_gh(worktree, edit_args)
        if process.returncode != 0:
            detail = (process.stderr or process.stdout).strip()
            raise DeliveryError(f"gh pr edit 失败: {detail}")
        refreshed = _view_pr(worktree, branch, allow_missing=False)
        view = refreshed or view
    if not isinstance(view, dict):
        raise DeliveryError("无法确认 PR 信息")
    _require_pr_shape(view, branch)
    return view


def _write_pr_manifest(
    worktree: Path,
    task_id: str,
    number: int,
    url: str,
    head_sha: str,
) -> dict[str, Any]:
    manifest = delivery_docs.load_manifest(worktree, task_id)
    manifest["branch"] = f"task/{task_id}"
    manifest["base_branch"] = "main"
    manifest["pr_number"] = int(number)
    manifest["pr_url"] = str(url)
    manifest["head_sha"] = str(head_sha)
    return delivery_docs.save_manifest(worktree, task_id, manifest)


def publish_dev_pr(
    task_id: str,
    title: str,
    message: str,
    body: str | None = None,
) -> dict[str, Any]:
    if not title or not title.strip():
        raise DeliveryError("publish-dev-pr 需要非空 --title")
    if not message or not message.strip():
        raise DeliveryError("publish-dev-pr 需要非空 --message")
    delivery.validate_task_id(task_id)
    record = delivery.get_delivery(task_id)
    if record.get("role") != "dev":
        raise DeliveryError(
            f"publish-dev-pr 仅接受 dev 阶段，当前交付角色为 {record.get('role')}"
        )
    worktree = Path(str(record.get("worktree") or ""))
    branch = f"task/{task_id}"
    stage = _commit_and_push(
        record,
        worktree,
        branch,
        task_id,
        "dev",
        message,
        enforce_start_sha=True,
        allow_empty=True,
    )
    view = _create_or_update_pr(worktree, branch, title.strip(), message.strip(), body)
    pr_number = int(view.get("number") or 0)
    pr_url = str(view.get("url") or "")
    pr_head = str(view.get("headRefOid") or stage["commit_sha"])
    if pr_number <= 0 or not pr_url:
        raise DeliveryError("PR 信息缺少编号或 URL")
    _write_pr_manifest(worktree, task_id, pr_number, pr_url, pr_head)

    # 清单更新本身也必须以 dev 身份提交并推送；此提交不再要求 HEAD == start_sha。
    manifest_commit = _commit_and_push(
        record,
        worktree,
        branch,
        task_id,
        "dev",
        f"chore({task_id}): record draft PR #{pr_number}",
        enforce_start_sha=False,
        allow_empty=True,
    )
    record["pr_number"] = pr_number
    record["pr_url"] = pr_url
    record["pr_head_sha"] = pr_head
    delivery.save_delivery(record)
    return {
        "task_id": task_id,
        "branch": branch,
        "pr_number": pr_number,
        "pr_url": pr_url,
        "pr_head_sha": pr_head,
        "commit_sha": stage["commit_sha"],
        "manifest_commit_sha": manifest_commit["commit_sha"],
        "draft": bool(view.get("isDraft", True)),
        "pushed": True,
    }


# ---------------------------------------------------------------------------
# diff、合并、清理
# ---------------------------------------------------------------------------


def get_task_diff(
    task_id: str,
    *,
    stat: bool = False,
    name_only: bool = False,
) -> dict[str, Any]:
    delivery.validate_task_id(task_id)
    record = delivery.get_delivery(task_id)
    worktree = Path(str(record.get("worktree") or ""))
    if not worktree.is_dir():
        raise DeliveryError(f"交付 worktree 不存在: {worktree}")
    base_sha = str(record.get("base_sha") or "")
    if not base_sha:
        raise DeliveryError(f"交付缺少 base_sha: {task_id}")
    head = gitops.head_sha(worktree)
    changed_files = gitops.diff_name_only(worktree, base_sha)
    payload: dict[str, Any] = {
        "task_id": task_id,
        "base_sha": base_sha,
        "head_sha": head,
        "branch": record.get("branch"),
        "changed_files": changed_files,
        "diffstat": gitops.diff_stat(worktree, base_sha),
        "stat": stat,
        "name_only": name_only,
    }
    if name_only:
        payload["diff"] = "\n".join(changed_files)
    elif stat:
        payload["diff"] = payload["diffstat"]
    else:
        payload["diff"] = gitops.diff_text(worktree, base_sha)
    return payload


def _check_entry_state(entry: dict[str, Any]) -> str:
    conclusion = entry.get("conclusion")
    if conclusion:
        return str(conclusion).upper()
    state = entry.get("state")
    if state:
        return str(state).upper()
    return ""


def _verify_required_checks(
    view: dict[str, Any], manifest: dict[str, Any]
) -> list[str]:
    required = [str(item) for item in manifest.get("required_checks") or []]
    if not required:
        required = list(delivery_docs.REQUIRED_CHECKS)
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
        state = _check_entry_state(observed[name])
        if state != "SUCCESS":
            failed.append(f"{name}={state or 'UNKNOWN'}")
    if failed:
        raise DeliveryError(f"必需 checks 未全部成功: {', '.join(failed)}")
    return required


def merge_delivery(task_id: str, message: str) -> dict[str, Any]:
    if not message or not message.strip():
        raise DeliveryError("merge-delivery 需要非空 --message")
    delivery.validate_task_id(task_id)
    record = delivery.get_delivery(task_id)
    worktree = Path(str(record.get("worktree") or ""))
    branch = f"task/{task_id}"
    if record.get("branch") != branch:
        raise DeliveryError(f"交付分支记录不一致: {record.get('branch')} != {branch}")
    if not worktree.is_dir():
        raise DeliveryError(f"交付 worktree 不存在: {worktree}")
    _guard_no_active_jobs(task_id)

    manifest = delivery_docs.load_manifest(worktree, task_id)
    gates = delivery_docs.gate_states(worktree, task_id)
    release = gates.get("release") or {}
    if release.get("status") != "approved":
        raise DeliveryError(
            f"release gate 不可用（{release.get('status')}）；"
            f"{release.get('reason') or '需要用户明确批准上线并记录审批'}"
        )
    head = gitops.head_sha(worktree)
    release_commit = str(release.get("commit_sha") or "")
    if not release_commit or not delivery_docs.release_binding_valid(
        worktree, task_id, release_commit, head
    ):
        raise DeliveryError(
            f"release commit 与当前 HEAD 不一致: {release_commit} != {head}"
        )

    pr_number = int(manifest.get("pr_number") or 0)
    if pr_number <= 0:
        raise DeliveryError("manifest 未记录 Draft PR，不能合并")
    view = _view_pr(worktree, branch, allow_missing=False)
    if view is None:
        raise DeliveryError("无法读取 PR 信息")
    _require_pr_shape(view, branch)
    if view.get("isDraft"):
        raise DeliveryError("PR 仍为 Draft，不能合并")
    pr_head = str(view.get("headRefOid") or "")
    if not pr_head or pr_head != head:
        raise DeliveryError(f"PR head 与本地 HEAD 不一致: {pr_head} != {head}")
    required = _verify_required_checks(view, manifest)

    process = _run_gh(
        worktree, ["pr", "merge", str(pr_number), "--squash", "--delete-branch"]
    )
    if process.returncode != 0:
        detail = (process.stderr or process.stdout).strip()
        raise DeliveryError(f"gh pr merge 失败: {detail}")

    merged = _view_pr(worktree, branch, allow_missing=True) or view
    merge_commit = ""
    merge_commit_obj = merged.get("mergeCommit") if isinstance(merged, dict) else None
    if isinstance(merge_commit_obj, dict):
        merge_commit = str(merge_commit_obj.get("oid") or "")
    manifest["merged_commit"] = merge_commit
    manifest["head_sha"] = head
    delivery_docs.save_manifest(worktree, task_id, manifest, status="MERGED")
    record["status"] = "MERGED"
    record["merged_commit"] = merge_commit
    record["merge_message"] = message.strip()
    record["merged_at"] = core.now()
    delivery.save_delivery(record)
    return {
        "task_id": task_id,
        "branch": branch,
        "pr_number": pr_number,
        "merge_commit": merge_commit,
        "manifest_status": "MERGED",
        "required_checks": required,
        "merged": True,
    }


def cleanup_delivery(task_id: str, *, force: bool = False) -> dict[str, Any]:
    delivery.validate_task_id(task_id)
    record = delivery.get_delivery(task_id)
    worktree = Path(str(record.get("worktree") or ""))
    repo_root = Path(str(record.get("repo_root") or ""))
    branch = f"task/{task_id}"
    manifest_status = ""
    if worktree.is_dir():
        try:
            manifest_status = str(
                delivery_docs.load_manifest(worktree, task_id).get("status") or ""
            )
        except DeliveryError:
            manifest_status = ""
    status = str(record.get("status") or "")
    terminal = {"MERGED", "CLOSED", "CANCELLED"}
    if status not in terminal and manifest_status not in terminal:
        raise DeliveryError(
            f"交付 {task_id} 仍是活动状态（{status or 'ACTIVE'}/"
            f"{manifest_status or 'UNKNOWN'}），拒绝清理；请先合并或关闭"
        )
    if record.get("branch") != branch:
        raise DeliveryError(f"交付分支记录不一致: {record.get('branch')} != {branch}")

    removed_worktree = False
    if worktree.is_dir() and gitops.is_registered_worktree(repo_root, worktree):
        gitops.remove_worktree(repo_root, worktree, force=True)
        removed_worktree = True

    deleted_local = False
    if gitops.branch_exists(repo_root, branch):
        gitops.delete_local_branch(repo_root, branch)
        deleted_local = True

    deleted_remote = False
    if gitops.remote_branch_exists(repo_root, branch):
        gitops.delete_remote_branch(repo_root, branch)
        deleted_remote = True

    cleaned_at = core.now()
    record["cleanup"] = {
        "cleaned_at": cleaned_at,
        "worktree": removed_worktree,
        "local_branch": deleted_local,
        "remote_branch": deleted_remote,
        "forced": bool(force),
    }
    delivery.save_delivery(record)
    return {
        "task_id": task_id,
        "branch": branch,
        "removed_worktree": removed_worktree,
        "deleted_local_branch": deleted_local,
        "deleted_remote_branch": deleted_remote,
        "cleaned_at": cleaned_at,
    }


__all__ = [
    "MAX_FILE_BYTES",
    "cleanup_delivery",
    "get_task_diff",
    "merge_delivery",
    "path_matches",
    "publish_dev_pr",
    "publish_stage",
    "validate_changes",
]
