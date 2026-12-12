"""只读交付门禁与 release dry-run 检查（MGR-05）。

``delivery_gate`` 面向 CI：只读取指定 checkout 中的任务契约、交付目录、
``manifest.toml``、``approvals.toml`` 和绑定产物，不依赖 ``.agent-bridge/``、
不调用 gh、不修改任何文件。

``run_release_check`` 面向经理：在本地交付 worktree 上复跑同一门禁，再通过 gh
读取 PR、必需 checks，并逐条执行契约 ``verification`` 命令；同样只读。
"""

from __future__ import annotations

import os
import re
import shlex
import subprocess
import tomllib
from pathlib import Path
from typing import Any

from . import core, delivery, delivery_docs, gh, gitops
from .contract import METADATA_PATTERN
from .errors import DeliveryError


REQUIRED_MATERIALS = (
    "requirements.md",
    "design.md",
    "implementation.md",
    "code-review.md",
    "test-report.md",
    "release.md",
    "approvals.toml",
)
EXPECTED_CHECKS = ("backend", "frontend", "agent-bridge", "delivery-gate")
QUALITY_GATE_NAMES = ("code_review", "tests", "delivery_gate")
# 合并前必须是 RELEASE_APPROVED；MERGED 仅用于合并后内部复用同一门禁。
RELEASE_READY_STATUSES = ("RELEASE_APPROVED", "MERGED")
VERIFICATION_TIMEOUT_SECONDS = 1800
_OUTPUT_TAIL_CHARS = 2000
_ENV_ASSIGNMENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")


class DeliveryGateError(DeliveryError):
    """交付门禁校验失败。"""


# ---------------------------------------------------------------------------
# 通用工具
# ---------------------------------------------------------------------------


def _check(name: str, ok: bool, detail: str = "") -> dict[str, Any]:
    return {"name": name, "ok": bool(ok), "detail": detail}


def _result(
    task_id: str,
    head_sha: str,
    release_mode: str,
    checks: list[dict[str, Any]],
) -> dict[str, Any]:
    errors = [
        f"{entry['name']}: {entry['detail']}" if entry["detail"] else entry["name"]
        for entry in checks
        if not entry["ok"]
    ]
    return {
        "ok": not errors,
        "task_id": task_id,
        "head_sha": head_sha,
        "release_mode": release_mode,
        "checks": checks,
        "errors": errors,
    }


def _last_event(events: list[dict[str, Any]], gate: str) -> dict[str, Any] | None:
    matched = [event for event in events if event.get("gate") == gate]
    return matched[-1] if matched else None


def _verify_event_artifacts(
    worktree: Path,
    task_id: str,
    event: dict[str, Any],
) -> tuple[bool, str]:
    artifacts = [str(item) for item in event.get("artifacts") or []]
    hashes = [str(item) for item in event.get("artifact_sha256") or []]
    if not artifacts or len(artifacts) != len(hashes):
        return False, "审批事件中的产物与哈希数量不一致"
    for name, expected in zip(artifacts, hashes, strict=True):
        try:
            path = delivery_docs.artifact_path(worktree, task_id, name)
        except DeliveryError:
            return False, f"审批绑定非法产物: {name}"
        if not path.is_file():
            return False, f"审批绑定产物缺失: {name}"
        if delivery_docs.sha256_file(path) != expected:
            return False, f"审批绑定产物已变化: {name}"
    return True, ""


def _load_contract_metadata(
    worktree: Path,
    task_id: str,
) -> tuple[dict[str, Any] | None, str, str]:
    """返回 (元数据, 相对路径, 错误详情)。"""
    tasks_dir = worktree / "docs" / "tasks"
    matches = sorted(tasks_dir.glob(f"{task_id}-*.md")) if tasks_dir.is_dir() else []
    if len(matches) != 1:
        return None, "", f"契约文件必须恰好 1 个，实际 {len(matches)}"
    path = matches[0]
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        return None, "", f"读取契约失败: {exc}"
    match = METADATA_PATTERN.search(text)
    if not match:
        return None, "", "未找到 HTML 注释包裹的 TOML 元数据"
    try:
        data = tomllib.loads(match.group(1))
    except tomllib.TOMLDecodeError as exc:
        return None, "", f"TOML 元数据解析失败: {exc}"
    if str(data.get("task_id") or "") != task_id:
        return None, "", f"task_id 不匹配: {data.get('task_id')}"
    return data, str(path.relative_to(worktree)), ""


# ---------------------------------------------------------------------------
# 只读交付门禁
# ---------------------------------------------------------------------------


