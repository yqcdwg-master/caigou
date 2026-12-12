# MGR-02：角色契约与异步交付状态机

你是受开发经理管理的 Dev Claude Code 员工。只修改允许路径，不执行 git commit、push、merge 或 rebase。

<!--
task_id = "MGR-02"
title = "角色契约与异步交付状态机"
spec = "MGR"
role = "dev"
phase = "implementation"
revision = 1
created_at = "2026-12-12"
updated_at = "2026-12-12"
manager = "codex"
base_branch = "main"
allowed_paths = [
  "tools/agent_bridge/",
  "docs/tasks/MGR-02-role-delivery-state.md",
]
forbidden_paths = [
  "backend/",
  "frontend/",
  ".github/",
  "docs/development/",
  "docs/delivery/",
  "docs/specs/",
]
depends_on = ["MGR-01"]
allowed_tools = [
  "Read",
  "Write",
  "Edit",
  "Glob",
  "Grep",
  "Bash(git status:*)",
  "Bash(git diff:*)",
  "Bash(python3:*)",
  "Bash(rg:*)",
]
timeout_seconds = 3600
verification = [
  "PYTHONPATH=tools backend/.venv/bin/python -m pytest tools/agent_bridge/tests",
  "backend/.venv/bin/python -m compileall -q tools/agent_bridge",
  "cd backend && uv run ruff check ../tools/agent_bridge",
]
-->

## 背景

`tools/agent_bridge` 当前只能提交无角色、无交付状态的后台任务。MGR-01 已建立四角色制度和任务契约。本任务实现控制面的第一层：可解析任务契约、创建交付、按角色异步分派、隔离 worktree、最多 2 路并发、路径重叠检测和运行超时。

审批、材料哈希、PR 发布、MCP 和发布 dry-run 不在本任务，留给 MGR-03～05。

## 目标

1. 新增任务契约解析器：读取 Markdown 中 HTML 注释内的 TOML，校验必填字段、角色枚举、正整数超时和路径列表。
2. 新增交付（delivery）运行时状态：task_id、role、phase、branch、worktree、base_sha、job_ids、status、created_at、updated_at；数据写入 `.agent-bridge/deliveries/<TASK-ID>/delivery.json`。
3. 新增四角色 profile：`pm`、`tl`、`dev`、`qa`，每个 profile 有独立系统提示和默认工具，不得跨角色。
4. 新增 Git worktree 生命周期：任务分支固定 `task/<TASK-ID>`；默认 worktree 根 `~/.codex/worktrees`，可用 `AGENT_BRIDGE_WORKTREE_ROOT` 覆盖；同一交付的后续角色复用已有分支/worktree，不重复创建。
5. 新增并发控制：使用 `.agent-bridge/locks/dispatch.lock` 和 `fcntl.flock`；未被取消且未完成的交付最多 2 个；两个活动交付的 `allowed_paths` 重叠时拒绝新分派。
6. 扩展异步 job：request/status 记录 `role`、`delivery_id`、`worktree`、`branch`、`base_sha`、`timeout_seconds`；`submit` 返回后立即可查询。
7. 增加运行超时看门狗：超过 `timeout_seconds` 终止 Claude 进程组并写入 `TIMED_OUT`，不能无限运行。
8. CLI 增加：
   - `create-delivery --task-file PATH [--repo-root PATH]`
   - `dispatch --task-file PATH [--model MODEL] [--max-budget-usd N] [--json]`
   - `delivery-status TASK-ID [--json]`
   - 保留现有 `submit/status/result/list/cancel/wait` 兼容行为。

## 必读

- `AGENTS.md`
- `docs/development/MANAGER_PLAYBOOK.md`
- `docs/tasks/README.md`
- `docs/tasks/_TEMPLATE.md`
- `docs/delivery/README.md`
- `tools/agent_bridge/core.py`
- `tools/agent_bridge/runner.py`
- `tools/agent_bridge/bridge.py`
- `tools/agent_bridge/tests/test_bridge.py`

## 实现约束

- 保持现有 `submit_task` Python API 兼容；新增参数必须有默认值。
- 不引入第三方依赖，契约 TOML 使用 Python 标准库 `tomllib`。
- 不在 bridge 中自动 commit/push/merge；本任务的 worktree 允许有未提交修改。
- 执行员工当前目录必须是该交付的 worktree；后续角色复用同一 worktree。
- 基础仓库必须存在、`base_branch` 必须存在；创建新 worktree 时使用记录的 base SHA。
- 如果 worktree 或分支已存在但路径/branch/task_id 不一致，必须拒绝，不能静默覆盖。
- `paths_overlap` 对目录前缀和精确文件进行确定性判断；目录 `a/` 与其中文件重叠，不同精确文件不重叠。
- 并发计数以未取消且未完成的 delivery 为准；员工 SUCCEEDED 但未验收的交付仍占用配额，避免待审 worktree 无限增长。
- PID 存活检查沿用现有实现；超时状态必须持久化且不再被 `refresh_status` 覆盖成 FAILED。
- 日志和状态继续写入 `.agent-bridge/jobs/<job-id>/`，任务数据和 delivery 数据均已被 `.gitignore` 忽略。

## 测试要求

使用临时 Git 仓库、临时 `AGENT_BRIDGE_HOME`、临时 `AGENT_BRIDGE_WORKTREE_ROOT` 和 fake Claude。至少覆盖：

1. 合法 TOML 契约解析；缺字段、非法 role、非正 timeout 被拒绝。
2. 第一次 dispatch 创建 `task/<TASK-ID>` 和 worktree；同交付第二角色复用同一 worktree。
3. 第三个活动交付被并发上限拒绝。
4. 两个活动交付 allowed_paths 重叠被拒绝，不重叠允许。
5. job 状态包含 role、delivery_id、base_sha、worktree、branch；`SUCCEEDED` 后 delivery 仍占用配额。
6. fake Claude 超过 `timeout_seconds` 时变为 `TIMED_OUT`，进程被终止。
7. 现有 `test_submit_then_run_job_updates_status` 和 MCP 原有测试继续通过。

## 禁止事项

- 不修改后端、前端、workflow、SPEC、交付制度文档或已有历史任务包。
- 不实现审批、PR、GitHub API 或发布逻辑。
- 不删除现有 public API，不改变现有状态字符串语义。
- 不引入 `main` 直接写操作或绕过 worktree 的分派路径。

## 验证

实际执行 metadata 中的三条命令。允许在测试中创建临时 Git 仓库和本地 bare remote。失败时提供完整失败摘要。

## 报告

用中文报告：修改文件、新增 CLI/API、状态模型、测试结果、未解决问题和风险。不要声称 commit/push 已完成。
