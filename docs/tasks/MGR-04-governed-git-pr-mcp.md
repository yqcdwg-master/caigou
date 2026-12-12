# MGR-04：受控 Git/PR 发布与 MCP 控制面

你是受开发经理管理的 Dev Claude Code 员工。只修改允许路径，不直接执行 Git 写操作、不创建真实 PR。

<!--
task_id = "MGR-04"
title = "受控 Git/PR 发布与 MCP 控制面"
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
  "docs/tasks/MGR-04-governed-git-pr-mcp.md",
]
forbidden_paths = [
  "backend/",
  "frontend/",
  ".github/",
  "docs/development/",
  "docs/delivery/",
  "docs/specs/",
]
depends_on = ["MGR-03"]
allowed_tools = [
  "Read",
  "Write",
  "Edit",
  "Glob",
  "Grep",
  "Bash(git status:*)",
  "Bash(git diff:*)",
  "Bash(python3:*)",
  "Bash(/Users/apple/code/caigou/backend/.venv/bin/python:*)",
  "Bash(rg:*)",
]
timeout_seconds = 3600
verification = [
  "/Users/apple/code/caigou/backend/.venv/bin/python -m pytest tools/agent_bridge/tests -q",
  "/Users/apple/code/caigou/backend/.venv/bin/python -m compileall -q tools/agent_bridge",
  "/Users/apple/code/caigou/backend/.venv/bin/python -m ruff check --config backend/pyproject.toml tools/agent_bridge",
]
-->

## 背景

MGR-02/03 已提供角色 worktree、交付状态和审批。MGR-04 把员工产出交给受控 Git 网关：角色不能直接执行 Git 写操作；bridge 校验路径和分支后，以角色身份提交、推送 `task/<TASK-ID>`，由 Dev 阶段创建 Draft PR。MCP 暴露同一控制面，经理不必依赖终端阻塞。

## 目标

1. 新增 `gitops.py` 受控网关，所有 Git 命令使用 argv 列表、`check=False`、超时和结构化错误；禁止 `main`、force push、merge/rebase、删除分支。
2. `dispatch` 记录每个 job 的 `start_sha`，用于确认员工未自行产生 commit。
3. 新增 `publish-stage TASK-ID --role pm|tl|dev|qa --message MESSAGE [--json]`：
   - 要求该交付无 QUEUED/RUNNING job；
   - 要求当前 worktree 分支为 `task/<TASK-ID>`，HEAD 等于该角色 job 的 `start_sha`；
   - 校验 tracked/untracked/deleted 变更全部在 `allowed_paths`，且不命中 `forbidden_paths`；自动允许本交付 `manifest.toml`/`approvals.toml`；
   - 拒绝 `.env`、密钥、`.agent-bridge/`、`.git/` 和二进制大文件；
   - `git diff --check` 通过后，以角色身份 `git add` + `git commit`（Author/Committer 显示 `Claude Code <role>`），并推送当前功能分支；
   - 记录 role、commit SHA、pushed_at 到交付状态。
4. 新增 `publish-dev-pr TASK-ID --title TITLE --message MESSAGE [--body BODY] [--json]`：
   - 仅接受 role=`dev` 的阶段；
   - 先执行 publish-stage 同等校验，再创建/更新 `gh pr create --draft` 或读取已有 `gh pr view`；
   - 只允许 head=`task/<TASK-ID>`、base=`main`；
   - 把 PR 编号、URL、head SHA 写回 manifest，并提交该 manifest 更新后推送；
   - 不把 PR 标记 Ready，不合并。
5. 新增 `get-task-diff TASK-ID [--stat|--name-only] [--json]`：返回 base SHA 到当前 worktree 的 diff、changed_files、diffstat 和 HEAD。
6. 新增 `merge-delivery TASK-ID --message MESSAGE [--json]`：
   - 要求 release gate approved 且 release commit_sha 等于当前 HEAD/PR head；
   - 要求 PR 不是 draft，required checks 全部 success；
   - 使用 `gh pr merge --squash --delete-branch`，记录 merge commit 和 manifest `MERGED`；
   - 任何检查失败或命令失败都不改变本地 main。
