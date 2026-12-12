from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any


if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from agent_bridge import (
        core,
        delivery,
        delivery_gate,
        diagnostics,
        protection,
        publish,
    )
else:
    from . import core, delivery, delivery_gate, diagnostics, protection, publish


SERVER_INFO = {"name": "caigou-agent-bridge", "version": "0.1.0"}
PROTOCOL_VERSION = "2024-11-05"


TOOLS: list[dict[str, Any]] = [
    {
        "name": "submit_task",
        "description": "向 Claude Code 员工提交一个后台任务，立即返回任务号，不阻塞等待。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "title": {"type": "string", "description": "任务标题"},
                "prompt": {"type": "string", "description": "完整任务说明"},
                "cwd": {"type": "string", "description": "工作目录，默认仓库根目录"},
                "model": {"type": "string", "description": "可选模型别名"},
                "max_budget_usd": {"type": "number", "description": "可选预算上限"},
                "allowed_tools": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "允许使用的工具，默认 Read/Write/Edit/Glob/Grep",
                },
                "permission_mode": {
                    "type": "string",
                    "default": "acceptEdits",
                    "description": "Claude Code permission mode",
                },
                "resume_session_id": {
                    "type": "string",
                    "description": "可选，继续已存在的 Claude 会话",
                },
            },
            "required": ["title", "prompt"],
        },
    },
    {
        "name": "get_task_status",
        "description": "查询任务状态、最近进度和结果预览。",
        "inputSchema": {
            "type": "object",
            "properties": {"job_id": {"type": "string"}},
            "required": ["job_id"],
        },
    },
    {
        "name": "get_task_result",
        "description": "获取任务最终结果、错误输出和产物路径。",
        "inputSchema": {
            "type": "object",
            "properties": {"job_id": {"type": "string"}},
            "required": ["job_id"],
        },
    },
    {
        "name": "list_tasks",
        "description": "列出最近任务及状态。",
        "inputSchema": {
            "type": "object",
            "properties": {"limit": {"type": "integer", "default": 20}},
        },
    },
    {
        "name": "cancel_task",
        "description": "取消正在运行或排队中的任务。",
        "inputSchema": {
            "type": "object",
            "properties": {"job_id": {"type": "string"}},
            "required": ["job_id"],
        },
    },
    {
        "name": "wait_for_task",
        "description": "有上限地等待任务结束，最多 60 秒，避免无限挂起。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "job_id": {"type": "string"},
                "timeout_seconds": {"type": "number", "default": 30, "maximum": 60},
            },
            "required": ["job_id"],
        },
    },
    {
        "name": "create_delivery",
        "description": "按任务契约创建交付、worktree 与交付材料，不启动员工。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "task_file": {"type": "string"},
                "repo_root": {"type": "string"},
            },
            "required": ["task_file"],
        },
    },
    {
        "name": "dispatch_role_task",
        "description": "按契约异步分派角色员工，记录 job start_sha。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "task_file": {"type": "string"},
                "repo_root": {"type": "string"},
                "model": {"type": "string"},
                "max_budget_usd": {"type": "number"},
            },
            "required": ["task_file"],
        },
    },
    {
        "name": "get_delivery_status",
        "description": "查询交付状态、manifest、审批 gate 和作业进度。",
        "inputSchema": {
            "type": "object",
            "properties": {"task_id": {"type": "string"}},
            "required": ["task_id"],
        },
    },
    {
        "name": "get_task_diff",
        "description": "返回交付 base SHA 到当前 worktree 的 diff、变更列表和 diffstat。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "task_id": {"type": "string"},
                "stat": {"type": "boolean", "default": False},
                "name_only": {"type": "boolean", "default": False},
            },
            "required": ["task_id"],
        },
    },
    {
        "name": "record_user_approval",
        "description": "记录用户原话审批并绑定产物 SHA-256；不得改写用户表述。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "task_id": {"type": "string"},
                "gate": {
                    "type": "string",
                    "enum": ["requirements", "design", "release"],
                },
                "statement": {"type": "string"},
                "reason": {"type": "string"},
            },
            "required": ["task_id", "gate", "statement"],
        },
    },
    {
        "name": "publish_stage",
        "description": "校验全部变更路径后，以角色身份提交并推送 task/<TASK-ID>。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "task_id": {"type": "string"},
                "role": {
                    "type": "string",
                    "enum": ["pm", "tl", "dev", "qa"],
                },
                "message": {"type": "string"},
            },
            "required": ["task_id", "role", "message"],
        },
    },
    {
        "name": "publish_dev_pr",
        "description": "仅 Dev：发布当前阶段并创建/更新 Draft PR，不标记 Ready、不合并。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "task_id": {"type": "string"},
                "title": {"type": "string"},
                "message": {"type": "string"},
                "body": {"type": "string"},
            },
            "required": ["task_id", "title", "message"],
        },
    },
    {
        "name": "merge_delivery",
        "description": "release 审批和 checks 通过后，用 gh squash merge 到 main。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "task_id": {"type": "string"},
                "message": {"type": "string"},
            },
            "required": ["task_id", "message"],
        },
    },
    {
        "name": "cleanup_delivery",
        "description": "仅清理 MERGED/CLOSED/CANCELLED 交付的 worktree 与本地/远端任务分支。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "task_id": {"type": "string"},
                "force": {"type": "boolean", "default": False},
            },
            "required": ["task_id"],
        },
    },
    {
        "name": "delivery_gate",
        "description": "只读交付门禁：校验契约、manifest、审批哈希、release commit 与 head。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "task_id": {"type": "string"},
                "head_sha": {"type": "string"},
                "repo_root": {"type": "string"},
            },
            "required": ["task_id", "head_sha"],
        },
    },
    {
        "name": "run_release_check",
        "description": "经理合并前的只读 release dry-run 检查：本地门禁、PR、checks 和验证命令。",
        "inputSchema": {
            "type": "object",
            "properties": {"task_id": {"type": "string"}},
            "required": ["task_id"],
        },
    },
    {
        "name": "protect_main",
        "description": "通过 gh api 严格配置 main 分支保护（PR、四 checks、禁止强推/删除）。",
        "inputSchema": {
            "type": "object",
            "properties": {"repo_root": {"type": "string"}},
        },
    },
    {
        "name": "doctor",
        "description": "检查 Git、gh 登录、Claude CLI、Python、桥目录和 MCP 注册状态。",
        "inputSchema": {"type": "object", "properties": {}},
    },
]


