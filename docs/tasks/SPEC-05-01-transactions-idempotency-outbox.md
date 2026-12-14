# 任务契约：SPEC-05-01 事务、幂等与 Outbox 平台

一次交付 `SPEC-05` 全部子任务：幂等键、乐观锁、行锁、事务内 Outbox 与独立 Worker。

<!--
task_id = "SPEC-05-01"
title = "事务、幂等与 Outbox 平台"
spec = "SPEC-05-transactions-idempotency-outbox"
role = "pm"
phase = "governance"
revision = 1
created_at = "2026-12-14"
updated_at = "2026-12-14"
manager = "codex"
base_branch = "main"
allowed_paths = [
  "docs/specs/SPEC-05-transactions-idempotency-outbox/",
  "docs/specs/SPEC-03-base-data-and-suppliers/spec.md",
  "docs/specs/SPEC-03-base-data-and-suppliers/tasks.md",
  "docs/specs/SPEC-04-attachments-and-audit/spec.md",
  "docs/specs/SPEC-04-attachments-and-audit/tasks.md",
  "docs/tasks/SPEC-05-01-transactions-idempotency-outbox.md",
  "docs/delivery/SPEC-05-01/",
  "backend/src/caigou/",
  "backend/tests/",
  "backend/pyproject.toml",
  "README.md",
]
forbidden_paths = [
  "backend/migrations/versions/",
  "frontend/",
  "docs/01-采购系统MVP需求文档.md",
  "docs/02-采购系统MVP模块清单.md",
  "docs/03-采购系统MVP功能设计.md",
  "docs/05-采购系统MVP业务决策记录.md",
  "docs/06-采购系统MVP技术设计基线.md",
  "docs/development/",
  ".github/",
  "tools/",
  ".agent-bridge/",
]
depends_on = ["SPEC-00", "SPEC-04"]
allowed_tools = [
  "Read",
  "Write",
  "Edit",
  "Glob",
  "Grep",
  "Bash(git status:*)",
  "Bash(git diff:*)",
  "Bash(git log:*)",
  "Bash(uv:*)",
  "Bash(python:*)",
  "Bash(pytest:*)",
  "Bash(ruff:*)",
  "Bash(mypy:*)",
  "Bash(alembic:*)",
  "Bash(pnpm:*)",
  "Bash(shasum:*)",
]
timeout_seconds = 3600
verification = [
  "cd backend && uv run ruff check .",
  "cd backend && uv run mypy src",
  "cd backend && CAIGOU_TEST_DATABASE_URL=postgresql+asyncpg://caigou:caigou@localhost:5432/caigou_test uv run pytest",
  "cd frontend && pnpm lint",
  "cd frontend && pnpm typecheck",
  "cd frontend && pnpm test",
]
-->

## 背景

SPEC-03、SPEC-04 已合入 `main`。`ops.idempotency_key` 与 `ops.outbox_event` 表已由
`20261212_0001_foundation` 建好，但尚无仓储、中间件、Worker 等平台实现。后续 SPEC-06
起的全部关键写命令依赖幂等、乐观锁和事务内事件。

同时，`SPEC-03`、`SPEC-04` 的 `spec.md`/`tasks.md` 状态未随合并更新，本次一并收尾。

## 目标

| 子任务编号 | 目标 | 依赖 | 修改范围 | 验证方式 |
| --- | --- | --- | --- | --- |
| T05-01 | 幂等键解析、仓储与依赖注入 | — | `platform/ops/idempotency/`、`api/idempotency.py` | 单元/集成/API 测试 |
| T05-02 | 幂等状态机、响应快照与过期清理 | T05-01 | 幂等仓储与服务 | 重放、冲突、并发、清理测试 |
| T05-03 | 事务边界、If-Match/ETag 与行锁辅助 | T05-01 | `platform/ops/` 事务与锁辅助 | 428/409、并发累计测试 |
| T05-04 | Outbox 写入、事件信封与处理器注册表 | T05-03 | `platform/ops/outbox/` | 事务回滚/提交测试 |
| T05-05 | Outbox Worker、CLI、退避与优雅停机 | T05-04 | Worker、`cli/outbox_worker.py` | 并发领取、重试、死信、停机 |
| T05-06 | 集成回归、可观测性与验收证据 | T05-01～05 | README、交付证据 | 后端全量、迁移往返、AC 追踪 |

## 必读

- [`docs/specs/SPEC-05-transactions-idempotency-outbox/spec.md`](../specs/SPEC-05-transactions-idempotency-outbox/spec.md)
- [`docs/specs/SPEC-05-transactions-idempotency-outbox/tasks.md`](../specs/SPEC-05-transactions-idempotency-outbox/tasks.md)
- [`docs/06-采购系统MVP技术设计基线.md`](../06-采购系统MVP技术设计基线.md) §6.2、§6.7
- [`backend/migrations/versions/20261212_0001_foundation.py`](../../backend/migrations/versions/20261212_0001_foundation.py)

## 交付物

- 幂等、乐观锁、行锁、Outbox 写入与 Worker 实现及测试。
- 无新迁移（复用 `ops` 表）；如确需迁移，必须先由经理评审并更新契约。
- README Worker 运行说明。
- `docs/delivery/SPEC-05-01/` 全套证据，并在 `SPEC-05/tasks.md` 记录执行进度。

## 禁止事项

- 不实现业务命令、业务页面、通知模板和异步导出。
- 不修改 `frontend/`、`.github/`、`tools/`、`docs/01`～`06` 和已应用的 Alembic 迁移。
- 不推送 `main`，不强推，不新建分支或 PR。
- 不写真实令牌、生产密钥或连接生产数据库。
- 不声称未执行的验证通过；不用空文件冒充完成。

## 验证

```bash
cd backend
uv run ruff check .
uv run mypy src
CAIGOU_TEST_DATABASE_URL=postgresql+asyncpg://caigou:caigou@localhost:5432/caigou_test uv run pytest

cd ../frontend
pnpm lint
pnpm typecheck
pnpm test
```

## 报告格式

1. 交付编号、子任务编号与 `revision`。
2. 状态：完成 / 阻塞 / 失败。
3. 修改文件清单。
4. 实际执行的验证命令与结果（含失败输出摘要）。
5. 与已批准需求/方案的偏差及原因。
6. 未解决问题与风险。
