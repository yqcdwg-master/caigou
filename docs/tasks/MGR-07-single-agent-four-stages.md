# MGR-07：四阶段单 agent 开发模式治理修订

新特性开发不再拆分为 PM、TL、Dev、QA 四个独立的 Claude Code 员工角色，
改由 Codex（本 agent）依次完成四个阶段；bridge 降级为可选历史工装。

<!--
task_id = "MGR-07"
title = "四阶段单 agent 开发模式治理修订"
spec = "MGR"
role = "manager"
phase = "delivery"
revision = 1
created_at = "2026-12-13"
updated_at = "2026-12-13"
manager = "codex"
base_branch = "main"
allowed_paths = [
  "AGENTS.md",
  "docs/tasks/MGR-07-single-agent-four-stages.md",
  "docs/delivery/MGR-07/",
]
forbidden_paths = [
  "backend/",
  "frontend/",
  ".github/",
  "tools/agent_bridge/",
  ".agent-bridge/",
]
depends_on = []
allowed_tools = [
  "Read",
  "Write",
  "Edit",
  "Glob",
  "Grep",
  "Bash(git status:*)",
  "Bash(git diff:*)",
  "Bash(git log:*)",
  "Bash(sha256sum:*)",
]
timeout_seconds = 600
verification = [
  "test -s AGENTS.md",
  "rg -n '四阶段开发' AGENTS.md",
  "test -s docs/delivery/MGR-07/manifest.toml",
]
-->
