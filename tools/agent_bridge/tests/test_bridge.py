from __future__ import annotations

import json
from pathlib import Path

from agent_bridge import core, runner


FAKE_CLAUDE = """#!/usr/bin/env python3
import json
import sys

prompt = sys.stdin.read()
print(json.dumps({"type": "system", "subtype": "init", "session_id": "fake"}), flush=True)
print(json.dumps({
    "type": "assistant",
    "message": {"content": [{"type": "text", "text": "working on " + prompt[:20]}]},
}), flush=True)
print(json.dumps({
    "type": "result",
    "subtype": "success",
    "is_error": False,
    "duration_ms": 5,
    "num_turns": 1,
    "result": "fake result: " + prompt.strip(),
    "session_id": "fake",
    "total_cost_usd": 0.0,
}), flush=True)
"""


def test_submit_then_run_job_updates_status(tmp_path: Path, monkeypatch) -> None:
    fake_claude = tmp_path / "fake_claude"
    fake_claude.write_text(FAKE_CLAUDE, encoding="utf-8")
    fake_claude.chmod(0o755)
    monkeypatch.setenv("AGENT_BRIDGE_HOME", str(tmp_path / "bridge"))
    monkeypatch.setenv("AGENT_BRIDGE_CLAUDE_BIN", str(fake_claude))

    status = core.submit_task(
        title="demo",
        prompt="hello employee",
        cwd=tmp_path,
        start=False,
    )
    assert status["status"] == "QUEUED"

    runner.run_job(status["id"])
    result = core.get_status(status["id"])
    assert result["status"] == "SUCCEEDED"
    assert result["result_text"] == "fake result: hello employee"
    assert result["elapsed_seconds"] >= 0
    assert any("working on" in item for item in result["progress"])


def test_mcp_tools_list_and_status_call(tmp_path: Path, monkeypatch) -> None:
    from agent_bridge import mcp_server

    monkeypatch.setenv("AGENT_BRIDGE_HOME", str(tmp_path / "bridge"))
    status = core.submit_task(
        title="demo",
        prompt="hello",
        cwd=tmp_path,
        start=False,
    )

    listed = mcp_server._handle({"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}})
    assert listed is not None
    names = {tool["name"] for tool in listed["result"]["tools"]}
    assert {"submit_task", "get_task_status", "get_task_result", "list_tasks"} <= names

    response = mcp_server._handle(
        {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/call",
            "params": {"name": "get_task_status", "arguments": {"job_id": status["id"]}},
        }
    )
    assert response is not None
    payload = json.loads(response["result"]["content"][0]["text"])
    assert payload["id"] == status["id"]
    assert payload["status"] == "QUEUED"