def validate_delivery(
    worktree: str | Path,
    task_id: str,
    head_sha: str,
) -> dict[str, Any]:
    """对指定 checkout 执行完整本地交付门禁，返回逐步结果而不抛异常。

    任一结构性问题只记录到 ``checks``/``errors``，便于 CI 输出全部问题；
    调用方通过 ``ok`` 决定退出码。
    """
    worktree_path = Path(worktree).expanduser().resolve()
    checks: list[dict[str, Any]] = []

    try:
        delivery.validate_task_id(task_id)
    except DeliveryError as exc:
        checks.append(_check("task_id", False, str(exc)))
        return _result(task_id, head_sha, "", checks)
    checks.append(_check("task_id", True, task_id))

    metadata, contract_rel, contract_error = _load_contract_metadata(worktree_path, task_id)
    checks.append(
        _check("contract", metadata is not None, contract_error or contract_rel)
    )

    manifest: dict[str, Any] | None = None
    try:
        manifest = delivery_docs.load_manifest(worktree_path, task_id)
        checks.append(
            _check("manifest", True, f"status={manifest.get('status', '')}")
        )
    except DeliveryError as exc:
        checks.append(_check("manifest", False, str(exc)))

    events: list[dict[str, Any]] = []
    approvals_ok = False
    try:
        approvals_file = delivery_docs.approvals_path(worktree_path, task_id)
        if not approvals_file.is_file() or approvals_file.stat().st_size == 0:
            checks.append(_check("approvals", False, "approvals.toml 缺失或为空"))
        else:
            events = delivery_docs.load_approvals(worktree_path, task_id)["event"]
            approvals_ok = True
            checks.append(_check("approvals", True, f"{len(events)} 个事件"))
    except DeliveryError as exc:
        checks.append(_check("approvals", False, str(exc)))

    release_mode = ""
    if manifest is not None:
        release_mode = str(manifest.get("release_mode") or "")
        checks.append(
            _check(
                "branch",
                manifest.get("branch") == f"task/{task_id}",
                f"branch={manifest.get('branch')}",
            )
        )
        checks.append(
            _check(
                "base_branch",
                manifest.get("base_branch") == "main",
                f"base_branch={manifest.get('base_branch')}",
            )
        )
        checks.append(
            _check(
                "release_mode",
                release_mode == "dry-run",
                f"release_mode={release_mode or '-'}",
            )
        )
        status = str(manifest.get("status") or "")
        checks.append(
            _check(
                "manifest:status",
                status in RELEASE_READY_STATUSES,
                f"status={status or '-'}",
            )
        )
        quality_gates = manifest.get("quality_gates")
        quality_gates = quality_gates if isinstance(quality_gates, dict) else {}
        for name in QUALITY_GATE_NAMES:
            value = str(quality_gates.get(name) or "")
            checks.append(
                _check(f"quality_gate:{name}", value == "passed", f"{name}={value or '-'}")
            )
        required = [str(item) for item in manifest.get("required_checks") or []]
        required_ok = (
            len(required) == len(EXPECTED_CHECKS) and set(required) == set(EXPECTED_CHECKS)
        )
        checks.append(
            _check(
                "required_checks",
                required_ok,
                ", ".join(required) or "未配置",
            )
        )

    for name in REQUIRED_MATERIALS:
        try:
            path = delivery_docs.artifact_path(worktree_path, task_id, name)
        except DeliveryError as exc:
            checks.append(_check(f"material:{name}", False, str(exc)))
            continue
        if not path.is_file():
            checks.append(_check(f"material:{name}", False, "缺失"))
        elif path.stat().st_size == 0:
            checks.append(_check(f"material:{name}", False, "为空"))
        else:
            checks.append(_check(f"material:{name}", True, ""))

    if approvals_ok:
        for gate in ("requirements", "design"):
            event = _last_event(events, gate)
            if event is None or event.get("action") != "approved":
                checks.append(_check(f"gate:{gate}", False, "缺少 approved 事件"))
                continue
            ok, detail = _verify_event_artifacts(worktree_path, task_id, event)
            checks.append(_check(f"gate:{gate}", ok, detail))

        release_event = _last_event(events, "release")
        if release_event is None:
            checks.append(_check("gate:release", False, "缺少 release 事件"))
            checks.append(_check("release:commit", False, "缺少 approved release 事件"))
        elif release_event.get("action") != "approved":
            checks.append(
                _check(
                    "gate:release",
                    False,
                    f"最后一个 release 事件为 {release_event.get('action')}",
                )
            )
            checks.append(_check("release:commit", False, "release 未批准"))
        else:
            ok, detail = _verify_event_artifacts(worktree_path, task_id, release_event)
            checks.append(_check("gate:release", ok, detail))
            commit = str(release_event.get("commit_sha") or "")
            if manifest is not None:
                manifest_head = str(manifest.get("head_sha") or "")
                # 合并后 manifest.head_sha 会前移到 PR head H2；内部复用门禁时
                # 只要 H1 -> H2 绑定仍成立即可，不重新放宽为任意提交。
                commit_ok = bool(commit) and (
                    commit == manifest_head
                    or (
                        str(manifest.get("status") or "") == "MERGED"
                        and delivery_docs.release_binding_valid(
                            worktree_path, task_id, commit, manifest_head
                        )
                    )
                )
                checks.append(
                    _check(
                        "release:commit",
                        commit_ok,
                        f"{commit or '-'} vs manifest.head_sha={manifest_head or '-'}",
                    )
                )
                # 审批绑定代码提交 H1；PR head 允许是紧随其后、仅修改
                # approvals.toml/manifest.toml 的元数据提交 H2。
                binding_ok = bool(manifest_head) and delivery_docs.release_binding_valid(
                    worktree_path, task_id, manifest_head, head_sha
                )
                checks.append(
                    _check(
                        "manifest:head",
                        binding_ok,
                        f"approved={manifest_head or '-'} head={head_sha or '-'}",
                    )
                )

    return _result(task_id, head_sha, release_mode, checks)


