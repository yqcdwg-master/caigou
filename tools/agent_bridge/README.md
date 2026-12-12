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
```

`--repo-root` 省略时使用 bridge 所在仓库根目录。`create-delivery` 与 `dispatch` 都受并发上限和路径重叠规则约束。
`record-approval` 与 `close-delivery` 由经理调用；bridge 不访问网络、不创建 PR、不执行发布。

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

Codex 全局配置 `~/.codex/config.toml` 增加：

```toml
[mcp_servers.agent_bridge]
command = "/Users/apple/code/caigou/backend/.venv/bin/python"
args = ["/Users/apple/code/caigou/tools/agent_bridge/mcp_server.py"]
env = { AGENT_BRIDGE_HOME = "/Users/apple/code/caigou/.agent-bridge" }
```

重启 Codex 后会得到以下工具：

- `submit_task`
- `get_task_status`
- `get_task_result`
- `list_tasks`
- `cancel_task`
- `wait_for_task`（最多等待 60 秒）

MCP 服务使用 stdio，不开放网络端口；任务数据只写入本机 `.agent-bridge/`。

## 经理工作流

1. 写任务包：目标、范围、禁止项、验收命令、交付物、报告格式。
2. `submit` 后记录任务号，立即继续做经理工作。
3. 每隔一段时间 `status` 或 MCP `get_task_status`，查看最近一次工具调用和结果预览。
4. 成功：经理独立检查产物并运行验收命令。
5. 失败：读取 `result`/`claude-stderr.log`，用 `--resume-session-id` 重新指派返工任务。
6. 需要中止：`cancel`，任务状态变为 `CANCELLED`。

## 安全边界

- 默认在交付 worktree 内运行，不自动 `git commit`/`git push`/`merge`。
- 每个交付独占一个 worktree，最多 2 路并发；`allowed_paths` 重叠时拒绝分派。
- 不要给员工任务开放生产密钥、生产数据库或 `rm -rf` 等破坏性命令。
- 任务包和日志可能包含业务信息，`.agent-bridge/` 已加入 `.gitignore`。
