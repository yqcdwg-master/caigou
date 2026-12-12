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

状态机：`QUEUED → RUNNING → SUCCEEDED | FAILED | CANCELLED`。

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

- 默认在仓库内运行，不自动 `git commit`/`git push`。
- 当前仓库尚未初始化 Git，任务串行执行，避免并发写冲突。
- 不要给员工任务开放生产密钥、生产数据库或 `rm -rf` 等破坏性命令。
- 任务包和日志可能包含业务信息，`.agent-bridge/` 已加入 `.gitignore`。