7. 新增 `cleanup-delivery TASK-ID [--force]`：仅 MERGED/CLOSED/CANCELLED 可删除本地 worktree 和本地/远端任务分支；活动中拒绝。
8. 扩展 MCP `TOOLS`：
   - `create_delivery`
   - `dispatch_role_task`
   - `get_delivery_status`
   - `get_task_diff`
   - `record_user_approval`
   - `publish_stage`
   - `publish_dev_pr`
   - `merge_delivery`
   - `cleanup_delivery`
   - `doctor`
   保留现有 6 个工具。MCP 错误继续以 `isError=true` 返回，不写 stdout 非 JSON 内容。
9. 新增 `doctor [--json]`：检查 Git、gh 登录、Claude CLI、Python、`.agent-bridge` 可写、worktree 根和 MCP 注册状态；缺项返回非零但输出结构化结果。
10. 新增 `install-mcp [--json]`：幂等执行 `codex mcp remove agent_bridge`（若存在）后用当前 Python 路径和 `AGENT_BRIDGE_HOME` 执行 `codex mcp add agent_bridge --env ... -- python mcp_server.py`；测试中用 `AGENT_BRIDGE_CODEX_BIN` 和 `AGENT_BRIDGE_GH_BIN` 注入 fake 可执行文件。
11. README 更新真实经理流程与 MCP 工具清单。

## 必读

- `AGENTS.md`
- `docs/development/MANAGER_PLAYBOOK.md`
- `docs/delivery/README.md`
- `tools/agent_bridge/README.md`
- `tools/agent_bridge/{core,delivery,delivery_docs,contract,roles,worktree,mcp_server,bridge}.py`
- `tools/agent_bridge/tests/`

## 安全约束

- Git/gh 调用必须使用 argv 数组，禁止 `shell=True`。
- 提交前必须从 `git status --porcelain -z` 解析所有变更，不能只检查 `git diff` 而漏掉 untracked。
- `allowed_paths`/`forbidden_paths` 语义与 MGR-02/03 一致；forbidden 优先。
- 分支必须以 `task/` 开头且精确等于交付记录；任何 `main` 推送、force-push、merge/rebase/reset/clean 调用都直接拒绝。
- PR 创建/合并只能通过 gh，不得直接调用 GitHub API；不得使用 token 或把 token 写入日志。
- `merge-delivery` 不自动修改 main 工作树；只使用 gh squash merge。
- 测试不得访问真实 GitHub；所有 gh/codex 调用使用 fake 脚本或 monkeypatch。
- 不实现分支保护设置、CI workflow 或 release dry-run（MGR-05）。

## 测试要求

1. publish-stage 只提交允许路径；untracked、deleted、forbidden、`.env`、大文件越界均拒绝。
2. 员工自行产生 commit 时因 HEAD != start_sha 拒绝发布。
3. 分支不是 task/<ID> 或交付 worktree 不一致时拒绝。
4. 提交作者/提交者包含角色标识；推送命令目标只包含当前 task 分支。
5. publish-dev-pr 仅 Dev 可用，创建 Draft PR 后 manifest 记录 PR 数据；已有 PR 更新。
6. merge-delivery 缺 release 审批、commit 不匹配、PR draft、checks 失败均拒绝；成功路径调用 squash merge 并记录。
7. cleanup 活动交付拒绝；终态交付清理 worktree/branch。
8. MCP tools/list 包含全部新工具；关键 MCP 调用可路由到新函数并返回 JSON。
9. doctor 和 install-mcp 使用 fake 可执行文件验证幂等与错误输出。
10. MGR-02/03 全部测试继续通过。

## 验证

实际执行元数据中的三条命令，并提供通过数量与失败摘要。

## 报告

用中文列出修改文件、新增 CLI/MCP/API、Git/PR 安全边界、测试结果、未解决问题和风险。不得声称已访问真实 GitHub 或已部署。