def call_tool(name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    if name == "submit_task":
        return core.submit_task(
            title=arguments["title"],
            prompt=arguments["prompt"],
            cwd=arguments.get("cwd"),
            model=arguments.get("model"),
            max_budget_usd=arguments.get("max_budget_usd"),
            allowed_tools=arguments.get("allowed_tools"),
            permission_mode=arguments.get("permission_mode", "acceptEdits"),
            resume_session_id=arguments.get("resume_session_id"),
        )
    if name == "get_task_status":
        return core.get_status(arguments["job_id"])
    if name == "get_task_result":
        return core.get_result(arguments["job_id"])
    if name == "list_tasks":
        return {"tasks": core.list_tasks(limit=int(arguments.get("limit", 20)))}
    if name == "cancel_task":
        return core.cancel_task(arguments["job_id"])
    if name == "wait_for_task":
        timeout = min(float(arguments.get("timeout_seconds", 30)), 60.0)
        return core.wait_until_terminal(arguments["job_id"], timeout_seconds=timeout)
    if name == "create_delivery":
        return delivery.create_delivery(
            arguments["task_file"], repo_root=arguments.get("repo_root")
        )
    if name == "dispatch_role_task":
        return delivery.dispatch(
            arguments["task_file"],
            repo_root=arguments.get("repo_root"),
            model=arguments.get("model"),
            max_budget_usd=arguments.get("max_budget_usd"),
        )
    if name == "get_delivery_status":
        return delivery.delivery_status(arguments["task_id"])
    if name == "get_task_diff":
        return publish.get_task_diff(
            arguments["task_id"],
            stat=bool(arguments.get("stat", False)),
            name_only=bool(arguments.get("name_only", False)),
        )
    if name == "record_user_approval":
        return delivery.record_approval(
            arguments["task_id"],
            arguments["gate"],
            arguments["statement"],
            reason=str(arguments.get("reason", "")),
        )
    if name == "publish_stage":
        return publish.publish_stage(
            arguments["task_id"], arguments["role"], arguments["message"]
        )
    if name == "publish_dev_pr":
        return publish.publish_dev_pr(
            arguments["task_id"],
            arguments["title"],
            arguments["message"],
            body=arguments.get("body"),
        )
    if name == "merge_delivery":
        return publish.merge_delivery(arguments["task_id"], arguments["message"])
    if name == "cleanup_delivery":
        return publish.cleanup_delivery(
            arguments["task_id"], force=bool(arguments.get("force", False))
        )
    if name == "delivery_gate":
        return delivery_gate.delivery_gate(
            arguments["task_id"],
            arguments["head_sha"],
            repo_root=arguments.get("repo_root"),
        )
    if name == "run_release_check":
        return delivery_gate.run_release_check(arguments["task_id"])
    if name == "protect_main":
        return protection.protect_main(repo_root=arguments.get("repo_root"))
    if name == "doctor":
        return diagnostics.doctor()
    raise KeyError(f"未知工具: {name}")


def _jsonrpc_result(request_id: Any, result: dict[str, Any]) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": request_id, "result": result}


def _jsonrpc_error(request_id: Any, code: int, message: str) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": request_id, "error": {"code": code, "message": message}}


def _handle(request: dict[str, Any]) -> dict[str, Any] | None:
    method = request.get("method")
    request_id = request.get("id")
    params = request.get("params") or {}
    if request_id is None:
        return None
    if method == "initialize":
        requested = params.get("protocolVersion") or PROTOCOL_VERSION
        return _jsonrpc_result(
            request_id,
            {
                "protocolVersion": requested,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": SERVER_INFO,
            },
        )
    if method == "ping":
        return _jsonrpc_result(request_id, {})
    if method == "tools/list":
        return _jsonrpc_result(request_id, {"tools": TOOLS})
    if method == "tools/call":
        name = params.get("name", "")
        arguments = params.get("arguments") or {}
        try:
            payload = call_tool(name, arguments)
            text = json.dumps(payload, ensure_ascii=False, indent=2)
            return _jsonrpc_result(
                request_id,
                {"content": [{"type": "text", "text": text}], "isError": False},
            )
        except Exception as exc:  # noqa: BLE001 - MCP must return tool errors
            return _jsonrpc_result(
                request_id,
                {
                    "content": [{"type": "text", "text": f"{type(exc).__name__}: {exc}"}],
                    "isError": True,
                },
            )
    return _jsonrpc_error(request_id, -32601, f"Method not found: {method}")


def serve(reader: Any = None, writer: Any = None) -> None:
    reader = reader or sys.stdin
    writer = writer or sys.stdout
    for line in reader:
        line = line.strip()
        if not line:
            continue
        try:
            request = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not isinstance(request, dict):
            continue
        response = _handle(request)
        if response is not None:
            writer.write(json.dumps(response, ensure_ascii=False) + "\n")
            writer.flush()


def main() -> int:
    serve()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
