from __future__ import annotations

import fcntl
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from . import core, worktree
from .contract import TASK_ID_PATTERN, load_contract
from .errors import ConcurrencyLimitError, DeliveryError, PathOverlapError
from .roles import get_role_profile


MAX_ACTIVE_DELIVERIES = 2
INACTIVE_STATUSES = {"CANCELLED", "CLOSED"}
ACTIVE_JOB_STATUSES = {"QUEUED", "RUNNING"}


def deliveries_dir() -> Path:
    path = core.bridge_home() / "deliveries"
    path.mkdir(parents=True, exist_ok=True)
    return path


def locks_dir() -> Path:
    path = core.bridge_home() / "locks"
    path.mkdir(parents=True, exist_ok=True)
    return path


@contextmanager
def dispatch_lock() -> Iterator[None]:
    path = locks_dir() / "dispatch.lock"
    with path.open("a+", encoding="utf-8") as handle:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


def validate_task_id(task_id: str) -> str:
    if (
        not isinstance(task_id, str)
        or not TASK_ID_PATTERN.match(task_id)
        or ".." in task_id
        or "/" in task_id
    ):
        raise DeliveryError(f"非法 TASK-ID: {task_id}")
    return task_id


def delivery_dir(task_id: str) -> Path:
    return deliveries_dir() / validate_task_id(task_id)


def delivery_path(task_id: str) -> Path:
    return delivery_dir(task_id) / "delivery.json"


def load_delivery(task_id: str) -> dict[str, Any] | None:
    payload = core.read_json(delivery_path(task_id))
    if payload is None:
        return None
    if payload.get("task_id") != task_id:
        raise DeliveryError(f"交付记录的 task_id 不一致: {payload.get('task_id')} != {task_id}")
    return payload


def get_delivery(task_id: str) -> dict[str, Any]:
    payload = load_delivery(task_id)
    if payload is None:
        raise DeliveryError(f"交付不存在: {task_id}")
    return payload


def save_delivery(record: dict[str, Any]) -> dict[str, Any]:
    record["updated_at"] = core.now()
    core.write_json(delivery_path(str(record["task_id"])), record)
    return record


def list_deliveries() -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for path in deliveries_dir().iterdir():
        if not path.is_dir():
            continue
        payload = core.read_json(path / "delivery.json")
        if payload:
            items.append(payload)
    items.sort(key=lambda item: item.get("created_at", ""), reverse=True)
    return items


def active_deliveries() -> list[dict[str, Any]]:
    return [item for item in list_deliveries() if item.get("status") not in INACTIVE_STATUSES]


def cancel_delivery(task_id: str) -> dict[str, Any] | None:
    record = load_delivery(task_id)
    if record is None or record.get("status") in INACTIVE_STATUSES:
        return record
    record["status"] = "CANCELLED"
    return save_delivery(record)


def create_delivery(task_file: str | Path, repo_root: str | Path | None = None) -> dict[str, Any]:
    contract = load_contract(task_file)
    contract_path = str(Path(task_file).expanduser().resolve())
    root = worktree.resolve_repo_root(repo_root or core.REPO_ROOT)
    with dispatch_lock():
        if load_delivery(contract["task_id"]) is not None:
            raise DeliveryError(
                f"交付已存在: {contract['task_id']}；请使用 dispatch 复用已有交付"
            )
        record = _prepare_delivery(contract, contract_path, root)
    return record


def dispatch(
    task_file: str | Path,
    repo_root: str | Path | None = None,
    model: str | None = None,
    max_budget_usd: float | None = None,
    start: bool = True,
) -> dict[str, Any]:
    contract = load_contract(task_file)
    contract_path = str(Path(task_file).expanduser().resolve())
    root = worktree.resolve_repo_root(repo_root or core.REPO_ROOT)
    profile = get_role_profile(contract["role"])
    prompt = Path(contract_path).read_text(encoding="utf-8")

    with dispatch_lock():
        record = _prepare_delivery(contract, contract_path, root)
        job = core.submit_task(
            title=f"{contract['task_id']} {contract['role']} {contract['phase']}",
            prompt=prompt,
            cwd=record["worktree"],
            model=model,
            max_budget_usd=max_budget_usd,
            allowed_tools=list(contract["allowed_tools"] or profile.default_tools),
            permission_mode="acceptEdits",
            role=contract["role"],
            delivery_id=contract["task_id"],
            worktree=record["worktree"],
            branch=record["branch"],
            base_sha=record["base_sha"],
            timeout_seconds=contract["timeout_seconds"],
            system_prompt=profile.system_prompt,
            start=start,
        )
        record.setdefault("job_ids", []).append(job["id"])
        record["role"] = contract["role"]
        record["phase"] = contract["phase"]
        record["status"] = "ACTIVE"
        save_delivery(record)
    return {"delivery": record, "job": job}


