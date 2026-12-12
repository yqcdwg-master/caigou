"""交付材料、审批哈希与角色上岗门禁（MGR-03）。

本模块只负责任务 worktree 内 ``docs/delivery/<TASK-ID>/`` 下的
``manifest.toml`` 与 ``approvals.toml``，不实现 PR、合并或发布。
所有路径都限制在任务 worktree 的交付目录内，禁止路径穿越。
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import tomllib
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .errors import ApprovalError, DeliveryError


MANIFEST_STATUSES = (
    "DRAFT",
    "REQUIREMENTS_APPROVED",
    "DESIGN_APPROVED",
    "IN_DEVELOPMENT",
    "IN_REVIEW",
    "IN_QA",
    "RELEASE_APPROVED",
    "MERGED",
    "CLOSED",
    "REWORK",
    "BLOCKED",
    "CANCELLED",
)
GATE_NAMES = ("requirements", "design", "release")
GATE_STATEMENTS = {
    "requirements": "确认需求",
    "design": "确认技术方案",
    "release": "批准上线",
}
GATE_ARTIFACTS = {
    "requirements": ("requirements.md",),
    "design": ("design.md",),
    "release": ("test-report.md", "release.md"),
}
GATE_APPROVED_STATUS = {
    "requirements": "REQUIREMENTS_APPROVED",
    "design": "DESIGN_APPROVED",
    "release": "RELEASE_APPROVED",
}
APPROVAL_ACTIONS = ("approved", "invalidated", "rejected")
REQUIRED_CHECKS = ("backend", "frontend", "agent-bridge", "delivery-gate")
ARTIFACT_FIELDS = {
    "requirements": "requirements.md",
    "design": "design.md",
    "implementation": "implementation.md",
    "code_review": "code-review.md",
    "test_report": "test-report.md",
    "release": "release.md",
    "approvals": "approvals.toml",
}
QA_REVIEW = "code-review.md"

_SAFE_ARTIFACT = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")


# ---------------------------------------------------------------------------
# 路径与目录
# ---------------------------------------------------------------------------


def delivery_dir(worktree: str | Path, task_id: str) -> Path:
    """返回任务交付目录，并校验其位于 worktree 内。"""
    _validate_task_id(task_id)
    worktree_path = Path(worktree).expanduser()
    base = (worktree_path / "docs" / "delivery").resolve()
    candidate = (base / task_id).resolve()
    _require_within(worktree_path.resolve(), candidate)
    _require_within(base, candidate)
    return candidate


def manifest_path(worktree: str | Path, task_id: str) -> Path:
    return delivery_dir(worktree, task_id) / "manifest.toml"


def approvals_path(worktree: str | Path, task_id: str) -> Path:
    return delivery_dir(worktree, task_id) / "approvals.toml"


def artifact_path(worktree: str | Path, task_id: str, name: str) -> Path:
    """返回交付产物路径；只接受单层安全文件名。"""
    if not _SAFE_ARTIFACT.match(name) or name in {".", ".."}:
        raise DeliveryError(f"非法交付产物名: {name}")
    directory = delivery_dir(worktree, task_id)
    path = (directory / name).resolve()
    _require_within(directory, path)
    return path


def _validate_task_id(task_id: str) -> None:
    from .contract import TASK_ID_PATTERN

    if (
        not isinstance(task_id, str)
        or not TASK_ID_PATTERN.match(task_id)
        or ".." in task_id
        or "/" in task_id
        or "\\" in task_id
    ):
        raise DeliveryError(f"非法 TASK-ID: {task_id}")


def _require_within(base: Path, candidate: Path) -> None:
    if candidate == base or base in candidate.parents:
        return
    raise DeliveryError(f"路径越界: {candidate} 不在 {base} 内")


# ---------------------------------------------------------------------------
# 初始化
# ---------------------------------------------------------------------------


def ensure_delivery_docs(
    worktree: str | Path,
    task_id: str,
    *,
    spec: str = "",
    title: str = "",
    branch: str = "",
    base_branch: str = "main",
    created_at: str | None = None,
) -> dict[str, Any]:
    """确保 manifest 与 approvals 存在，但绝不覆盖已有内容或伪造审批。"""
    directory = delivery_dir(worktree, task_id)
    directory.mkdir(parents=True, exist_ok=True)

    manifest_file = directory / "manifest.toml"
    if not manifest_file.exists():
        manifest = _initial_manifest(
            task_id,
            spec=spec,
            title=title or task_id,
            branch=branch or f"task/{task_id}",
            base_branch=base_branch,
            created_at=created_at,
        )
        _write_manifest_file(manifest_file, manifest)
    else:
        manifest = _read_manifest_file(manifest_file)

    approvals_file = directory / "approvals.toml"
    if not approvals_file.exists():
        approvals_file.write_text(
            f'schema_version = 1\ntask_id = {_toml_value(task_id)}\n',
            encoding="utf-8",
        )
    return manifest


def _initial_manifest(
    task_id: str,
    *,
    spec: str,
    title: str,
    branch: str,
    base_branch: str,
    created_at: str | None,
) -> dict[str, Any]:
    stamp = created_at or _today()
    return {
        "schema_version": 1,
        "task_id": task_id,
        "title": title,
        "spec": spec,
        "status": "DRAFT",
        "branch": branch,
        "base_branch": base_branch,
        "pr_number": 0,
        "pr_url": "",
        "head_sha": "",
        "merged_commit": "",
        "release_mode": "dry-run",
        "created_at": stamp,
        "updated_at": stamp,
        "bridge_job_ids": [],
        "required_checks": list(REQUIRED_CHECKS),
        "artifacts": dict(ARTIFACT_FIELDS),
        "quality_gates": {
            "code_review": "pending",
            "tests": "pending",
            "delivery_gate": "pending",
        },
    }


def _today() -> str:
    return datetime.now(UTC).date().isoformat()


# ---------------------------------------------------------------------------
# manifest 读写
# ---------------------------------------------------------------------------


def load_manifest(worktree: str | Path, task_id: str) -> dict[str, Any]:
    path = manifest_path(worktree, task_id)
    if not path.is_file():
        raise DeliveryError(f"manifest.toml 不存在: {path}")
    return _read_manifest_file(path)


def save_manifest(
    worktree: str | Path,
    task_id: str,
    manifest: dict[str, Any],
    *,
    status: str | None = None,
    append_job_id: str | None = None,
) -> dict[str, Any]:
    if status is not None:
        if status not in MANIFEST_STATUSES:
            raise DeliveryError(f"非法 manifest 状态: {status}")
        manifest["status"] = status
    if append_job_id is not None:
        job_ids = list(manifest.get("bridge_job_ids") or [])
        job_ids.append(append_job_id)
        manifest["bridge_job_ids"] = job_ids
    manifest["updated_at"] = _now()
    _write_manifest_file(manifest_path(worktree, task_id), manifest)
    return manifest


def update_manifest_for_dispatch(
    worktree: str | Path,
    task_id: str,
    *,
    status: str,
    job_id: str | None = None,
) -> dict[str, Any]:
    """写入分派状态；job_id 在 submit 之后补写，但状态在提交前先落盘。"""
    manifest = load_manifest(worktree, task_id)
    return save_manifest(worktree, task_id, manifest, status=status, append_job_id=job_id)


def dispatch_status(role: str, phase: str) -> str:
    """分派时 manifest 应处的状态。"""
    if role == "pm":
        return "DRAFT"
    if role == "dev":
        return "IN_DEVELOPMENT"
    if role == "tl" and phase == "design":
        return "REQUIREMENTS_APPROVED"
    if role == "tl":
        return "IN_REVIEW"
    if role == "qa":
        return "IN_QA"
    raise DeliveryError(f"无法为角色 {role}/{phase} 推导 manifest 状态")


def _read_manifest_file(path: Path) -> dict[str, Any]:
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as exc:
        raise DeliveryError(f"manifest.toml 解析失败: {exc}") from exc
    if not isinstance(data, dict):
        raise DeliveryError("manifest.toml 必须是 TOML 表")
    return data


def _write_manifest_file(path: Path, manifest: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = _toml_dump(manifest)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(text, encoding="utf-8")
    temporary.replace(path)


def _toml_dump(data: dict[str, Any]) -> str:
    lines: list[str] = []
    tables: list[tuple[str, dict[str, Any]]] = []
    for key, value in data.items():
        if isinstance(value, dict):
            tables.append((key, value))
        else:
            lines.append(f"{key} = {_toml_value(value)}")
    for key, table in tables:
        lines.append("")
        lines.append(f"[{key}]")
        for sub_key, sub_value in table.items():
            lines.append(f"{sub_key} = {_toml_value(sub_value)}")
    return "\n".join(lines) + "\n"


def _toml_value(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, str):
        # JSON 基本字符串转义是 TOML 基本字符串的子集。
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, (list, tuple)):
        return "[" + ", ".join(_toml_value(item) for item in value) + "]"
    raise DeliveryError(f"无法序列化为 TOML 的值类型: {type(value).__name__}")


# ---------------------------------------------------------------------------
# approvals 读写（追加式）
# ---------------------------------------------------------------------------


def load_approvals(worktree: str | Path, task_id: str) -> dict[str, Any]:
    path = approvals_path(worktree, task_id)
    if not path.is_file():
        return {"schema_version": 1, "task_id": task_id, "event": []}
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as exc:
        raise DeliveryError(f"approvals.toml 解析失败: {exc}") from exc
    events = data.get("event") or []
    if not isinstance(events, list):
        raise DeliveryError("approvals.toml 的 event 必须是数组")
    data["event"] = events
    return data


def append_approval_event(
    worktree: str | Path,
    task_id: str,
    *,
    gate: str,
    action: str,
    statement: str,
    artifacts: list[str],
    artifact_sha256: list[str],
    commit_sha: str = "",
    reason: str = "",
    by: str = "user",
) -> dict[str, Any]:
    if gate not in GATE_NAMES:
        raise ApprovalError(f"非法 gate: {gate}；必须是 {', '.join(GATE_NAMES)}")
    if action not in APPROVAL_ACTIONS:
        raise ApprovalError(f"非法审批动作: {action}")
    if len(artifacts) != len(artifact_sha256):
        raise ApprovalError("artifacts 与 artifact_sha256 数量必须一致")
    if action != "approved" and not reason.strip():
        raise ApprovalError("invalidated/rejected 必须填写 reason")

    path = approvals_path(worktree, task_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        path.write_text(
            f'schema_version = 1\ntask_id = {_toml_value(task_id)}\n',
            encoding="utf-8",
        )
    event = {
        "gate": gate,
        "action": action,
        "at": _now(),
        "by": by,
        "recorded_by": "manager",
        "statement": statement,
        "artifacts": list(artifacts),
        "artifact_sha256": list(artifact_sha256),
        "commit_sha": commit_sha,
        "reason": reason,
    }
    block = _render_event(event)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(block)
    return event


def _render_event(event: dict[str, Any]) -> str:
    lines = ["", "[[event]]"]
    for key in (
        "gate",
        "action",
        "at",
        "by",
        "recorded_by",
        "statement",
        "artifacts",
        "artifact_sha256",
        "commit_sha",
        "reason",
    ):
        lines.append(f"{key} = {_toml_value(event[key])}")
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# 哈希与审批有效性
# ---------------------------------------------------------------------------


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def worktree_head(worktree: str | Path) -> str:
    process = subprocess.run(
        ["git", "-C", str(Path(worktree).expanduser()), "rev-parse", "HEAD"],
        capture_output=True,
        text=True,
        check=False,
    )
    if process.returncode != 0:
        detail = (process.stderr or process.stdout).strip()
        raise DeliveryError(f"无法读取 worktree HEAD: {detail}")
    return process.stdout.strip()


def record_approval(
    worktree: str | Path,
    task_id: str,
    gate: str,
    statement: str,
    *,
    reason: str = "",
) -> dict[str, Any]:
    """按用户原话记录一次 approved 事件，绑定产物 SHA-256（release 另绑 HEAD）。"""
    if gate not in GATE_STATEMENTS:
        raise ApprovalError(f"非法 gate: {gate}；必须是 {', '.join(GATE_NAMES)}")
    expected = GATE_STATEMENTS[gate]
    if statement.strip() != expected:
        raise ApprovalError(
            f"gate {gate} 只接受用户原话“{expected}”，收到: {statement.strip()!r}"
        )

    ensure_delivery_docs(
        worktree,
        task_id,
        branch=f"task/{task_id}",
    )
    artifact_names = list(GATE_ARTIFACTS[gate])
    hashes: list[str] = []
    missing: list[str] = []
    for name in artifact_names:
        path = artifact_path(worktree, task_id, name)
        if not path.is_file():
            missing.append(name)
            continue
        hashes.append(sha256_file(path))
    if missing:
        raise ApprovalError(
            f"gate {gate} 缺少绑定产物: {', '.join(missing)}；"
            "请先由对应角色产出后再请求用户确认"
        )

    commit_sha = worktree_head(worktree) if gate == "release" else ""
    event = append_approval_event(
        worktree,
        task_id,
        gate=gate,
        action="approved",
        statement=statement.strip(),
        artifacts=artifact_names,
        artifact_sha256=hashes,
        commit_sha=commit_sha,
        reason=reason,
    )

    manifest = load_manifest(worktree, task_id)
    if gate == "release":
        manifest["head_sha"] = commit_sha
    save_manifest(worktree, task_id, manifest, status=GATE_APPROVED_STATUS[gate])
    return event


def gate_states(worktree: str | Path, task_id: str) -> dict[str, dict[str, Any]]:
    """计算三个 gate 的当前状态；不修改任何文件。"""
    try:
        events = load_approvals(worktree, task_id)["event"]
    except DeliveryError:
        events = []
    raw: dict[str, dict[str, Any]] = {gate: _raw_gate_state(gate) for gate in GATE_NAMES}
    for event in events:
        gate = event.get("gate")
        if gate in raw:
            raw[gate] = _evaluate_event(worktree, task_id, gate, event)

    states = {gate: dict(raw[gate]) for gate in GATE_NAMES}
    # 上游 gate 失效时，下游审批级联失效（契约 README 的失效规则）。
    if states["requirements"]["status"] != "approved":
        _mark_stale(states["design"], "上游 requirements 审批不可用")
        _mark_stale(states["release"], "上游 requirements 审批不可用")
    if states["design"]["status"] != "approved":
        _mark_stale(states["release"], "上游 design 审批不可用")
    return states


def _raw_gate_state(gate: str) -> dict[str, Any]:
    return {
        "gate": gate,
        "status": "pending",
        "stale": False,
        "approved": False,
        "statement": "",
        "artifacts": list(GATE_ARTIFACTS[gate]),
        "artifact_sha256": [],
        "commit_sha": "",
        "at": "",
        "reason": "",
    }


def _evaluate_event(
    worktree: str | Path,
    task_id: str,
    gate: str,
    event: dict[str, Any],
) -> dict[str, Any]:
    state = _raw_gate_state(gate)
    state.update(
        {
            "statement": str(event.get("statement") or ""),
            "artifacts": [str(item) for item in event.get("artifacts") or []],
            "artifact_sha256": [str(item) for item in event.get("artifact_sha256") or []],
            "commit_sha": str(event.get("commit_sha") or ""),
            "at": str(event.get("at") or ""),
            "reason": str(event.get("reason") or ""),
        }
    )
    action = event.get("action")
    if action == "approved":
        problem = _verify_approval(worktree, task_id, gate, state)
        if problem is None:
            state["status"] = "approved"
            state["approved"] = True
        else:
            state["status"] = "stale"
            state["stale"] = True
            state["reason"] = problem
    elif action == "invalidated":
        state["status"] = "invalidated"
        state["stale"] = True
    elif action == "rejected":
        state["status"] = "rejected"
    else:
        state["status"] = "rejected"
        state["reason"] = f"未知审批动作: {action}"
    return state


def _verify_approval(
    worktree: str | Path,
    task_id: str,
    gate: str,
    state: dict[str, Any],
) -> str | None:
    artifacts = state["artifacts"]
    hashes = state["artifact_sha256"]
    if not artifacts or len(artifacts) != len(hashes):
        return "审批事件中的产物与哈希数量不一致"
    for name, expected in zip(artifacts, hashes, strict=True):
        try:
            path = artifact_path(worktree, task_id, name)
        except DeliveryError:
            return f"审批绑定非法产物: {name}"
        if not path.is_file():
            return f"审批绑定产物缺失: {name}"
        actual = sha256_file(path)
        if actual != expected:
            return f"审批绑定产物已变化: {name}"
    if gate == "release":
        if not state["commit_sha"]:
            return "release 审批缺少 commit_sha"
        try:
            head = worktree_head(worktree)
        except DeliveryError as exc:
            return str(exc)
        if not release_binding_valid(worktree, task_id, state["commit_sha"], head):
            return f"worktree HEAD 已变化: {head} != {state['commit_sha']}"
    return None


def release_binding_valid(
    worktree: str | Path,
    task_id: str,
    approved_commit: str,
    head: str,
) -> bool:
    """release 审批绑定 HEAD；仅允许紧随其后的交付元数据提交。

    审批后的第一个提交可以是 ``approvals.toml``/``manifest.toml``（记录审批
    本身），此时 HEAD 前进一步但审批仍有效。任何代码、测试、报告、release
    清单变化，或与审批提交不相邻的 HEAD，都会使审批失效。
    """
    if not approved_commit or not head:
        return False
    if head == approved_commit:
        return True
    parent = _git_stdout(worktree, "rev-parse", f"{head}^")
    if parent is None or parent != approved_commit:
        return False
    diff = _git_stdout(
        worktree,
        "diff",
        "--name-only",
        "--no-renames",
        approved_commit,
        head,
    )
    if diff is None:
        return False
    changed = [line.strip() for line in diff.splitlines() if line.strip()]
    allowed = {
        f"docs/delivery/{task_id}/approvals.toml",
        f"docs/delivery/{task_id}/manifest.toml",
    }
    return bool(changed) and all(path in allowed for path in changed)


def _git_stdout(worktree: str | Path, *args: str) -> str | None:
    try:
        process = subprocess.run(
            ["git", "-C", str(Path(worktree).expanduser()), *args],
            capture_output=True,
            text=True,
            check=False,
            timeout=60,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if process.returncode != 0:
        return None
    return process.stdout.strip()


def _mark_stale(state: dict[str, Any], reason: str) -> None:
    if state["status"] == "approved":
        state["status"] = "stale"
        state["stale"] = True
        state["approved"] = False
        state["reason"] = reason


# ---------------------------------------------------------------------------
# 角色上岗门禁
# ---------------------------------------------------------------------------


def ensure_role_allowed(
    worktree: str | Path,
    task_id: str,
    role: str,
    phase: str,
) -> dict[str, dict[str, Any]]:
    """校验角色是否可上岗；不满足时抛出 DeliveryError。"""
    manifest = load_manifest(worktree, task_id)
    status = str(manifest.get("status") or "DRAFT")
    gates = gate_states(worktree, task_id)

    if role == "pm":
        if status not in {"DRAFT", "REWORK"}:
            raise DeliveryError(
                f"PM 只能在 DRAFT/REWORK 状态下分派，当前为 {status}；"
                "需求返工请由经理先把 manifest 置为 REWORK"
            )
        return gates

    if role == "tl" and phase == "design":
        _require_gate(gates, "requirements", "TL 设计")
        return gates

    if role == "dev":
        _require_gate(gates, "design", "Dev 实现")
        return gates

    if role == "tl":
        _require_gate(gates, "design", "TL 代码审查")
        return gates

    if role == "qa":
        _require_gate(gates, "design", "QA 测试")
        review = artifact_path(worktree, task_id, QA_REVIEW)
        if not review.is_file():
            raise DeliveryError(
                "QA 分派需要 code-review.md；当前文件不存在或结论尚未产出"
            )
        if not review_passed(review.read_text(encoding="utf-8", errors="replace")):
            raise DeliveryError(
                "QA 分派需要 code-review.md 结论明确包含 PASS；"
                "当前结论缺失或为 CHANGES_REQUESTED"
            )
        return gates

    raise DeliveryError(f"未知角色: {role}")


def _require_gate(
    gates: dict[str, dict[str, Any]], gate: str, actor: str
) -> None:
    state = gates.get(gate) or {}
    if state.get("status") != "approved":
        raise DeliveryError(
            f"{actor} 分派被拒绝：{gate} 审批不可用（{state.get('status')}）。"
            f"{state.get('reason') or '需要用户在对话中明确确认并记录审批'}"
        )


def review_passed(text: str) -> bool:
    """code-review.md 结论是否明确 PASS（且未要求返工）。"""
    if re.search(r"CHANGES_REQUESTED|CHANGES REQUESTED", text, re.IGNORECASE):
        return False
    return re.search(r"\bPASS\b", text) is not None


# ---------------------------------------------------------------------------
# 状态汇总
# ---------------------------------------------------------------------------


def delivery_snapshot(worktree: str | Path, task_id: str) -> dict[str, Any]:
    """稳定的交付状态结构：manifest、三个 gate、stale、最后 job、worktree。"""
    manifest = ensure_delivery_docs(worktree, task_id)
    gates = gate_states(worktree, task_id)
    job_ids = list(manifest.get("bridge_job_ids") or [])
    return {
        "manifest_status": manifest.get("status"),
        "manifest": manifest,
        "gates": gates,
        "stale": any(state.get("stale") for state in gates.values()),
        "last_job_id": job_ids[-1] if job_ids else None,
        "worktree": str(Path(worktree).expanduser().resolve()),
    }


def _now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


__all__ = [
    "APPROVAL_ACTIONS",
    "GATE_ARTIFACTS",
    "GATE_NAMES",
    "GATE_STATEMENTS",
    "MANIFEST_STATUSES",
    "append_approval_event",
    "artifact_path",
    "delivery_dir",
    "delivery_snapshot",
    "dispatch_status",
    "ensure_delivery_docs",
    "ensure_role_allowed",
    "gate_states",
    "load_approvals",
    "load_manifest",
    "manifest_path",
    "record_approval",
    "release_binding_valid",
    "review_passed",
    "save_manifest",
    "sha256_file",
    "update_manifest_for_dispatch",
    "worktree_head",
]
