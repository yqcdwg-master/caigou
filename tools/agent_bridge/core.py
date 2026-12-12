from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


TOOLS_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = TOOLS_DIR.parent
TERMINAL_STATUSES = {"SUCCEEDED", "FAILED", "CANCELLED", "TIMED_OUT"}
DEFAULT_ALLOWED_TOOLS = ["Read", "Write", "Edit", "Glob", "Grep"]
EMPLOYEE_SYSTEM_PROMPT = (
    "你是由开发经理管理的员工 agent。只完成当前任务，不扩大范围；"
    "不执行破坏性命令，不执行 git commit 或 git push；"
    "完成后用中文报告变更文件、验证结果、未解决问题和风险。"
)


def now() -> str:
    return datetime.now(UTC).isoformat()


def bridge_home() -> Path:
    configured = os.environ.get("AGENT_BRIDGE_HOME")
    home = Path(configured).expanduser() if configured else REPO_ROOT / ".agent-bridge"
    home.mkdir(parents=True, exist_ok=True)
    return home.resolve()


def jobs_dir() -> Path:
    path = bridge_home() / "jobs"
    path.mkdir(parents=True, exist_ok=True)
    return path


def job_dir(job_id: str) -> Path:
    path = jobs_dir() / job_id
    if not path.is_dir():
        raise KeyError(f"任务不存在: {job_id}")
    return path


def read_json(path: Path, default: Any = None) -> Any:
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    os.replace(temporary, path)


def claude_bin() -> str:
    return os.environ.get("AGENT_BRIDGE_CLAUDE_BIN", "claude")


def gh_bin() -> str:
    return os.environ.get("AGENT_BRIDGE_GH_BIN", "gh")


def codex_bin() -> str:
    return os.environ.get("AGENT_BRIDGE_CODEX_BIN", "codex")


def _pid_alive(pid: int | None) -> bool:
    if not pid:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def _runner_pid(job: Path, status: dict[str, Any]) -> int | None:
    pid = status.get("runner_pid")
    if pid:
        return int(pid)
    launch = read_json(job / "launch.json", {})
    return int(launch["runner_pid"]) if launch.get("runner_pid") else None


def _last_activity(job: Path) -> str | None:
    candidates = [
        job / "events.jsonl",
        job / "claude-stderr.log",
        job / "status.json",
    ]
    existing = [path for path in candidates if path.exists()]
    if not existing:
        return None
    latest = max(existing, key=lambda path: path.stat().st_mtime)
    return datetime.fromtimestamp(latest.stat().st_mtime, UTC).isoformat()


def _parse_event_lines(path: Path, limit: int | None = None) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    if limit is not None:
        lines = lines[-limit:]
    events: list[dict[str, Any]] = []
    for line in lines:
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(event, dict):
            events.append(event)
    return events


def _truncate(value: Any, length: int = 180) -> str:
    text = str(value).replace("\n", " ").strip()
    return text if len(text) <= length else text[: length - 1] + "…"


def summarize_event(event: dict[str, Any]) -> str:
    event_type = event.get("type")
    if event_type == "system":
        return f"system:{event.get('subtype', '')}"
    if event_type == "assistant":
        blocks = event.get("message", {}).get("content", [])
        parts: list[str] = []
        for block in blocks if isinstance(blocks, list) else []:
            if not isinstance(block, dict):
                continue
            if block.get("type") == "text":
                parts.append(_truncate(block.get("text", "")))
            elif block.get("type") == "tool_use":
                payload = block.get("input") or {}
                target = (
                    payload.get("command")
                    or payload.get("file_path")
                    or payload.get("pattern")
                    or payload.get("description")
                    or ""
                )
                parts.append(f"tool:{block.get('name')} {_truncate(target, 120)}")
        return " | ".join(part for part in parts if part) or "assistant"
    if event_type == "user":
        return "tool_result"
    if event_type == "result":
        return f"result:{event.get('subtype', '')}"
    return str(event_type or "event")


def find_final_event(job: Path) -> dict[str, Any] | None:
    final: dict[str, Any] | None = None
    for event in _parse_event_lines(job / "events.jsonl"):
        if event.get("type") == "result":
            final = event
    return final


