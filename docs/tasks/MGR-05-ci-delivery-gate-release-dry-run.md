# MGR-05：CI 四门禁、交付门禁与 release dry-run

你是受开发经理管理的 Dev Claude Code 员工。只修改允许路径，不直接执行 Git 写操作，
不访问或修改真实 GitHub 仓库设置，不执行真实部署。

<!--
task_id = "MGR-05"
title = "CI 四门禁、交付门禁与 release dry-run"
spec = "MGR"
role = "dev"
phase = "implementation"
revision = 2
created_at = "2026-12-12"
updated_at = "2026-12-12"
manager = "codex"
base_branch = "main"
allowed_paths = [
  ".github/workflows/",
  "tools/agent_bridge/",
  "docs/development/MANAGER_PLAYBOOK.md",
  "docs/delivery/README.md",
  "docs/tasks/MGR-05-ci-delivery-gate-release-dry-run.md",
  "docs/delivery/MGR-05/implementation.md",
]
forbidden_paths = [
  "backend/",
  "frontend/",
  "docs/specs/",
  "docs/delivery/MGR-05/requirements.md",
  "docs/delivery/MGR-05/design.md",
  "docs/delivery/MGR-05/code-review.md",
  "docs/delivery/MGR-05/test-report.md",
  "docs/delivery/MGR-05/release.md",
  "docs/delivery/MGR-05/manifest.toml",
  "docs/delivery/MGR-05/approvals.toml",
  ".agent-bridge/",
]
depends_on = ["MGR-04"]
allowed_tools = [
  "Read",
  "Write",
  "Edit",
  "Glob",
  "Grep",
  "Bash(git status:*)",
  "Bash(git diff:*)",
  "Bash(git log:*)",
  "Bash(rg:*)",
  "Bash(python3:*)",
  "Bash(/Users/apple/code/caigou/backend/.venv/bin/python:*)",
  "Bash(/Users/apple/code/caigou/backend/.venv/bin/ruff:*)",
]
timeout_seconds = 3600
verification = [
  "cd /Users/apple/.codex/worktrees/MGR-05/caigou && /Users/apple/code/caigou/backend/.venv/bin/python -m pytest tools/agent_bridge/tests -q",
  "cd /Users/apple/.codex/worktrees/MGR-05/caigou && /Users/apple/code/caigou/backend/.venv/bin/python -m compileall -q tools/agent_bridge",
  "cd /Users/apple/.codex/worktrees/MGR-05/caigou && /Users/apple/code/caigou/backend/.venv/bin/python -m ruff check --config backend/pyproject.toml tools/agent_bridge",
]
-->

## 背景

MGR-01～MGR-04 已建立四角色交付制度、worktree/审批状态机、受控 Git/PR 发布和 MCP
控制面。当前仍有三个缺口：

1. GitHub 实际 check 名称仍是 `quality-and-migrations` 与
   `lint-typecheck-test-build`，但交付 manifest 要求 `backend`、`frontend`、
   `agent-bridge`、`delivery-gate` 四个检查。
2. `agent-bridge` 与 `delivery-gate` workflow 尚未落地，release dry-run 和交付
   静态校验没有 CLI/MCP 入口。
3. `main` 尚未启用分支保护；`doctor`/`install-mcp` 需要形成可直接执行的闭环，
   经理手册中“workflow 尚未落地”的过期说明需要更新。

### 返工记录（revision 2）

revision 1 的 release 绑定把 `release.commit_sha`、`manifest.head_sha` 和 PR head
三者要求严格相等，但 `record-approval` 先记录审批（绑定代码提交 `H1`），
`publish-stage` 随后才提交 `approvals.toml`/`manifest.toml` 形成 `H2`。这使真实
流程中 PR head 必然比审批 commit 多一个交付元数据提交，CI 无法通过。

revision 2 统一复用 `delivery_docs.release_binding_valid`：

