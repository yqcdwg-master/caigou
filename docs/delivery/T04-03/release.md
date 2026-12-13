# T04-03 审计查询与导出 发布准备

| 项目 | 内容 |
| --- | --- |
| 任务号 | T04-03 |
| Revision | 1 |
| 阶段 | 发布准备（release） |
| 角色 | QA |
| 发布模式 | dry-run |
| 日期 | 2026-12-13 |

> 本文只描述 dry-run、迁移演练、回滚和监控项，不代表真实生产部署。

## 1. 发布范围

- 迁移 `20261213_0006_audit_query_indexes`：审计查询索引。
- `GET /api/v1/audit-events`、`GET /api/v1/audit-events/export`。
- `audit:read`、`audit:export` 权限，仅授予 AUDITOR。
- 审计查询/导出配置项。
- 前端无代码变更。

## 2. 发布前检查

| 项 | 状态 |
| --- | --- |
| 需求确认 | 已批准 |
| 技术方案确认 | 已批准 |
| 代码审查 | PASS |
| 后端全量测试 | PASS（259 passed） |
| 前端测试/构建 | PASS（156 tests） |
| 迁移升级/回退 | PASS |
| AUDITOR 角色基线 | 需在目标环境执行 `bootstrap_iam` |

## 3. dry-run 步骤

```bash
cd backend
uv sync --frozen
uv run ruff check .
uv run mypy src
export CAIGOU_TEST_DATABASE_URL=postgresql+asyncpg://caigou:caigou@localhost:5432/caigou_test
uv run alembic upgrade head
uv run alembic downgrade -1
uv run alembic upgrade head
uv run pytest -o addopts="" -q

cd ../frontend
pnpm lint && pnpm typecheck && pnpm test && pnpm build
```

## 4. 部署顺序

1. `alembic upgrade head`（到 `20261213_0006`）。
2. 执行 `bootstrap_iam` 写入 `audit:read`/`audit:export` 授权。
3. 部署后端。
4. 用审计账号冒烟：查询附件审计 → 分页 → 导出 CSV → 再次查询确认 `audit.exported`。

## 5. 回滚方案

- 应用回滚到上一版本；旧版本无审计 API，不影响既有数据。
- 数据库 `alembic downgrade 20261212_0005` 删除新增索引。
- 权限回滚需单独数据修复，不编辑已应用迁移。
- 审计事件不删除、不改写。

## 6. 监控项

- 审计查询 QPS、P95、422/403 比例。
- 导出请求数、导出行数、`EXPORT_TOO_LARGE` 次数。
- 导出耗时与请求线程占用。
- `audit.exported` 写入失败日志。

## 7. 已知限制

- 同步导出上限 10k 行；大数据量需 SPEC-17 异步导出。
- 不支持组织/关联范围过滤。
- 本轮不触发真实生产部署。
