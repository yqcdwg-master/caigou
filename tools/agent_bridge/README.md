# Claude Code 任务桥

开发经理把任务提交给 Claude Code 员工后立即返回任务号，员工在后台独立运行。经理通过 CLI 或 MCP 查询状态，不需要阻塞等待。

## 结构

```text
manager
  │  submit_task(prompt)
  ▼
agent_bridge ──launch──▶ runner ──▶ claude -p --output-format stream-json
  │                         │
  └── status/result ◀── .agent-bridge/jobs/<job>/status.json + events.jsonl
```

每个任务目录包含：

- `task.md`：完整任务包，保留原始指令。
- `request.json`：执行参数。
- `status.json`：状态机与最终结果。
- `events.jsonl`：Claude Code 流式事件。
- `claude-stderr.log`：Claude Code 错误输出。
- `runner.log`：runner 自身启动错误。

状态机：`QUEUED → RUNNING → SUCCEEDED | FAILED | CANCELLED | TIMED_OUT`。

## 角色、交付与 worktree（MGR-02）

`dispatch` 读取任务契约顶部 HTML 注释中的 TOML 元数据，按 `role` 选择 `pm`、`tl`、`dev`、`qa` 之一的系统提示和工具默认值，并在独立 worktree 中异步执行。

交付状态写入 `.agent-bridge/deliveries/<TASK-ID>/delivery.json`，主要字段：

| 字段 | 说明 |
| --- | --- |
| `task_id` | 任务号，与契约和分支一致。 |
| `role` / `phase` | 最近一次分派的角色与阶段。 |
| `branch` | 固定为 `task/<TASK-ID>`。 |
| `worktree` | 该交付独占的 Git worktree；后续角色复用。 |
| `base_sha` | 首次创建 worktree 时的基线提交。 |
| `job_ids` | 该交付的所有 bridge job，按时间追加。 |
| `status` | `ACTIVE`、`CANCELLED`、`CLOSED`。 |
| `allowed_paths` / `forbidden_paths` | 契约声明的路径边界，用于并发冲突检测。 |

规则：

- worktree 根默认为 `~/.codex/worktrees`，可用 `AGENT_BRIDGE_WORKTREE_ROOT` 覆盖；布局为 `<root>/<TASK-ID>/<repo-name>`。
- 同一交付的后续角色复用已有分支和 worktree；worktree、分支或 `task_id` 与记录不一致时拒绝分派，不静默覆盖。
- 同一交付仍存在 `QUEUED`/`RUNNING` job 时拒接下一角色，必须等当前 job 进入终态，避免两个员工同时写同一 worktree。
- 未被取消/关闭的活动交付最多 2 个；`SUCCEEDED` 但未验收的交付仍占用配额。
- 新分派的 `allowed_paths` 与任一活动交付重叠时拒绝；目录前缀 `a/` 与其下文件重叠，两个不同精确文件不重叠。
- `cancel` 取消 job 时会把对应交付置为 `CANCELLED`，释放并发配额。
- 超过契约 `timeout_seconds` 时终止 Claude 进程组并写入 `TIMED_OUT`；该状态不会被 `refresh_status` 改回 `FAILED`。

## 交付材料、审批与角色门禁（MGR-03）

`create-delivery` 会在任务 worktree 中初始化 `docs/delivery/<TASK-ID>/manifest.toml`
与 `approvals.toml`；角色产物（`requirements.md`、`design.md` 等）仍由员工生成，
bridge 不创建占位文件。`manifest.toml` 记录状态、分支和 `bridge_job_ids`；
`approvals.toml` 是追加式事件日志，历史事件不会被重写。

角色上岗门禁：

| 角色 | 允许条件 |
| --- | --- |
| `pm` | manifest 状态为 `DRAFT` 或 `REWORK` |
| `tl`（design） | `requirements` 审批当前有效且哈希匹配 |
| `dev` | `design` 审批当前有效且哈希匹配 |
| `tl`（review） | `design` 审批当前有效 |
| `qa` | `design` 审批有效，且 `code-review.md` 结论包含 `PASS` |

