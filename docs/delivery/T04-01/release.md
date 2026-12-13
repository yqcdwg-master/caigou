# T04-01 附件上传核心 发布准备

| 项目 | 内容 |
| --- | --- |
| 任务号 | T04-01 |
| Revision | 1 |
| 阶段 | 发布准备（release） |
| 角色 | QA |
| 发布模式 | dry-run |
| 日期 | 2026-12-13 |

> 本文只描述发布 dry-run、迁移演练、回滚和监控项，不代表已执行真实生产部署。

## 1. 发布范围

- 后端 `doc` schema 迁移 `20261213_0004`。
- 附件上传意图、完成确认、元数据查询 API。
- S3/MinIO 配置与本地 compose 服务。
- 权限 `attachment:create`、`attachment:read` 及角色授权。
- 前端无代码变更。

## 2. 发布前检查清单

| 项 | 状态 | 说明 |
| --- | --- | --- |
| 需求确认 | 已批准 | `requirements.md` 绑定用户 `确认需求` |
| 技术方案确认 | 已批准 | `design.md` 绑定用户 `确认技术方案` |
| 代码审查 | PASS | `code-review.md` |
| 后端测试 | PASS | 237 passed |
| 前端测试/构建 | PASS | 156 tests、build 成功 |
| 迁移升级/回退 | PASS | 自动化测试 |
| 对象存储配置 | 待生产确认 | 生产必须配置真实 S3、KMS 和 `FILE_SCANNER=external` |
| 杀毒引擎 | 待接入 | 生产禁止 `structural` |
| CSRF/访问控制 | PASS | Bearer + 权限 + 组织范围 |

## 3. dry-run 步骤

```bash
# 1. 构建与静态检查
cd backend
uv sync --frozen
uv run ruff check .
uv run mypy src

# 2. 迁移演练（独立测试库）
export CAIGOU_TEST_DATABASE_URL=postgresql+asyncpg://caigou:caigou@localhost:5432/caigou_test
uv run alembic upgrade head
uv run alembic downgrade -1
uv run alembic upgrade head

# 3. 后端测试
uv run pytest -o addopts="" -q

# 4. 前端回归
cd ../frontend
pnpm lint
pnpm typecheck
pnpm test
pnpm build
```

预期：全部通过；迁移 revision 到 `20261213_0004`。

## 4. 部署顺序

1. 在目标环境配置 `CAIGOU_S3_*`、`CAIGOU_FILE_SCANNER=external` 和扫描引擎。
2. 执行 `alembic upgrade head`。
3. 启动后端；确认启动未因附件配置守卫失败。
4. 执行 `bootstrap_iam` 以写入新增权限和角色授权（幂等）。
5. 冒烟：创建上传意图 → 直传 → 完成确认 → 查询元数据。
6. 前端无需发布变更。

## 5. 回滚方案

- 应用回滚：回退到上一版本镜像；旧版本不识别 `doc` API，但不影响既有 IAM/基础数据。
- 数据库回滚：`alembic downgrade 20261212_0003` 删除 `doc` 表和 schema。
- 对象存储：已上传对象保留，不做物理删除；由后续清理任务处理。
- 权限回滚：`bootstrap_iam` 只追加不删除；如需移除角色授权，需单独数据修复脚本并审计。

## 6. 监控与告警

- 附件上传意图创建量、完成成功率、`REJECTED`/`INFECTED` 比例。
- 对象存储 HEAD/GET 错误率、预签名失败率。
- `503 STORAGE_UNAVAILABLE` 比例。
- 审计写入失败 `SECURITY_AUDIT_WRITE_FAILED`。
- 数据库 `doc.attachment` 长时间 `PENDING` 数量。

## 7. 已知限制与后续

- 未做真实 MinIO 网络冒烟（本地镜像源不可用）；上线前必须在目标环境补做。
- 生产杀毒引擎、KMS、对象版本化未接入。
- 下载授权、业务绑定、撤销和审计查询由 T04-02/T04-03/T04-04 继续交付。
- 本轮不触发真实生产部署；需要用户明确授权后另开发布任务。