- release 审批绑定代码提交 `H1`；
- 记录审批后唯一允许的元数据提交形成 `H2`；
- `delivery-gate` 接受 `H1 -> H2`，但任何代码、测试、报告、发布清单变化，
  或与审批提交不相邻的 HEAD，仍然失败；
- 同时校验 manifest `status`、`quality_gates`、release 事件与 `manifest.head_sha`
  的一致性，以及四个必需 check 的精确枚举。

返工额外允许修改 `docs/delivery/README.md`，用于修正 `head_sha` 字段和审批时序说明。

## 目标

1. 统一 GitHub Actions 的 check 显示名称，使分支保护和 `merge-delivery` 能找到：
   - `backend`：保留现有后端作业，只把 job `name` 改为 `backend`。
   - `frontend`：保留现有前端作业，只把 job `name` 改为 `frontend`。
   - `agent-bridge`：新增 workflow，在 PR 和 push main 时运行 agent bridge
     单测、compileall 和 Ruff。
   - `delivery-gate`：新增 PR workflow，校验任务契约、交付目录、审批哈希和
     release commit 绑定。
2. 新增只读交付门禁能力：
   - `delivery-gate TASK-ID --head-sha SHA [--json]`：供 CI 使用。不得依赖
     `.agent-bridge/` 本地状态，不得调用 gh，不得修改文件；校验契约存在、
     manifest 与 approvals 一致、release gate 当前有效且 `commit_sha` 等于传入
     head SHA、必需交付材料存在、`release_mode="dry-run"`。
   - `run-release-check TASK-ID [--json]`：供经理在合并前执行。只读校验本机
     worktree 与 PR 的 release 状态、PR head、必需 checks 和契约 verification
     命令；输出每一步结果，不 merge、不部署、不改 manifest。
   - `merge-delivery` 在调用 gh 前必须复用本地交付门禁，不能只依赖 manifest
     字符串和 GitHub checks。
3. 扩展 MCP，至少新增 `run_release_check`、`delivery_gate` 和
   `protect_main`，保留现有工具；错误继续返回 `isError=true`。
4. 新增 `protect-main [--json]`：通过 `gh api` 严格配置 `main` 分支保护：
   - 必须通过 PR；
   - 必需 checks：`backend`、`frontend`、`agent-bridge`、`delivery-gate`；
   - `strict=true`，分支落后时不允许合并；
   - 禁止 force push、分支删除和线性历史被破坏；
   - 管理员同样受约束；
   - 不强制 GitHub 自审；业务审批仍由 `approvals.toml` 和 PR 记录承担。
   命令必须支持 `AGENT_BRIDGE_GH_BIN` 注入 fake gh；测试只验证 payload 和错误
   路径，不访问真实 GitHub。
5. `install-mcp` 和 `doctor` 形成可验证闭环：安装后 doctor 只检查
   `agent_bridge` 条目，不能因为其他 MCP 条目而误判；缺失时返回非零。
6. 更新 `docs/development/MANAGER_PLAYBOOK.md` 和 agent bridge README，删除
   “workflow 尚未落地”等过期表述，写清 CI、release dry-run、分支保护和经理
   执行顺序。

## 必读

- `AGENTS.md`
- `docs/development/MANAGER_PLAYBOOK.md`
- `docs/delivery/README.md`
- `docs/tasks/_TEMPLATE.md`
- `docs/tasks/MGR-04-governed-git-pr-mcp.md`
- `tools/agent_bridge/{bridge,core,delivery,delivery_docs,gitops,publish,diagnostics,mcp_server}.py`
- `tools/agent_bridge/tests/`
- `.github/workflows/backend.yml`
- `.github/workflows/frontend.yml`

## 交付物

- 更新 `.github/workflows/backend.yml`、`.github/workflows/frontend.yml`。
- 新增 `.github/workflows/agent-bridge.yml`、`.github/workflows/delivery-gate.yml`。
- 在 `tools/agent_bridge/` 内新增/扩展 CLI、MCP 和测试实现。
- 更新 `tools/agent_bridge/README.md` 和经理手册。
- 写 `docs/delivery/MGR-05/implementation.md`，记录修改、测试、风险和未解决项。