def apply_result(status: dict[str, Any], final: dict[str, Any]) -> None:
    failed = bool(final.get("is_error")) or final.get("subtype") == "error"
    status.update(
        {
            "status": "FAILED" if failed else "SUCCEEDED",
            "finished_at": status.get("finished_at") or now(),
            "result_text": final.get("result", ""),
            "session_id": final.get("session_id") or status.get("session_id"),
            "total_cost_usd": final.get("total_cost_usd"),
            "num_turns": final.get("num_turns"),
            "result_subtype": final.get("subtype"),
        }
    )


def _progress(job: Path, limit: int = 5) -> list[str]:
    events = _parse_event_lines(job / "events.jsonl", limit=limit * 4)
    summaries = [summarize_event(event) for event in events]
    return [item for item in summaries if item][-limit:]


def refresh_status(status: dict[str, Any]) -> dict[str, Any]:
    job = job_dir(status["id"])
    if status.get("status") in {"QUEUED", "RUNNING"}:
        pid = _runner_pid(job, status)
        alive = _pid_alive(pid)
        status["runner_alive"] = alive
        if pid and not alive:
            final = find_final_event(job)
            if final:
                apply_result(status, final)
            else:
                status.update(
                    {
                        "status": "FAILED",
                        "finished_at": now(),
                        "error": "runner 已退出，但未找到最终结果事件。请查看 runner.log。",
                    }
                )
            write_json(job / "status.json", status)
    created = status.get("created_at")
    if created:
        created_at = datetime.fromisoformat(created)
        end = (
            datetime.fromisoformat(status["finished_at"])
            if status.get("finished_at")
            else datetime.now(UTC)
        )
        status["elapsed_seconds"] = max(0, int((end - created_at).total_seconds()))
    status["last_activity_at"] = _last_activity(job)
    status["progress"] = _progress(job)
    result_text = status.get("result_text") or ""
    status["result_preview"] = _truncate(result_text, 500)
    return status


def submit_task(
    *,
    title: str,
    prompt: str,
    cwd: str | Path | None = None,
    model: str | None = None,
    max_budget_usd: float | None = None,
    allowed_tools: list[str] | None = None,
    permission_mode: str = "acceptEdits",
    resume_session_id: str | None = None,
    start: bool = True,
    role: str | None = None,
    delivery_id: str | None = None,
    worktree: str | Path | None = None,
    branch: str | None = None,
    base_sha: str | None = None,
    start_sha: str | None = None,
    timeout_seconds: int | None = None,
    system_prompt: str | None = None,
) -> dict[str, Any]:
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    job_id = f"TASK-{stamp}-{uuid.uuid4().hex[:6]}"
    job = jobs_dir() / job_id
    job.mkdir(parents=True, exist_ok=False)
    request = {
        "id": job_id,
        "title": title,
        "prompt": prompt,
        "cwd": str(Path(cwd or REPO_ROOT).expanduser().resolve()),
        "model": model,
        "max_budget_usd": max_budget_usd,
        "allowed_tools": allowed_tools or DEFAULT_ALLOWED_TOOLS,
        "permission_mode": permission_mode,
        "session_id": str(uuid.uuid4()),
        "resume_session_id": resume_session_id,
        "role": role,
        "delivery_id": delivery_id,
        "worktree": str(Path(worktree).expanduser().resolve()) if worktree else None,
        "branch": branch,
        "base_sha": base_sha,
        "start_sha": start_sha,
        "timeout_seconds": timeout_seconds,
        "system_prompt": system_prompt,
        "created_at": now(),
    }
    write_json(job / "request.json", request)
    (job / "task.md").write_text(prompt.rstrip() + "\n", encoding="utf-8")
    status = {
        "id": job_id,
        "title": title,
        "status": "QUEUED",
        "created_at": request["created_at"],
        "started_at": None,
        "finished_at": None,
        "cwd": request["cwd"],
        "session_id": request["session_id"],
        "model": model,
        "role": role,
        "delivery_id": delivery_id,
        "worktree": request["worktree"],
        "branch": branch,
        "base_sha": base_sha,
        "start_sha": start_sha,
        "timeout_seconds": timeout_seconds,
        "runner_pid": None,
        "exit_code": None,
        "total_cost_usd": None,
        "result_text": "",
        "error": None,
        "job_dir": str(job),
    }
    write_json(job / "status.json", status)
    if start:
        try:
            _launch_runner(job_id)
        except Exception as exc:  # noqa: BLE001 - failure must be persisted
            status.update(
                {
                    "status": "FAILED",
                    "finished_at": now(),
                    "error": f"启动 runner 失败: {exc}",
                }
            )
            write_json(job / "status.json", status)
    return get_status(job_id)