审批与产物 SHA-256 绑定；`release` gate 额外绑定 worktree HEAD。绑定产物被修改、
哈希不匹配或 HEAD 变化时，该 gate 变为 `stale`，上游失效会级联使下游 `stale`，
对应角色分派被拒绝。`record-approval` 只接受用户原话：`确认需求`、`确认技术方案`、
`批准上线`，不得改写或由员工代填。

## 受控 Git/PR 与 MCP 控制面（MGR-04）

角色员工不能直接执行 Git 写操作。所有提交、推送、PR 和合并都经过 bridge 的
`gitops` 网关：Git/gh 一律使用 argv 数组、`check=False`、超时和结构化错误，
禁止 `main` 推送、force push、merge/rebase/reset/clean 以及删除非任务分支。

`dispatch` 会为每个 job 记录 `start_sha`（上岗时的 worktree HEAD）。发布时若
HEAD 不再等于 `start_sha`（只允许等于 bridge 自己记录的历史发布提交），说明员工
自行 commit，直接拒绝。

### publish-stage

`publish-stage TASK-ID --role pm|tl|dev|qa --message MESSAGE`：

1. 要求该交付没有 `QUEUED`/`RUNNING` job；
2. 要求 worktree 分支精确等于 `task/<TASK-ID>`，HEAD 等于该角色 job 的 `start_sha`；
3. 解析 `git status --porcelain -z`，tracked、untracked、deleted 全部必须在
   契约 `allowed_paths` 内且不命中 `forbidden_paths`（forbidden 优先）；本交付的
   `docs/delivery/<TASK-ID>/manifest.toml`、`approvals.toml` 自动允许；
4. 拒绝 `.env`、密钥文件、`.agent-bridge/`、`.git/`、二进制文件和超过 5 MiB 的文件；
5. `git diff --check` 通过后，以 `Claude Code <role>` 作为 Author/Committer 提交；
6. 只推送当前 `task/<TASK-ID>` 分支，并把 role、commit SHA、`pushed_at` 写入交付状态。

### publish-dev-pr

`publish-dev-pr TASK-ID --title TITLE --message MESSAGE [--body BODY]` 仅接受
`role=dev` 的交付：先执行 publish-stage 同等校验，再用 `gh pr create --draft`
创建（或 `gh pr view` 读取已有）Draft PR，只允许 head=`task/<TASK-ID>`、
base=`main`。PR 编号、URL、head SHA 写回 `manifest.toml` 后提交并推送；
不会把 PR 标记 Ready，也不会合并。

### merge-delivery 与 cleanup-delivery

`merge-delivery TASK-ID --message MESSAGE` 要求：

- `release` gate 为 `approved`，其 `commit_sha` 等于 manifest `head_sha`（代码提交
  `H1`），且 `delivery_docs.release_binding_valid` 接受 `H1` 到当前 HEAD 和 PR head；
  允许 HEAD 为紧邻 `H1`、仅修改 `approvals.toml`/`manifest.toml` 的元数据提交 `H2`；
- PR 不是 Draft，状态为 OPEN；
- manifest 中 `required_checks`（默认 `backend`、`frontend`、`agent-bridge`、
  `delivery-gate`）全部出现且结论为 `SUCCESS`。

通过后执行 `gh pr merge --squash --delete-branch`，记录 merge commit 并把
manifest 置为 `MERGED`。任何检查或命令失败都不会修改本地 `main`。

`cleanup-delivery TASK-ID` 只允许 `MERGED`/`CLOSED`/`CANCELLED` 交付，删除本地
worktree、本地任务分支和远端任务分支；活动交付一律拒绝。

### doctor 与 install-mcp

