# 任务契约：SPEC-03-01 基础数据乐观锁并发修复

你是受开发经理管理的 Dev Claude Code 员工。本次只修复基础数据编辑/状态动作的并发丢失更新缺陷，并补充真实 PostgreSQL 回归测试；不改变需求、设计或前端。

<!--
task_id = "SPEC-03-01"
title = "基础数据乐观锁并发修复"
spec = "SPEC-03-base-data-and-suppliers"
role = "dev"
phase = "implementation"
revision = 6
created_at = "2026-12-12"
updated_at = "2026-12-12"
manager = "codex"
base_branch = "main"
allowed_paths = [
  "docs/delivery/SPEC-03-01/implementation.md",
  "backend/src/caigou/platform/base/",
  "backend/tests/",
]
forbidden_paths = [
  "frontend/",
  ".github/",
  "docs/tasks/",
  "docs/specs/",
  "docs/development/",
  "backend/migrations/",
  "docs/delivery/SPEC-03-01/requirements.md",
  "docs/delivery/SPEC-03-01/design.md",
  "docs/delivery/SPEC-03-01/code-review.md",
  "docs/delivery/SPEC-03-01/test-report.md",
  "docs/delivery/SPEC-03-01/release.md",
  "docs/delivery/SPEC-03-01/manifest.toml",
  "docs/delivery/SPEC-03-01/approvals.toml",
  "tools/agent_bridge/",
]
depends_on = ["SPEC-02"]
allowed_tools = [
  "Read",
  "Write",
  "Edit",
  "Glob",
  "Grep",
  "Bash(git status:*)",
  "Bash(git diff:*)",
  "Bash(git log:*)",
  "Bash(git show:*)",
  "Bash(rg:*)",
  "Bash(python3:*)",
  "Bash(uv run:*)",
]
timeout_seconds = 5400
verification = [
  "cd backend && uv run ruff check src tests",
  "cd backend && uv run mypy --config-file pyproject.toml src",
  "cd backend && CAIGOU_TEST_DATABASE_URL=postgresql+asyncpg://caigou:caigou@localhost:5432/caigou_test uv run pytest -q",
]
-->

## 背景

TL 首次代码审查给出 `PASS`，但经理独立复核发现基础数据乐观锁存在真实的并发丢失更新，属于 `MAJOR` 正确性缺陷：

- 两个请求同时读取同一资源版本 `1`；
- 两者都通过 `entity.version != expected_version` 检查；
- 两者先后提交，后提交者覆盖先提交者；
- 最终 `version = 2`，而不是“一个成功、一个 409”；
- 409 `VERSION_CONFLICT` 的“不静默覆盖”契约被破坏。

经理已用真实 PostgreSQL 复现：两个独立会话读到版本均为 `1`，先后写入“更新A”“更新B”，最终为“更新B”、版本 `2`。

缺陷位置：

- `backend/src/caigou/platform/base/service.py:633-635`（编辑）
- `backend/src/caigou/platform/base/service.py:693-695`（启用/停用）
- `backend/src/caigou/platform/base/repository.py:376-380`（读取未加锁，也没有条件更新）

## 目标

1. 为 `update_base_data` 和 `change_base_data_status` 实现真正的并发乐观锁：
   - 同一 `expected_version` 的并发写只能有一个成功；
   - 失败方必须返回 409 `VERSION_CONFLICT`，带正确的 `currentVersion` / 当前摘要；
   - 失败方不得写入业务变更审计，不得部分更新。
2. 可选择行锁（`SELECT ... FOR UPDATE` 后再校验版本）或带 `WHERE version = :expected` 的条件更新；必须保证在 PostgreSQL `READ COMMITTED` 下成立。
3. 不得通过串行化全表、进程内锁或牺牲组织范围检查来规避。
4. 保持现有 API 路径、请求/响应字段、错误码、审计动作和前端契约不变。
5. 新增回归测试：
   - 至少覆盖两个独立数据库会话并发编辑同一基础数据，断言一个成功、一个 409、最终版本为 `2` 且内容为成功方的值；
   - 至少覆盖两个独立数据库会话并发执行状态动作（可使用同一 `activate`/`deactivate` 或相反动作），断言只有一个成功、最终版本只增加一次；
   - 测试必须在旧实现上失败、修复后通过，不得使用空断言或只测顺序请求。
6. 在 `implementation.md` 追加 revision 6 小节：根因、修复方式、并发测试证据、实际验证结果、残余风险。

## 必读

- `AGENTS.md`
- `docs/development/MANAGER_PLAYBOOK.md` §5.4、§10、§11
- `docs/delivery/SPEC-03-01/design.md` §5.2（只读，不得修改）
- `docs/delivery/SPEC-03-01/implementation.md`
- `docs/delivery/SPEC-03-01/code-review.md` 第 4、7 节
- `backend/src/caigou/platform/base/service.py`
- `backend/src/caigou/platform/base/repository.py`
- `backend/tests/api/test_base_data.py`
- `backend/tests/integration/` 现有真实 PostgreSQL 测试模式

## 交付物

- 修复后的后端基础数据服务/仓储代码。
- 真实 PostgreSQL 并发回归测试（优先放在 `backend/tests/integration/`）。
- `docs/delivery/SPEC-03-01/implementation.md` 的 revision 6 追加记录。

## 禁止事项

- 不修改需求、设计、前端、迁移、任务契约、Spec、workflow、bridge 或交付元数据。
- 不降低组织范围检查；并发失败方仍必须先通过对象级范围检查。
- 不把 409 改成 500、422 或静默重试覆盖。
- 不删除或弱化既有顺序 428/409 测试。
- 不新增第三方依赖。
- 不执行 commit/push/merge/force push；由经理发布。
- 不声称未执行的测试通过。

## 验证

实际执行元数据中的三条命令。若 worktree 依赖缺失，可使用主仓库已安装依赖的等价 `uv run --directory ... --no-sync`，并在报告中写明；不得修改依赖版本。

额外人工自检：

- 并发编辑只有一个 200，另一个 409；
- 并发状态动作只有一个 200，版本只增加一次；
- 失败方没有业务审计记录；
- 组织越权仍返回 404/403，不因加锁改变；
- `implementation.md` 记录真实命令与结果。

## 报告格式

用中文报告：

1. 任务号与 revision。
2. 状态：完成 / 阻塞 / 失败。
3. 根因与修复方案。
4. 修改文件清单。
5. 并发测试设计与旧实现失败/新实现通过的证据。
6. 实际验证命令与结果。
7. 残余风险。
