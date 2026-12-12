# MGR-05 实现报告

| 项目 | 内容 |
| --- | --- |
| 任务号 | `MGR-05` |
| revision | 2 |
| 角色 | Dev（受开发经理管理） |
| 阶段 | implementation |
| 分支 | `task/MGR-05` |
| 基线 | `main` |

## 1. 修改文件清单

新增：

- `.github/workflows/agent-bridge.yml`
- `.github/workflows/delivery-gate.yml`
- `tools/agent_bridge/gh.py`
- `tools/agent_bridge/delivery_gate.py`
- `tools/agent_bridge/protection.py`
- `tools/agent_bridge/tests/test_delivery_gate.py`

修改：

- `.github/workflows/backend.yml`（job `name` 改为 `backend`）
- `.github/workflows/frontend.yml`（job `name` 改为 `frontend`）
- `tools/agent_bridge/publish.py`（复用 `gh` 网关；`merge-delivery` 调用 gh 前复用本地交付门禁）
- `tools/agent_bridge/diagnostics.py`（doctor 只认精确的 `agent_bridge` 条目）
- `tools/agent_bridge/mcp_server.py`（新增 MCP 工具路由）
- `tools/agent_bridge/bridge.py`（新增三个 CLI 子命令）
- `tools/agent_bridge/delivery_gate.py`（revision 2：release 绑定、manifest 状态与
  quality gates 校验）
- `tools/agent_bridge/tests/test_delivery_gate.py`（revision 2：H1/H2 与元数据非法用例）
- `tools/agent_bridge/tests/test_publish.py`（为合并用例补充契约、必需交付材料与
  passed quality gates，未弱化断言）
- `tools/agent_bridge/README.md`
- `docs/development/MANAGER_PLAYBOOK.md`
- `docs/tasks/MGR-05-ci-delivery-gate-release-dry-run.md`（revision 2）
- `docs/delivery/README.md`（`head_sha` 与 release 审批时序）
- `docs/delivery/MGR-05/implementation.md`（本文件）

未修改：`backend/`、`frontend/`、`docs/specs/`、`manifest.toml`、`approvals.toml`、
`.agent-bridge/`，也未执行任何 Git 写操作或真实 GitHub 操作。

## 2. 新增/变更的 CLI、MCP 与 workflow

### CLI

- `delivery-gate TASK-ID --head-sha SHA [--repo-root PATH] [--json]`
  - CI 只读入口；不依赖 `.agent-bridge/`、不调用 gh、不修改文件。
- `run-release-check TASK-ID [--json]`
  - 经理合并前只读检查：本地交付门禁、PR head/base/状态/Draft、四个必需 checks、
    逐条执行契约 `verification`，输出每步结果。
- `protect-main [--repo-root PATH] [--json]`
  - 通过 `gh api` 配置 `main` 分支保护；失败返回结构化错误。

### MCP

在保留既有工具的基础上新增：

- `delivery_gate`（`task_id`、`head_sha`、可选 `repo_root`）
- `run_release_check`（`task_id`）
- `protect_main`（可选 `repo_root`）

错误仍以 `isError=true` 返回，stdout 只输出 JSON-RPC。

### Workflow

- `backend`：保留原后端作业，仅把 job `name` 改为 `backend`。
- `frontend`：保留原前端作业，仅把 job `name` 改为 `frontend`。
- `agent-bridge`：PR 与 push main 触发，运行 bridge 单测、`compileall` 和 Ruff。
- `delivery-gate`：仅 PR 触发，从 `task/<TASK-ID>` 推导任务号，以
  `pull_request.head.sha` 调用 `delivery-gate --head-sha`。

### revision 2 返工：release 元数据提交时序

revision 1 要求 `release.commit_sha`、`manifest.head_sha` 和 PR head 严格相等。
但真实流程是：`record-approval` 在代码提交 `H1` 上记录审批，随后 `publish-stage`
提交 `approvals.toml`/`manifest.toml` 形成 `H2`，PR head 必然前进一步，导致 CI
误判失败。

revision 2 统一复用 `delivery_docs.release_binding_valid`：

- release 审批绑定 `H1`；`H2` 是审批后唯一允许的元数据提交；
- `delivery-gate` 新增 `manifest:status`、`quality_gate:*`、`release:commit`
  （`commit_sha == manifest.head_sha`）和 `manifest:head`
  （`release_binding_valid(H1, --head-sha)`）检查；
- `manifest:head` 只接受 `H1 == head` 或 `H2^ == H1` 且 `H1..H2` 仅修改
  `docs/delivery/<TASK-ID>/approvals.toml`、`manifest.toml`；代码、测试、报告、
  发布清单变化或非相邻 head 一律失败；
- `delivery-gate` 还要求 manifest `status` 为 `RELEASE_APPROVED`（合并后内部复用
  允许 `MERGED`），`quality_gates.code_review/tests/delivery_gate` 均为 `passed`，
  四个 required checks 精确枚举；
- `.github/workflows/delivery-gate.yml` 的 checkout 改为 `fetch-depth: 0`，
  确保 CI 能读取 `H1 -> H2` 的父子提交，否则浅克隆会使绑定校验失败。

`docs/delivery/README.md`、`tools/agent_bridge/README.md` 和经理手册已同步说明
该时序，明确“只允许一个仅含元数据的提交”，未放宽为任意提交。

## 3. 四个 check 名称与分支保护 payload

必需 check 名称固定为：`backend`、`frontend`、`agent-bridge`、`delivery-gate`。

`protect-main` 的 PUT endpoint：