`doctor` 检查 Git、gh 登录、Claude CLI、Python、`.agent-bridge` 可写、worktree
根可写和 Codex MCP 注册状态，缺项时输出结构化结果并返回非零。MCP 只认精确的
`agent_bridge` 条目，不会因 `agent_bridge_extra` 等其他条目误判为已注册。
`install-mcp` 幂等执行 `codex mcp remove agent_bridge` 后，用当前 Python 解释器、
`AGENT_BRIDGE_HOME` 和本目录的 `mcp_server.py` 重新注册。测试可通过
`AGENT_BRIDGE_CODEX_BIN`、`AGENT_BRIDGE_GH_BIN` 注入 fake 可执行文件。

## CI 四门禁、交付门禁与分支保护（MGR-05）

GitHub Actions 对外暴露的必需检查名固定为：

| 检查名 | 工作流 | 触发 | 内容 |
| --- | --- | --- | --- |
| `backend` | `.github/workflows/backend.yml` | PR、push main | 后端 lint、类型、测试与迁移演练 |
| `frontend` | `.github/workflows/frontend.yml` | PR、push main | 前端 lint、类型、测试与构建 |
| `agent-bridge` | `.github/workflows/agent-bridge.yml` | PR、push main | bridge 单测、compileall、Ruff |
| `delivery-gate` | `.github/workflows/delivery-gate.yml` | PR | 只读校验契约、交付目录、审批哈希和 release commit |

`delivery-gate` 工作流从 PR 分支 `task/<TASK-ID>` 推导任务号，并以
`github.event.pull_request.head.sha` 作为 `--head-sha` 调用 bridge；它不在 push main
时运行，也不依赖本机 `.agent-bridge/`。

### delivery-gate（CI 只读门禁）

`delivery-gate TASK-ID --head-sha SHA [--repo-root PATH] [--json]` 只读取指定
checkout，不调用 gh、不修改文件，逐项校验：

1. `docs/tasks/<TASK-ID>-*.md` 恰好一个，TOML 元数据可解析且 `task_id` 匹配；
2. `manifest.toml`、`approvals.toml` 可解析；
3. manifest 的 `branch=task/<TASK-ID>`、`base_branch=main`、
   `release_mode=dry-run`，`status` 为 `RELEASE_APPROVED`（合并后内部复用允许
   `MERGED`），`quality_gates.code_review/tests/delivery_gate` 均为 `passed`，
   `required_checks` 精确等于四个约定名称；
4. `requirements.md`、`design.md`、`implementation.md`、`code-review.md`、
   `test-report.md`、`release.md`、`approvals.toml` 均存在且非空；
5. `requirements`、`design`、`release` 的最后一个事件为 `approved`，产物
   SHA-256 与当前文件一致；
6. `release` 事件的 `commit_sha` 等于 manifest `head_sha`（代码提交 `H1`）；
7. `manifest.head_sha`（`H1`）通过 `delivery_docs.release_binding_valid` 解析到
   `--head-sha`：允许相等，或 `--head-sha` 为紧邻 `H1`、仅修改
   `approvals.toml`/`manifest.toml` 的元数据提交 `H2`。任何代码、测试、报告、
   发布清单变化，或非相邻 HEAD，仍然失败。

任一失败时输出结构化 `checks`/`errors` 并以非零退出；CI 直接使用退出码。

### run-release-check（经理合并前只读检查）

`run-release-check TASK-ID [--json]` 在本地交付 worktree 上：

1. 复跑 `delivery-gate` 的等价校验（head 取 worktree HEAD）；
2. 通过 gh 读取 PR，确认 head/base、状态 `OPEN`、非 Draft；
3. 确认 `backend`、`frontend`、`agent-bridge`、`delivery-gate` 全部 `SUCCESS`；
4. 逐条执行任务契约的 `verification` 命令（argv、超时、`&&`/`cd`/环境变量前缀），
   记录退出码与输出摘要。

全过程只读：不 merge、不部署、不改 manifest/approvals。`merge-delivery` 在调用
`gh pr merge` 前会复用同一本地门禁，失败时直接拒绝且不会调用 gh merge。

### protect-main（分支保护）

`protect-main [--repo-root PATH] [--json]` 通过 `gh api` 对
`repos/{owner}/{repo}/branches/main/protection` 执行 `PUT`，payload 固定：