# ---------------------------------------------------------------------------
# 契约 verification 执行
# ---------------------------------------------------------------------------


def _summarize_output(text: str) -> str:
    cleaned = "\n".join(line.rstrip() for line in text.strip().splitlines())
    if len(cleaned) <= _OUTPUT_TAIL_CHARS:
        return cleaned
    return "…" + cleaned[-_OUTPUT_TAIL_CHARS:]


def _run_segment(
    tokens: list[str],
    cwd: Path,
    env: dict[str, str],
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        tokens,
        cwd=str(cwd),
        capture_output=True,
        text=True,
        check=False,
        timeout=VERIFICATION_TIMEOUT_SECONDS,
        env=env,
    )


def run_verification_command(worktree: str | Path, command: str) -> dict[str, Any]:
    """按契约原样执行一条 verification，支持 ``cd`` 与前置环境变量。

    命令由经理在任务契约中编写，属于受信任输入；这里不使用 ``shell=True``，
    只解析 ``&&`` 分段、``cd`` 与 ``VAR=value`` 前缀，避免任意 shell 注入。
    """
    cwd = Path(worktree).expanduser().resolve()
    segments = [segment.strip() for segment in command.split("&&") if segment.strip()]
    if not segments:
        return {
            "command": command,
            "ok": False,
            "exit_code": None,
            "detail": "空命令",
            "output": "",
        }
    for segment in segments:
        if segment == "cd" or segment.startswith("cd "):
            target = segment[3:].strip().strip("\"'")
            if not target:
                return {
                    "command": command,
                    "ok": False,
                    "exit_code": None,
                    "detail": "cd 缺少目标目录",
                    "output": "",
                }
            candidate = Path(target).expanduser()
            cwd = candidate if candidate.is_absolute() else (cwd / candidate)
            if not cwd.is_dir():
                return {
                    "command": command,
                    "ok": False,
                    "exit_code": None,
                    "detail": f"目录不存在: {cwd}",
                    "output": "",
                }
            continue
        try:
            tokens = shlex.split(segment)
        except ValueError as exc:
            return {
                "command": command,
                "ok": False,
                "exit_code": None,
                "detail": f"命令解析失败: {exc}",
                "output": "",
            }
        env = os.environ.copy()
        while tokens and _ENV_ASSIGNMENT.match(tokens[0]):
            key, value = tokens.pop(0).split("=", 1)
            env[key] = value
        if not tokens:
            continue
        try:
            process = _run_segment(tokens, cwd, env)
        except subprocess.TimeoutExpired:
            return {
                "command": command,
                "ok": False,
                "exit_code": None,
                "detail": f"超时（>{VERIFICATION_TIMEOUT_SECONDS}s）",
                "output": "",
            }
        except OSError as exc:
            return {
                "command": command,
                "ok": False,
                "exit_code": None,
                "detail": f"无法执行: {exc}",
                "output": "",
            }
        output = _summarize_output((process.stdout or "") + (process.stderr or ""))
        if process.returncode != 0:
            return {
                "command": command,
                "ok": False,
                "exit_code": process.returncode,
                "detail": f"exit={process.returncode}",
                "output": output,
            }
    return {"command": command, "ok": True, "exit_code": 0, "detail": "", "output": ""}


# ---------------------------------------------------------------------------
# 经理 release 检查
# ---------------------------------------------------------------------------