```text
repos/{owner}/{repo}/branches/main/protection
```

payload 关键字段：

- `required_status_checks.strict = true`
- `required_status_checks.contexts = ["backend", "frontend", "agent-bridge", "delivery-gate"]`
- `enforce_admins = true`
- `required_pull_request_reviews.required_approving_review_count = 0`
  （强制走 PR，但不强制 GitHub 自审；业务审批仍由 `approvals.toml` 承担）
- `allow_force_pushes = false`
- `allow_deletions = false`
- `required_linear_history = true`
- `restrictions = null`

命令支持 `AGENT_BRIDGE_GH_BIN` 注入 fake gh；测试只验证 endpoint 与 payload。

## 4. release dry-run 的安全边界

- `delivery-gate` 与 `run-release-check` 均为只读：不 merge、不部署、不改
  `manifest.toml`/`approvals.toml`/`release.md`。
- `manifest.release_mode` 必须为 `dry-run`，否则门禁失败。
- `run-release-check` 的契约 `verification` 使用 argv + 超时执行，不支持
  `shell=True`；仅解析 `&&` 分段、`cd` 与 `VAR=value` 前缀。
- `merge-delivery` 在调用 gh 前复用本地交付门禁，失败时不会执行 `gh pr merge`。
- 本次实现未访问真实 GitHub、未创建/修改真实 PR、未执行任何部署或迁移。

## 5. 实际验证命令与结果

```bash
cd /Users/apple/.codex/worktrees/MGR-05/caigou \
  && /Users/apple/code/caigou/backend/.venv/bin/python -m pytest tools/agent_bridge/tests -q
```

结果：`73 passed`。包含既有 MGR-02/03/04 测试和新增 `test_delivery_gate.py`。

```bash
cd /Users/apple/.codex/worktrees/MGR-05/caigou \
  && /Users/apple/code/caigou/backend/.venv/bin/python -m compileall -q tools/agent_bridge
```

结果：通过（exit 0）。

```bash
cd /Users/apple/.codex/worktrees/MGR-05/caigou \
  && /Users/apple/code/caigou/backend/.venv/bin/python -m ruff check \
     --config backend/pyproject.toml tools/agent_bridge
```

结果：`All checks passed!`。

新增测试覆盖：

- 四个 check 名称在 workflow 文本中静态可验证；
- `delivery-gate`：正常通过、缺契约、缺产物、release stale、head 不匹配、
  非 dry-run、required checks 配置错误；
- revision 2 新增：
  - `H1` 直接作为 head：通过；
  - `H1` 后紧邻仅修改交付元数据的 `H2`：通过；
  - `H2` 还修改测试报告（代码/测试/报告同理）：`gate:release` 与
    `manifest:head` 均失败；
  - `H1` 与 head 不相邻（多一个元数据提交）：失败；
  - manifest 状态非 `RELEASE_APPROVED`：失败；
  - 合并后 `MERGED` 内部复用：manifest `head_sha` 前移到 `H2`，仍按 `H1 -> H2`
    绑定校验并通过；
  - quality gate 非 `passed`：失败；
  - release 事件 `commit_sha` 与 `manifest.head_sha` 不一致：失败；
  - `merge-delivery` 在 `H1 -> H2` 场景继续到 checks 与 merge；元数据非法时
    在调用 `gh pr merge` 前拒绝；
- `run-release-check`：正常通过、checks 失败、PR Draft、verification 失败，
  且失败时不修改交付文件；
- `merge-delivery` 本地门禁失败时拒绝且不调用 `gh pr merge`；
- `protect-main` endpoint、PUT payload、管理员约束、force push/删除禁止、
  必需 check 名称与失败结构化错误；
- `doctor` 只识别精确 `agent_bridge` 条目、`install-mcp` 既有幂等测试继续通过；
- MCP `tools/list` 包含新增工具。

## 6. 未解决问题、风险与经理需执行的动作

未解决/风险：

- 未在真实 GitHub 上验证四个 check 名称、分支保护和 PR 流程；本报告只代表本地
  测试结果。
- `delivery-gate` 工作流假设所有 PR 都来自 `task/<TASK-ID>` 分支；非任务分支 PR
  会被拒绝，这是制度预期。
- `run-release-check` 执行契约 `verification` 时只支持 `&&`、`cd` 和环境变量前缀；
  含管道或复杂 shell 语法的命令需要改写为约定的简单形式。
- `protect-main` payload 使用 GitHub 官方分支保护 API；若仓库启用了 Rulesets，
  仍需经理确认两套配置不冲突。
- revision 1 记录的“审批提交与 CI 门禁时序风险”已在 revision 2 通过
  `delivery_docs.release_binding_valid` 统一解决：审批绑定 `H1`，只接受紧邻且
  仅含 `approvals.toml`/`manifest.toml` 的 `H2`。该语义未放宽为任意提交。
- 若经理在 `H2` 之后还需要提交任何文件（包括文档、报告或代码），必须重新走
  审查、测试和 `批准上线`，不能复用原审批。

经理需在真实 GitHub 执行（获得授权后）：

1. 运行 `bridge.py protect-main --json` 配置 `main` 分支保护；
2. 确认四个必需 checks 已在仓库中显示为 `backend`、`frontend`、`agent-bridge`、
   `delivery-gate`；
3. 通过 `publish-stage`/`publish-dev-pr` 发布本任务的 commit 和 Draft PR；
4. 合并前运行 `run-release-check MGR-05`，通过后再执行 `merge-delivery`。

本报告不声称真实 CI、分支保护或真实 PR 已验证。
