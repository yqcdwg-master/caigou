# T04-03 审计查询与导出 实现记录

| 项目 | 内容 |
| --- | --- |
| 任务号 | T04-03 |
| Revision | 1 |
| 阶段 | 实现（implementation） |
| 角色 | Dev |
| 日期 | 2026-12-13 |
| 分支 | `task/T04-03` |

## 1. 实现摘要

- 新增迁移 `20261213_0006_audit_query_indexes`：审计时间、动作和时间、业务对象复合索引。
- 新增 `platform/audit/`：游标、仓储、查询/导出服务、权限注册。
- 新增 `GET /api/v1/audit-events`：组合过滤、时间倒序、`(occurred_at,id)` 游标分页。
- 新增 `GET /api/v1/audit-events/export`：有界同步 CSV，超限 422，导出写 `audit.exported`。
- 注册 `audit:read`、`audit:export` 并仅授予 AUDITOR。
- 新增配置 `audit_query_default_limit`、`audit_query_max_limit`、`audit_export_max_rows`。

## 2. 修改文件

新增：

- `backend/migrations/versions/20261213_0006_audit_query_indexes.py`
- `backend/src/caigou/platform/audit/__init__.py`
- `backend/src/caigou/platform/audit/permissions.py`
- `backend/src/caigou/platform/audit/cursor.py`
- `backend/src/caigou/platform/audit/repository.py`
- `backend/src/caigou/platform/audit/service.py`
- `backend/src/caigou/api/audit_events.py`
- `backend/tests/unit/test_audit_query.py`
- `backend/tests/api/test_audit_events.py`

修改：

- `backend/src/caigou/api/router.py`、`main.py`：注册路由与权限。
- `backend/src/caigou/core/config.py`：审计查询/导出配置与启动校验。
- `backend/tests/integration/test_migrations.py`、`test_base_migration.py`：revision 0006。
- `backend/tests/unit/test_permissions.py`、`test_base_permissions.py`：AUDITOR 新增审计权限。
- `README.md`、`backend/README.md`。

## 3. 与方案的偏差

| 偏差 | 原因 | 影响 |
| --- | --- | --- |
| 导出文件不加 UTF-8 BOM | 设计允许可选；保持纯 UTF-8 CSV | Excel 双击可能需手动选择 UTF-8 |
| `EXPORT_TOO_LARGE` 返回 422 而非 409 | 与参数类错误一致 | 与设计一致 |
| 排序使用 `(occurred_at, id)` 行比较 | 同毫秒事件稳定分页 | 无 |

## 4. 实际验证

```bash
cd backend
uv run ruff check .
uv run mypy src
CAIGOU_TEST_DATABASE_URL=postgresql+asyncpg://caigou:caigou@localhost:5432/caigou_test uv run pytest -o addopts="" -q
```

结果：

- ruff：All checks passed。
- mypy：Success，63 个源文件。
- pytest：`258 passed, 1 warning in 45.77s`。

定向：

```bash
uv run pytest tests/unit/test_audit_query.py tests/api/test_audit_events.py -q
```

结果：10 passed。

## 5. 未解决事项与风险

- 同步导出 10k 行会占用请求线程；SPEC-17 改为异步导出和对象存储下载。
- 审计事件无 org_id，暂不支持关联范围过滤；本任务只服务 AUDITOR 全量审计。
- 前端审计页面由 T04-04 交付。