def _launch_runner(job_id: str) -> None:
    job = job_dir(job_id)
    environment = os.environ.copy()
    environment["PYTHONPATH"] = os.pathsep.join(
        [str(TOOLS_DIR), environment.get("PYTHONPATH", "")]
    ).strip(os.pathsep)
    with (job / "runner.log").open("ab") as log:
        process = subprocess.Popen(
            [sys.executable, "-m", "agent_bridge.runner", job_id],
            cwd=TOOLS_DIR,
            stdin=subprocess.DEVNULL,
            stdout=log,
            stderr=subprocess.STDOUT,
            start_new_session=True,
            env=environment,
        )
    write_json(job / "launch.json", {"runner_pid": process.pid, "launched_at": now()})


def get_status(job_id: str) -> dict[str, Any]:
    status = read_json(job_dir(job_id) / "status.json")
    if not status:
        raise KeyError(f"任务状态不存在: {job_id}")
    return refresh_status(status)


def get_result(job_id: str) -> dict[str, Any]:
    job = job_dir(job_id)
    status = get_status(job_id)
    final = find_final_event(job)
    stderr = ""
    stderr_path = job / "claude-stderr.log"
    if stderr_path.exists():
        stderr_lines = stderr_path.read_text(encoding="utf-8", errors="replace").splitlines()
        stderr = "\n".join(stderr_lines[-30:])
    return {
        "status": status,
        "final_event": final,
        "result_text": status.get("result_text", ""),
        "stderr_tail": stderr,
        "paths": {
            "job_dir": str(job),
            "task": str(job / "task.md"),
            "events": str(job / "events.jsonl"),
            "status": str(job / "status.json"),
        },
    }


def list_tasks(limit: int = 20) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for path in jobs_dir().iterdir():
        if not path.is_dir():
            continue
        status = read_json(path / "status.json")
        if not status:
            continue
        try:
            status = get_status(path.name)
        except KeyError:
            continue
        items.append(status)
    items.sort(key=lambda item: item.get("created_at", ""), reverse=True)
    return items[:limit]


def cancel_task(job_id: str) -> dict[str, Any]:
    job = job_dir(job_id)
    status = read_json(job / "status.json", {})
    if not status:
        raise KeyError(f"任务状态不存在: {job_id}")
    if status.get("status") in TERMINAL_STATUSES:
        return refresh_status(status)
    pid = _runner_pid(job, status)
    status.update(
        {
            "status": "CANCELLED",
            "finished_at": now(),
            "error": "任务已被开发经理取消。",
        }
    )
    write_json(job / "status.json", status)
    if pid and _pid_alive(pid):
        try:
            os.killpg(os.getpgid(pid), signal.SIGTERM)
        except ProcessLookupError:
            pass
    delivery_id = status.get("delivery_id")
    if delivery_id:
        from agent_bridge import delivery as delivery_module

        delivery_module.cancel_delivery(str(delivery_id))
    return refresh_status(status)


def format_status(status: dict[str, Any]) -> str:
    elapsed = status.get("elapsed_seconds", 0)
    minutes, seconds = divmod(int(elapsed), 60)
    hours, minutes = divmod(minutes, 60)
    elapsed_text = f"{hours:02d}:{minutes:02d}:{seconds:02d}"
    lines = [
        f"{status['id']}  {status['status']}  {elapsed_text}  {status.get('title', '')}",
    ]
    if status.get("runner_alive") is not None:
        lines.append(f"runner_alive={status['runner_alive']}")
    progress = status.get("progress") or []
    if progress:
        lines.append("last: " + progress[-1])
    elif status.get("status") == "QUEUED":
        lines.append("last: 等待 runner 启动")
    if status.get("error"):
        lines.append(f"error: {_truncate(status['error'], 300)}")
    if status.get("result_preview"):
        lines.append(f"result: {status['result_preview']}")
    if status.get("total_cost_usd") is not None:
        lines.append(f"cost_usd={status['total_cost_usd']}")
    return "\n".join(lines)


def wait_until_terminal(
    job_id: str,
    timeout_seconds: float,
    interval_seconds: float = 2.0,
) -> dict[str, Any]:
    deadline = time.monotonic() + timeout_seconds
    while True:
        status = get_status(job_id)
        if status.get("status") in TERMINAL_STATUSES:
            return status
        if time.monotonic() >= deadline:
            return status
        time.sleep(interval_seconds)