- `required_status_checks.strict=true`，contexts 为四个必需检查；
- `required_pull_request_reviews` 存在但审批数为 0：强制走 PR，不强制 GitHub 自审；
- `enforce_admins=true`，`allow_force_pushes=false`、`allow_deletions=false`、
  `required_linear_history=true`。

命令支持 `AGENT_BRIDGE_GH_BIN` 注入 fake gh；测试只验证 endpoint 与 payload，
不访问真实 GitHub。失败时返回结构化错误并以非零退出。

## 交付 CLI

从仓库根目录执行：

```bash
PY=backend/.venv/bin/python

# 只创建交付、分支、worktree 与交付材料，不启动员工
$PY tools/agent_bridge/bridge.py create-delivery \
  --task-file docs/tasks/T02-09-iam-export.md \
  --repo-root .

# 按契约异步分派，立即返回 job 号
$PY tools/agent_bridge/bridge.py dispatch \
  --task-file docs/tasks/T02-09-iam-export.md \
  --repo-root . \
  --max-budget-usd 5

# 查询交付状态（manifest 状态、三个 gate、stale、最后 job、worktree）
$PY tools/agent_bridge/bridge.py delivery-status T02-09 --json

# 用户明确确认后记录审批；statement 必须是用户原话
$PY tools/agent_bridge/bridge.py record-approval T02-09 \
  --gate requirements --statement "确认需求" --json

# 经理关闭交付并释放并发配额（不得有 QUEUED/RUNNING job）
$PY tools/agent_bridge/bridge.py close-delivery T02-09 --reason "交付完成"

# 以角色身份提交并推送 task 分支（路径与 start_sha 校验）
$PY tools/agent_bridge/bridge.py publish-stage T02-09 \
  --role dev --message "feat(iam): implement export" --json

# 仅 Dev：创建/更新 Draft PR，并把 PR 数据写回 manifest
$PY tools/agent_bridge/bridge.py publish-dev-pr T02-09 \
  --title "feat(iam): implement export" \
  --message "feat(iam): implement export" --json

# 查看 base SHA 到当前 worktree 的 diff
$PY tools/agent_bridge/bridge.py get-task-diff T02-09 --stat
$PY tools/agent_bridge/bridge.py get-task-diff T02-09 --name-only --json

# release 审批与 checks 通过后 squash merge（不改本地 main）
$PY tools/agent_bridge/bridge.py merge-delivery T02-09 \
  --message "merge T02-09" --json

# 终态交付清理 worktree 与本地/远端任务分支
$PY tools/agent_bridge/bridge.py cleanup-delivery T02-09

# 环境自检与 MCP 注册
$PY tools/agent_bridge/bridge.py doctor --json
$PY tools/agent_bridge/bridge.py install-mcp --json

# CI 只读交付门禁（workflow 使用；不依赖 .agent-bridge、不调用 gh）
$PY tools/agent_bridge/bridge.py delivery-gate T02-09 \
  --head-sha "$(git rev-parse HEAD)" --json

# 经理合并前只读 release 检查（PR、checks、契约 verification）
$PY tools/agent_bridge/bridge.py run-release-check T02-09 --json

# 配置 main 分支保护（由经理在真实仓库执行）
$PY tools/agent_bridge/bridge.py protect-main --json
```

`--repo-root` 省略时使用 bridge 所在仓库根目录。`create-delivery` 与 `dispatch` 都受并发上限和路径重叠规则约束。
`record-approval`、`publish-*`、`merge-delivery`、`cleanup-delivery` 由经理调用；
PR 和合并只通过 `gh`，不直接调用 GitHub API，也不把令牌写入日志。

## CLI

从仓库根目录执行：