def _prepare_delivery(
    contract: dict[str, Any],
    contract_path: str,
    repo_root: Path,
) -> dict[str, Any]:
    task_id = str(contract["task_id"])
    existing = load_delivery(task_id)
    if existing is not None:
        if existing.get("status") in INACTIVE_STATUSES:
            raise DeliveryError(f"交付已取消或关闭，不能重新分派: {task_id}")
        active_jobs = _active_job_ids(task_id, existing)
        if active_jobs:
            raise DeliveryError(
                f"交付 {task_id} 仍有未结束的 job: {', '.join(active_jobs)}；"
                "请等待当前 job 结束"
                "（SUCCEEDED/FAILED/CANCELLED/TIMED_OUT）后再分派下一角色"
            )
        recorded_root = existing.get("repo_root")
        if recorded_root and Path(str(recorded_root)).resolve() != repo_root:
            raise DeliveryError(f"交付记录的仓库不一致: {recorded_root} != {repo_root}")
        record = existing
    else:
        record = {
            "task_id": task_id,
            "job_ids": [],
            "status": "ACTIVE",
            "repo_root": str(repo_root),
            "created_at": core.now(),
            "updated_at": core.now(),
        }

    record.update(
        {
            "spec": contract["spec"],
            "role": contract["role"],
            "phase": contract["phase"],
            "base_branch": contract["base_branch"],
            "allowed_paths": list(contract["allowed_paths"]),
            "forbidden_paths": list(contract["forbidden_paths"]),
            "allowed_tools": list(contract["allowed_tools"]),
            "timeout_seconds": contract["timeout_seconds"],
            "contract_path": contract_path,
            "repo_root": str(repo_root),
        }
    )

    peers = _peer_deliveries(task_id, repo_root)
    _check_quota(peers)
    _check_overlap(record, peers)

    placement = worktree.ensure_worktree(
        repo_root,
        task_id,
        contract["base_branch"],
        None if existing is None else existing,
    )
    record.update(placement)
    return save_delivery(record)


def _active_job_ids(task_id: str, record: dict[str, Any]) -> list[str]:
    """返回该交付仍处于 QUEUED/RUNNING 的 job，避免两个角色同时写同一 worktree。"""
    known = {str(job_id) for job_id in record.get("job_ids") or []}
    active: list[str] = []
    for path in core.jobs_dir().iterdir():
        if not path.is_dir():
            continue
        status = core.read_json(path / "status.json", {})
        if path.name not in known and status.get("delivery_id") != task_id:
            continue
        if status.get("status") in ACTIVE_JOB_STATUSES:
            active.append(path.name)
    return sorted(active)


def _peer_deliveries(task_id: str, repo_root: Path) -> list[dict[str, Any]]:
    peers: list[dict[str, Any]] = []
    for item in active_deliveries():
        if item.get("task_id") == task_id:
            continue
        recorded_root = item.get("repo_root")
        if not recorded_root or Path(str(recorded_root)).resolve() != repo_root:
            continue
        peers.append(item)
    return peers


def _check_quota(peers: list[dict[str, Any]]) -> None:
    if len(peers) >= MAX_ACTIVE_DELIVERIES:
        raise ConcurrencyLimitError(
            f"活动交付已达上限 {MAX_ACTIVE_DELIVERIES}；先完成或取消其他交付"
        )


def _check_overlap(record: dict[str, Any], peers: list[dict[str, Any]]) -> None:
    allowed = list(record.get("allowed_paths") or [])
    for peer in peers:
        peer_allowed = list(peer.get("allowed_paths") or [])
        if paths_overlap(allowed, peer_allowed):
            raise PathOverlapError(
                f"allowed_paths 与活动交付 {peer.get('task_id')} 重叠: "
                f"{allowed} ∩ {peer_allowed}"
            )


def paths_overlap(left: list[str], right: list[str]) -> bool:
    """确定性判断两组仓库相对路径是否重叠。"""
    return any(_pair_overlaps(a, b) for a in left for b in right)


def _pair_overlaps(left: str, right: str) -> bool:
    left_is_dir = left.endswith("/")
    right_is_dir = right.endswith("/")
    if left_is_dir and right_is_dir:
        return left == right or left.startswith(right) or right.startswith(left)
    if left_is_dir:
        return right == left[:-1] or right.startswith(left)
    if right_is_dir:
        return left == right[:-1] or left.startswith(right)
    return left == right


def format_delivery(record: dict[str, Any]) -> str:
    job_ids = record.get("job_ids") or []
    lines = [
        f"{record.get('task_id')}  {record.get('status')}  "
        f"{record.get('role')}/{record.get('phase')}",
        f"branch={record.get('branch')}  base_sha={_short_sha(record.get('base_sha'))}",
        f"worktree={record.get('worktree')}",
        f"jobs={len(job_ids)}" + (f"  last={job_ids[-1]}" if job_ids else ""),
    ]
    return "\n".join(lines)


def _short_sha(value: Any) -> str:
    text = str(value or "")
    return text[:12] if text else "-"


__all__ = [
    "MAX_ACTIVE_DELIVERIES",
    "active_deliveries",
    "cancel_delivery",
    "create_delivery",
    "delivery_path",
    "dispatch",
    "dispatch_lock",
    "format_delivery",
    "get_delivery",
    "list_deliveries",
    "load_delivery",
    "paths_overlap",
    "save_delivery",
]
