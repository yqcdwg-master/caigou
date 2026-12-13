# T04-03 审计查询与导出 测试报告

| 项目 | 内容 |
| --- | --- |
| 任务号 | T04-03 |
| Revision | 1 |
| 阶段 | 测试（QA） |
| 角色 | QA |
| 结论 | PASS |
| 日期 | 2026-12-13 |
| 代码提交 | `63439d7`（实现与审查修复） |

## 1. 测试结论

审计查询与导出满足已确认需求，未发现阻断缺陷。

## 2. 验收标准覆盖

| AC | 场景 | 结果 | 证据 |
| --- | --- | --- | --- |
| AC-01 | 组合条件查询 | 通过 | `test_filter_and_order` |
| AC-02 | 游标分页 | 通过 | `test_cursor_pagination_stable` |
| AC-03 | 权限负例 | 通过 | `test_permission_denied` |
| AC-04 | 导出内容与查询一致 | 通过 | `test_export_csv_and_audit_trail` |
| AC-05 | 导出上限 | 通过 | `test_export_too_large` |
| AC-06 | 导出留痕 | 通过 | `test_export_csv_and_audit_trail` 断言 `audit.exported` |

## 3. 自动化测试

```bash
cd backend
uv run ruff check .
uv run mypy src
CAIGOU_TEST_DATABASE_URL=postgresql+asyncpg://caigou:caigou@localhost:5432/caigou_test uv run pytest -o addopts="" -q
```

结果：

- ruff：All checks passed。
- mypy：Success，63 个源文件。
- pytest：`259 passed, 1 warning in 53.14s`。

T04-03 定向：

```bash
uv run pytest tests/unit/test_audit_query.py tests/api/test_audit_events.py -q
```

结果：10 passed。

迁移：

- 空库升级到 `20261213_0006`、回退到 base、再升级通过。
- head → `20261212_0002` → head 通过。

前端回归：

- lint、typecheck、26 文件/156 tests、build 全部通过。

## 4. CI 状态

- backend：通过。
- frontend：通过。
- agent-bridge：通过。
- delivery-gate：预期未就绪失败。

## 5. 残余风险

- 同步导出 10k 行占用请求线程；SPEC-17 改为异步。
- 审计事件无 org_id，暂不支持关联范围过滤。
- CSV 为纯 UTF-8，Excel 需选择编码。
- 前端 jsdom 波动为既有问题。

## 6. 结论

QA 通过，可进入发布准备。