```bash
PY=backend/.venv/bin/python

# 提交后立即返回任务号
$PY tools/agent_bridge/bridge.py submit \
  --title "编写 SPEC-01 前端基础" \
  --prompt-file .agent-bridge/assignments/spec-01.md \
  --max-budget-usd 5

# 查询状态 / 最近进度
$PY tools/agent_bridge/bridge.py status TASK-YYYYMMDD-HHMMSS-abcdef

# 获取完整结果
$PY tools/agent_bridge/bridge.py result TASK-YYYYMMDD-HHMMSS-abcdef

# 最近任务
$PY tools/agent_bridge/bridge.py list

# 取消
$PY tools/agent_bridge/bridge.py cancel TASK-YYYYMMDD-HHMMSS-abcdef

# 有上限地等待，避免无限挂起
$PY tools/agent_bridge/bridge.py wait TASK-YYYYMMDD-HHMMSS-abcdef --timeout 60
```

`submit` 默认只允许 `Read/Write/Edit/Glob/Grep`，适合文档和规格类任务。代码任务应显式传入需要的工具，例如：

```bash
--allowed-tools Read Write Edit Glob Grep 'Bash(uv run:*)' 'Bash(rg:*)'
```

## MCP 注册

推荐使用 `install-mcp` 幂等注册，它会移除旧的 `agent_bridge` 条目后重新加入：

```bash
$PY tools/agent_bridge/bridge.py install-mcp
```

等价于在 Codex 全局配置 `~/.codex/config.toml` 增加：

```toml
[mcp_servers.agent_bridge]
command = "/Users/apple/code/caigou/backend/.venv/bin/python"
args = ["/Users/apple/code/caigou/tools/agent_bridge/mcp_server.py"]
env = { AGENT_BRIDGE_HOME = "/Users/apple/code/caigou/.agent-bridge" }
```

重启 Codex 后会得到以下工具：

- 任务层：`submit_task`、`get_task_status`、`get_task_result`、`list_tasks`、
  `cancel_task`、`wait_for_task`（最多等待 60 秒）
- 交付层：`create_delivery`、`dispatch_role_task`、`get_delivery_status`、
  `get_task_diff`、`record_user_approval`
- 发布层：`publish_stage`、`publish_dev_pr`、`merge_delivery`、`cleanup_delivery`
- 门禁层：`delivery_gate`、`run_release_check`、`protect_main`
- 环境：`doctor`

MCP 服务使用 stdio，不开放网络端口；任务数据只写入本机 `.agent-bridge/`。
工具错误以 `isError=true` 返回，stdout 只输出 JSON-RPC 消息。

## 经理工作流

1. 写任务包：目标、范围、禁止项、验收命令、交付物、报告格式。
2. `dispatch` 或 MCP `dispatch_role_task` 分派角色；记录 job 号并继续其他工作。
3. 用 `delivery-status` / `get_delivery_status` 查看 manifest、gate 和进度。
4. 用户明确审批后，用 `record-approval` / `record_user_approval` 记录原话。
5. 员工完成后，经理独立审查 `get-task-diff`，运行契约中的验收命令。
6. 员工产出通过 `publish-stage` 由 bridge 以角色身份提交、推送；Dev 阶段用
   `publish-dev-pr` 创建 Draft PR。
7. 合并前运行 `run-release-check`：本地交付门禁、PR head、四个必需 checks 和
   契约 verification 全部通过后，用 `merge-delivery` 执行 squash merge（其内部
   再次复用本地门禁）；失败时本地 `main` 不受影响。
8. 交付进入 `MERGED`/`CLOSED`/`CANCELLED` 后，用 `cleanup-delivery` 清理 worktree
   和任务分支。
9. 需要中止：`cancel`，任务状态变为 `CANCELLED`。

## 安全边界

- 员工在交付 worktree 内运行但不能直接执行 Git 写操作；提交、推送和 PR 只能经
  bridge 的 `publish-*` / `merge-delivery`，且分支必须是 `task/<TASK-ID>`。
- 每个交付独占一个 worktree，最多 2 路并发；`allowed_paths` 重叠时拒绝分派。
- 不要给员工任务开放生产密钥、生产数据库或 `rm -rf` 等破坏性命令。
- 任务包和日志可能包含业务信息，`.agent-bridge/` 已加入 `.gitignore`。
