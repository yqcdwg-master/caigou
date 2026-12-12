from __future__ import annotations

import os
import signal
import subprocess
import sys
from typing import Any, cast

from . import core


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
        core.EMPLOYEE_SYSTEM_PROMPT,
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
            process.terminate()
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
            )
            assert process.stdin is not None
            assert process.stdout is not None
            try:
                process.stdin.write(request["prompt"])
                process.stdin.close()
            except BrokenPipeError:
                pass
            for line in process.stdout:
                events.write(line)
                events.flush()
            exit_code = process.wait()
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
    if status.get("status") == "CANCELLED":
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


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: python -m agent_bridge.runner <job-id>", file=sys.stderr)
        return 2
    status = run_job(sys.argv[1])
    return 0 if status.get("status") == "SUCCEEDED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
