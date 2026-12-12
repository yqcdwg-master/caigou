from __future__ import annotations

import os
import signal
import subprocess
import sys
import threading
import time
from typing import Any, cast

from . import core


TERMINATE_GRACE_SECONDS = 2.0


def _command(request: dict[str, Any]) -> list[str]:
    command = [
        core.claude_bin(),
        "-p",
        "--verbose",
        "--output-format",
        "stream-json",
        "--permission-mode",
        request.get("permission_mode") or "acceptEdits",
        "--append-system-prompt",
        request.get("system_prompt") or core.EMPLOYEE_SYSTEM_PROMPT,
    ]
    if request.get("resume_session_id"):
        command.extend(["--resume", request["resume_session_id"]])
    else:
        command.extend(["--session-id", request["session_id"]])
    if request.get("model"):
        command.extend(["--model", request["model"]])
    if request.get("max_budget_usd"):
        command.extend(["--max-budget-usd", str(request["max_budget_usd"])])
    allowed_tools = request.get("allowed_tools") or core.DEFAULT_ALLOWED_TOOLS
    command.extend(["--allowedTools", ",".join(allowed_tools)])
    return command


def run_job(job_id: str) -> dict[str, Any]:
    job = core.job_dir(job_id)
    request = cast(dict[str, Any], core.read_json(job / "request.json"))
    status = cast(dict[str, Any], core.read_json(job / "status.json"))
    status.update(
        {
            "status": "RUNNING",
            "started_at": core.now(),
            "runner_pid": os.getpid(),
            "heartbeat_at": core.now(),
        }
    )
    core.write_json(job / "status.json", status)

    process: subprocess.Popen[str] | None = None

    def stop(signum: int, _frame: Any) -> None:
        if process is not None and process.poll() is None:
            terminate_process_group(process)
        latest = core.read_json(job / "status.json", {})
        if latest.get("status") != "CANCELLED":
            latest.update(
                {
                    "status": "CANCELLED",
                    "finished_at": core.now(),
                    "exit_code": 128 + signum,
                    "error": "runner 收到终止信号。",
                }
            )
            core.write_json(job / "status.json", latest)
        raise SystemExit(128 + signum)

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)

    environment = {
        **os.environ,
        "NO_COLOR": "1",
        "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1",
    }
    try:
        with (
            (job / "events.jsonl").open("a", encoding="utf-8") as events,
            (job / "claude-stderr.log").open("a", encoding="utf-8") as stderr,
        ):
            process = subprocess.Popen(
                _command(request),
                cwd=request["cwd"],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=stderr,
                text=True,
                bufsize=1,
                env=environment,
                start_new_session=True,
            )
            status["claude_pid"] = process.pid
            core.write_json(job / "status.json", status)
            assert process.stdin is not None
            assert process.stdout is not None
            try:
                process.stdin.write(request["prompt"])
                process.stdin.close()
            except BrokenPipeError:
                pass
            timer = _start_timeout_watchdog(job, request, process)
            try:
                for line in process.stdout:
                    events.write(line)
                    events.flush()
                exit_code = process.wait()
            finally:
                if timer is not None:
                    timer.cancel()
    except FileNotFoundError as exc:
        status.update(
            {
                "status": "FAILED",
                "finished_at": core.now(),
                "error": f"找不到 Claude Code 可执行文件: {exc}",
            }
        )
        core.write_json(job / "status.json", status)
        return status

    status = cast(dict[str, Any], core.read_json(job / "status.json"))
    if status.get("status") in {"CANCELLED", "TIMED_OUT"}:
        return status
    status["exit_code"] = exit_code
    final = core.find_final_event(job)
    if final:
        core.apply_result(status, final)
        if exit_code != 0 and status.get("status") == "SUCCEEDED":
            status["status"] = "FAILED"
            status["error"] = f"Claude Code 退出码为 {exit_code}。"
    else:
        status.update(
            {
                "status": "FAILED",
                "finished_at": core.now(),
                "error": "未收到最终结果事件，请检查 claude-stderr.log。",
            }
        )
    core.write_json(job / "status.json", status)
    return status


def _start_timeout_watchdog(
    job: Any,
    request: dict[str, Any],
    process: subprocess.Popen[str],
) -> threading.Timer | None:
    timeout = request.get("timeout_seconds")
    if isinstance(timeout, bool) or not isinstance(timeout, int) or timeout <= 0:
        return None

    def on_timeout() -> None:
        if process.poll() is not None:
            return
        latest = core.read_json(job / "status.json", {})
        if latest.get("status") not in core.TERMINAL_STATUSES:
            latest.update(
                {
                    "status": "TIMED_OUT",
                    "finished_at": core.now(),
                    "error": f"执行超过 {timeout} 秒，已终止 Claude 进程组。",
                    "exit_code": -signal.SIGKILL,
                }
            )
            core.write_json(job / "status.json", latest)
        terminate_process_group(process)

    timer = threading.Timer(float(timeout), on_timeout)
    timer.daemon = True
    timer.start()
    return timer


def terminate_process_group(process: subprocess.Popen[str]) -> None:
    try:
        os.killpg(os.getpgid(process.pid), signal.SIGTERM)
    except ProcessLookupError:
        return
    deadline = time.monotonic() + TERMINATE_GRACE_SECONDS
    while time.monotonic() < deadline:
        if process.poll() is not None:
            return
        time.sleep(0.1)
    try:
        os.killpg(os.getpgid(process.pid), signal.SIGKILL)
    except ProcessLookupError:
        pass


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: python -m agent_bridge.runner <job-id>", file=sys.stderr)
        return 2
    status = run_job(sys.argv[1])
    return 0 if status.get("status") == "SUCCEEDED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