## 门禁定义

`delivery-gate` 至少执行以下检查：

- `docs/tasks/<TASK-ID>-*.md` 恰好存在一个，TOML 元数据可解析且 `task_id` 匹配；
- `docs/delivery/<TASK-ID>/manifest.toml` 与 `approvals.toml` 可解析；
- manifest 的 `branch=task/<TASK-ID>`、`base_branch=main`、
  `release_mode=dry-run`，`status` 为 `RELEASE_APPROVED`（已合并后内部复用允许
  `MERGED`），`quality_gates.code_review/tests/delivery_gate` 均为 `passed`，
  且 `required_checks` 精确等于四个约定名称；
- `requirements.md`、`design.md`、`implementation.md`、`code-review.md`、
  `test-report.md`、`release.md`、`approvals.toml` 均存在且非空；
- `approvals.toml` 最后一个 release 事件为 `approved`，产物哈希有效，
  `commit_sha` 等于 manifest `head_sha`（`H1`）；
- `manifest.head_sha`（`H1`）通过 `release_binding_valid` 解析到 `--head-sha`：
  允许相等，或 `--head-sha` 为紧随 `H1`、仅修改
  `docs/delivery/<TASK-ID>/approvals.toml`、`manifest.toml` 的元数据提交 `H2`；
  任何代码、测试、报告、发布清单变化或非相邻 HEAD 仍失败。

`run-release-check` 至少执行以下检查：

- 先运行 `delivery-gate` 的本地等价校验；
- 通过 gh 读取 PR，确认 head/base、非 Draft、状态 OPEN；
- 四个 required checks 全部成功；
- 逐条执行契约 `verification` 命令，记录 exit code 和输出摘要；
- 输出 `ok`、检查明细、`head_sha`、`release_mode`，全过程只读。

## 禁止事项

- 不修改 `allowed_paths` 之外的文件；`forbidden_paths` 优先。
- 不访问真实 GitHub，不运行 `protect-main` 对真实仓库写入，不创建/修改真实 PR。
- 不执行真实部署、迁移、DNS、证书或生产配置变更。
- 不把 token 写入代码、日志、测试夹具或报告。
- 不使用 `shell=True`；外部 gh/codex/verification 调用使用 argv、超时和结构化错误。
- 不删除或弱化现有测试、分支、审批和安全检查来换取通过。
- 不修改 `.agent-bridge/`、`manifest.toml` 或 `approvals.toml`。
- 不自行 commit/push/创建 PR；经理会通过 `publish-stage` 发布。
- 不声称 CI、分支保护或真实 PR 已验证；只能报告本地验证结果。

## 测试要求

1. 四个 check 名称在 workflow 文本中可静态验证。
2. `delivery-gate` 覆盖：正常通过、缺契约、缺产物、release stale、head 不匹配、
   非 dry-run、required checks 配置错误。
3. `run-release-check` 覆盖：正常通过、checks 失败、PR Draft、verification 失败；
   失败时不得修改任何交付文件。
4. `merge-delivery` 遇到本地 delivery gate 失败时必须拒绝，且不得调用 gh merge。
5. `protect-main` fake gh 验证 endpoint、PUT payload、管理员约束、force push/删除
   禁止和必需 check 名称；失败时返回结构化错误。
6. `install-mcp` 幂等；`doctor` 只识别精确的 `agent_bridge` 注册并正确返回非零。
7. MGR-02/03/04 全部测试继续通过，MCP tools/list 包含全部新增工具。

## 验证

实际执行元数据中的三条命令，并附通过数量与失败摘要。

## 报告格式

1. 任务号与 `revision`。
2. 修改文件清单。
3. 新增/变更的 CLI、MCP 和 workflow。
4. 四个 check 名称与分支保护 payload 摘要。
5. release dry-run 的安全边界。
6. 实际验证命令与结果。
7. 未解决问题、风险和需要经理在真实 GitHub 执行的动作。