def run_release_check(task_id: str) -> dict[str, Any]:
    """经理合并前的只读 release 检查；不 merge、不部署、不改交付文件。"""
    record = delivery.get_delivery(task_id)
    worktree = Path(str(record.get("worktree") or ""))
    if not worktree.is_dir():
        raise DeliveryGateError(f"交付 worktree 不存在: {worktree}")
    branch = f"task/{task_id}"
    head = gitops.head_sha(worktree)

    checks: list[dict[str, Any]] = []
    local_gate = validate_delivery(worktree, task_id, head)
    checks.append(
        _check(
            "delivery_gate",
            local_gate["ok"],
            "; ".join(local_gate["errors"]) if local_gate["errors"] else "通过",
        )
    )

    view = gh.view_pr(worktree, branch, allow_missing=True)
    if view is None:
        checks.append(_check("pr", False, "未找到 PR"))
    else:
        try:
            gh.require_pr_shape(view, branch)
            checks.append(_check("pr_shape", True, branch))
        except DeliveryError as exc:
            checks.append(_check("pr_shape", False, str(exc)))
        checks.append(
            _check("pr_state", view.get("state") == "OPEN", f"state={view.get('state')}")
        )
        checks.append(
            _check(
                "pr_head",
                view.get("headRefOid") == head,
                f"{view.get('headRefOid') or '-'} vs {head}",
            )
        )
        checks.append(
            _check(
                "pr_not_draft",
                not bool(view.get("isDraft")),
                f"isDraft={view.get('isDraft')}",
            )
        )
        try:
            gh.verify_required_checks(view, list(EXPECTED_CHECKS))
            checks.append(_check("required_checks", True, ", ".join(EXPECTED_CHECKS)))
        except DeliveryError as exc:
            checks.append(_check("required_checks", False, str(exc)))

    metadata, _rel, contract_error = _load_contract_metadata(worktree, task_id)
    if metadata is None:
        checks.append(_check("contract", False, contract_error))
    else:
        checks.append(_check("contract", True, _rel))
        verification = [str(item) for item in metadata.get("verification") or []]
        if not verification:
            checks.append(_check("verification", True, "契约未声明 verification"))
        for index, command in enumerate(verification, start=1):
            outcome = run_verification_command(worktree, command)
            checks.append(
                _check(
                    f"verification:{index}",
                    outcome["ok"],
                    outcome["detail"] or outcome["output"] or "通过",
                )
            )

    return {
        "ok": all(entry["ok"] for entry in checks),
        "task_id": task_id,
        "branch": branch,
        "head_sha": head,
        "release_mode": local_gate["release_mode"],
        "checks": checks,
    }


# ---------------------------------------------------------------------------
# CLI 入口
# ---------------------------------------------------------------------------


def delivery_gate(
    task_id: str,
    head_sha: str,
    repo_root: str | Path | None = None,
) -> dict[str, Any]:
    """CI 入口：在给定 checkout 上运行只读交付门禁。"""
    root = Path(repo_root or core.REPO_ROOT).expanduser().resolve()
    return validate_delivery(root, task_id, head_sha)


def format_gate_result(payload: dict[str, Any]) -> str:
    lines = [
        f"{payload.get('task_id')} delivery-gate "
        f"{'ok' if payload.get('ok') else 'failed'} "
        f"head={payload.get('head_sha') or '-'} "
        f"release_mode={payload.get('release_mode') or '-'}",
    ]
    for entry in payload.get("checks") or []:
        marker = "OK" if entry["ok"] else "FAIL"
        detail = f"  {entry['detail']}" if entry.get("detail") else ""
        lines.append(f"[{marker}] {entry['name']}{detail}")
    return "\n".join(lines)


def format_release_check(payload: dict[str, Any]) -> str:
    lines = [
        f"{payload.get('task_id')} run-release-check "
        f"{'ok' if payload.get('ok') else 'failed'} "
        f"head={payload.get('head_sha') or '-'} "
        f"release_mode={payload.get('release_mode') or '-'}",
    ]
    for entry in payload.get("checks") or []:
        marker = "OK" if entry["ok"] else "FAIL"
        detail = f"  {entry['detail']}" if entry.get("detail") else ""
        lines.append(f"[{marker}] {entry['name']}{detail}")
    return "\n".join(lines)


__all__ = [
    "EXPECTED_CHECKS",
    "QUALITY_GATE_NAMES",
    "RELEASE_READY_STATUSES",
    "DeliveryGateError",
    "REQUIRED_MATERIALS",
    "VERIFICATION_TIMEOUT_SECONDS",
    "delivery_gate",
    "format_gate_result",
    "format_release_check",
    "run_release_check",
    "run_verification_command",
    "validate_delivery",
]
