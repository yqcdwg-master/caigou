# T04-02 附件绑定与下载授权 发布准备

| 项目 | 内容 |
| --- | --- |
| 任务号 | T04-02 |
| Revision | 1 |
| 阶段 | 发布准备（release） |
| 角色 | QA |
| 发布模式 | dry-run |
| 日期 | 2026-12-13 |

> 本文只描述 dry-run、迁移演练、回滚和监控项，不代表真实生产部署。

## 1. 发布范围

- 迁移 `20261213_0005_attachment_link`：`doc.attachment_link` 表、`doc.attachment` 撤销字段。
- 绑定、关联查询、短期下载地址、撤销 API。
- `attachment:link`、`attachment:download`、`attachment:revoke` 权限及角色授权。
- 业务对象授权策略注册表和默认拒绝。
- 前端无代码变更。

## 2. 发布前检查

| 项 | 状态 |
| --- | --- |
| 需求确认 | 已批准 |
| 技术方案确认 | 已批准 |
| 代码审查 | PASS |
| 后端全量测试 | PASS（248 passed） |
| 前端测试/构建 | PASS（156 tests） |
| 迁移升级/回退 | PASS |
| 生产对象存储/扫描引擎 | 待目标环境配置 |
| 业务 authorizer 注册 | 待 SPEC-06 起接入 |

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
pnpm lint
pnpm typecheck
pnpm test
pnpm build
```

## 4. 部署顺序

1. 确认目标环境 S3/扫描引擎配置。
2. `alembic upgrade head`（到 `20261213_0005`）。
3. 部署后端；`bootstrap_iam` 幂等写入新增权限。
4. 冒烟：清洗附件 → 绑定测试业务对象 → 获取下载地址 → 撤销 → 再下载返回 409。
5. 业务 Spec 注册真实 `SubjectAuthorizer` 后，绑定/下载才对新业务对象生效。

## 5. 回滚方案

- 应用回滚到上一版本；旧版本不识别新 API，但既有附件数据保留。
- 数据库 `alembic downgrade 20261212_0004` 删除 `attachment_link` 和撤销字段。
- 对象存储对象不删除；已撤销元数据保留。
- 权限回滚需单独数据修复，不通过编辑已应用迁移完成。

## 6. 监控项

- 绑定成功/冲突/拒绝数量。
- 下载授权成功率与 403/404/409 比例。
- 撤销数量与不可变拒绝数量。
- `STORAGE_UNAVAILABLE` 与预签名失败。
- 审计写入失败。

## 7. 已知限制

- 未做真实 MinIO 网络冒烟。
- 业务 authorizer 默认拒绝，业务 Spec 接入前绑定不可用于真实业务。
- 不可变冻结无统一 HTTP 入口。
- 本轮不触发真实生产部署。
