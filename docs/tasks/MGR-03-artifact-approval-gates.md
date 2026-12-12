# MGR-03：交付材料、审批哈希与角色门禁

你是受开发经理管理的 Dev Claude Code 员工。只修改允许路径，不执行任何 Git 写操作。

<!--
task_id = "MGR-03"
title = "交付材料、审批哈希与角色门禁"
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
  "docs/tasks/MGR-03-artifact-approval-gates.md",
]
forbidden_paths = [
  "backend/",
  "frontend/",
  ".github/",
  "docs/development/",
  "docs/delivery/",
  "docs/specs/",
]
depends_on = ["MGR-02"]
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

MGR-02 已实现四角色异步分派、交付运行时和 worktree 隔离，但还没有把交付材料写入 `docs/delivery/<TASK-ID>/`，也没有审批、哈希绑定和角色上岗门禁。MGR-03 补齐该控制层，不实现 PR/合并。

## 目标

1. `create-delivery` 在任务 worktree 中初始化 `docs/delivery/<TASK-ID>/manifest.toml`、`approvals.toml` 和缺失的角色产物占位是不允许的；只创建两个经理维护文件，角色产物由员工生成。
2. 新增 manifest 读写与状态更新：
   - 状态至少支持 `DRAFT`、`REQUIREMENTS_APPROVED`、`DESIGN_APPROVED`、`IN_DEVELOPMENT`、`IN_REVIEW`、`IN_QA`、`RELEASE_APPROVED`、`CLOSED`、`REWORK`、`BLOCKED`、`CANCELLED`。
   - 字段与 `docs/delivery/README.md` 示例保持一致，不添加无法验证的部署信息。
3. 新增追加式 `approvals.toml`：
   - gate：`requirements`、`design`、`release`。
   - action：`approved`、`invalidated`、`rejected`。
   - approved 必须记录用户原话、产物相对路径和 SHA-256；release 额外记录 worktree HEAD commit SHA。
   - 不得重写历史事件；追加时保留既有内容。
4. 新增 `record-approval TASK-ID --gate GATE --statement TEXT [--reason TEXT]`：
   - 只接受用户原话：`确认需求`、`确认技术方案`、`批准上线`，分别对应三个 gate。
   - 校验绑定产物存在，计算 SHA-256，写入 approvals.toml；release 校验产物为 `test-report.md` 和 `release.md`。
   - 更新 manifest 状态；不访问网络、不创建 PR。
5. 新增审批有效性与角色上岗门禁：
   - `pm` 可从 DRAFT/REWORK 分派。
   - `tl`（design）仅在 requirements 当前审批有效时允许。
   - `dev` 仅在 design 当前审批有效时允许。
   - `qa` 仅在 design 有效且 `code-review.md` 结论明确包含 `PASS` 时允许。
   - 任一绑定产物被修改、哈希不匹配或 release commit SHA 不匹配时，审批视为 stale，相关下游角色拒绝分派。
6. `dispatch` 在创建 job 前写 manifest：角色、phase、job ID 追加到 `bridge_job_ids`；PM 到 `DRAFT`，TL 到 `DESIGN_APPROVED` 后进入开发，Dev 到 `IN_DEVELOPMENT`，TL review 到 `IN_REVIEW`，QA 到 `IN_QA`。
7. 新增 `close-delivery TASK-ID --reason TEXT`：仅经理可调用，要求当前没有 QUEUED/RUNNING job；把交付置 CLOSED 并释放配额，保留全部材料。
8. `delivery-status` 输出 manifest 状态、当前三个 gate、stale 标记、最后一个 job 和 worktree；JSON 结构必须稳定。
9. 兼容 MGR-02 已有记录：旧 delivery.json 没有 `docs/delivery` 文件时，首次 status/dispatch 可初始化，但不得伪造审批。

## 必读

- `AGENTS.md`
- `docs/delivery/README.md`
- `docs/development/MANAGER_PLAYBOOK.md`
- `docs/tasks/_TEMPLATE.md`
- `tools/agent_bridge/{delivery,contract,roles,core,bridge}.py`
- `tools/agent_bridge/tests/test_delivery.py`

## 实现约束

- 继续使用标准库；TOML 读取用 `tomllib`，写入使用确定性小函数，避免重写复杂 TOML。
- 所有路径必须限制在任务 worktree 的 `docs/delivery/<TASK-ID>/` 和该交付 worktree 内，禁止路径穿越。
- `manifest.toml` 与 `approvals.toml` 只由 bridge/经理写；角色任务不得写这两个文件。
- 审批与产物绑定必须基于 SHA-256，不得只看文件是否存在。
- `release` gate 的 commit SHA 使用 worktree 当前 HEAD；MGR-04 再把 PR head 与它对齐。
- 不实现 GitHub PR、分支保护、发布脚本；不调用 `gh`。
- 错误必须用 `BridgeError` 子类，CLI 返回非零并给出可操作中文信息。
- 保留 MGR-02 的所有 CLI 和状态字段；旧测试继续通过。

## 测试要求

在临时 Git 仓库、临时 bridge home/worktree root 和 fake Claude 下测试：

1. create-delivery 在 worktree 创建 manifest.toml/approvals.toml，初始 gate pending。
2. 未批准 requirements 时 TL dispatch 被拒绝；写入伪造 approved 但哈希不匹配仍被拒绝。
3. 正确 `确认需求` 后 TL 可 dispatch；需求文件变化后审批 stale，TL 再分派被拒绝。
4. `确认技术方案` 后 Dev 可 dispatch；设计变化使审批 stale。
5. QA 在没有 `code-review.md` 或结论非 PASS 时被拒绝，PASS 后允许。
6. `批准上线` 写入 test-report/release 哈希和 commit SHA；任一文件或 HEAD 变化后 stale。
7. close-delivery 结束后释放并发配额；存在活动 job 时拒绝 close。
8. 旧 MGR-02 交付记录可被 status 初始化读取。
9. 所有 MGR-02 测试继续通过。

## 禁止事项

- 不修改 workflow、SPEC、制度文档、交付目录内已有材料或 backend/frontend。
- 不自动批准、不制造用户确认、不跳过 gate。
- 不合并、不推送、不创建 PR、不宣称部署。

## 验证

实际执行元数据中的三条命令，并提供通过数量和失败摘要。

## 报告

用中文列出修改文件、新增 CLI/API、状态与审批模型、测试结果、未解决问题和风险。不要声称 commit/push 已完成。
