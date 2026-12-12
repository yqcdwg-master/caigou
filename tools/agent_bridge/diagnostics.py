"""环境自检与 MCP 注册（MGR-04）。

``doctor`` 只读检查本机依赖并输出结构化结果；``install_mcp`` 幂等地把
bridge 注册到 Codex MCP，不写任何令牌或敏感配置。
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from typing import Any

from . import core, gitops, worktree
from .errors import DeliveryError


MCP_SERVER_NAME = "agent_bridge"
MCP_SERVER_PATH = Path(__file__).resolve().parent / "mcp_server.py"
CHECK_TIMEOUT_SECONDS = 20


def _run(command: list[str]) -> tuple[int, str]:
    try:
        process = subprocess.run(
            command,
            capture_output=True,
            text=True,
            check=False,
            timeout=CHECK_TIMEOUT_SECONDS,
        )
    except subprocess.TimeoutExpired as exc:
        return 124, f"超时: {exc}"
    except OSError as exc:
        return 127, f"无法执行: {exc}"
    output = (process.stdout or process.stderr or "").strip()
    return process.returncode, output


def _writable(path: Path) -> tuple[bool, str]:
    try:
        path.mkdir(parents=True, exist_ok=True)
        probe = path / ".write-probe"
        probe.write_text("ok\n", encoding="utf-8")
        probe.unlink()
    except OSError as exc:
        return False, f"不可写: {exc}"
    return True, str(path)


def _check(name: str, ok: bool, detail: str) -> dict[str, Any]:
    return {"name": name, "ok": bool(ok), "detail": detail}


def _mcp_registered(output: str) -> bool:
    """只认精确的 ``agent_bridge`` 条目，避免被 ``agent_bridge_extra`` 误判。"""
    for raw in output.splitlines():
        line = raw.strip().lstrip("-*").strip()
        if not line:
            continue
        token = line.split()[0].strip("\"'")
        if token == MCP_SERVER_NAME:
            return True
    return False


def doctor() -> dict[str, Any]:
    checks: list[dict[str, Any]] = []

    git_ok, git_detail = gitops.describe_git_version()
    checks.append(_check("git", git_ok, git_detail))

    gh_code, gh_detail = _run([core.gh_bin(), "auth", "status"])
    checks.append(
        _check(
            "gh_auth",
            gh_code == 0,
            gh_detail or f"exit={gh_code}",
        )
    )

    claude_code, claude_detail = _run([core.claude_bin(), "--version"])
    checks.append(
        _check("claude_cli", claude_code == 0, claude_detail or f"exit={claude_code}")
    )

    python_code, python_detail = _run([sys.executable, "--version"])
    checks.append(
        _check("python", python_code == 0, python_detail or f"exit={python_code}")
    )

    home_ok, home_detail = _writable(core.bridge_home())
    checks.append(_check("bridge_home", home_ok, home_detail))

    worktree_ok, worktree_detail = _writable(worktree.worktree_root())
    checks.append(_check("worktree_root", worktree_ok, worktree_detail))

    mcp_code, mcp_detail = _run([core.codex_bin(), "mcp", "list"])
    mcp_registered = mcp_code == 0 and _mcp_registered(mcp_detail)
    checks.append(
        _check(
            "mcp_registration",
            mcp_registered,
            mcp_detail if mcp_code == 0 else (mcp_detail or f"exit={mcp_code}"),
        )
    )

    return {
        "ok": all(check["ok"] for check in checks),
        "server": MCP_SERVER_NAME,
        "python": sys.executable,
        "mcp_server": str(MCP_SERVER_PATH),
        "bridge_home": str(core.bridge_home()),
        "worktree_root": str(worktree.worktree_root()),
        "checks": checks,
    }


def install_mcp() -> dict[str, Any]:
    if not MCP_SERVER_PATH.is_file():
        raise DeliveryError(f"MCP server 文件不存在: {MCP_SERVER_PATH}")
    codex = core.codex_bin()
    bridge_home = core.bridge_home()
    commands: list[list[str]] = [
        [codex, "mcp", "remove", MCP_SERVER_NAME],
        [
            codex,
            "mcp",
            "add",
            MCP_SERVER_NAME,
            "--env",
            f"AGENT_BRIDGE_HOME={bridge_home}",
            "--",
            sys.executable,
            str(MCP_SERVER_PATH),
        ],
    ]
    remove_code, remove_detail = _run(commands[0])
    add_code, add_detail = _run(commands[1])
    if add_code != 0:
        raise DeliveryError(
            f"注册 MCP 失败（exit={add_code}）: {add_detail or remove_detail}"
        )
    return {
        "server": MCP_SERVER_NAME,
        "registered": True,
        "removed_existing": remove_code == 0,
        "remove_detail": remove_detail,
        "add_detail": add_detail,
        "python": sys.executable,
        "bridge_home": str(bridge_home),
        "mcp_server": str(MCP_SERVER_PATH),
        "commands": commands,
    }


__all__ = ["MCP_SERVER_NAME", "doctor", "install_mcp"]
