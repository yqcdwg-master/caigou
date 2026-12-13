# T04-02 附件绑定与下载授权 实现记录

| 项目 | 内容 |
| --- | --- |
| 任务号 | T04-02 |
| Revision | 1 |
| 阶段 | 实现（implementation） |
| 角色 | Dev |
| 日期 | 2026-12-13 |
| 分支 | `task/T04-02` |

## 1. 实现摘要

- 新增迁移 `20261213_0005_attachment_link`：`doc.attachment_link` 表，`doc.attachment` 增加 `revoked_at`、`revoked_by`、`revoke_reason`。
- 新增业务对象授权策略注册表 `platform/doc/subjects.py`：默认拒绝，业务 Spec 注册 `SubjectAuthorizer`。
- 新增 `attachment:link`、`attachment:download`、`attachment:revoke` 权限与角色授权。
- 新增 API：
  - `POST /api/v1/attachments/{id}/links`：幂等绑定，同业务对象同文件角色冲突拒绝。
  - `GET /api/v1/attachments/{id}/links`：查询关联（默认仅创建人）。
  - `POST /api/v1/attachments/{id}/download-url`：创建人无上下文或业务读者带上下文下载。
  - `POST /api/v1/attachments/{id}/revoke`：管理员撤销，不可变关联拒绝。
- 对象存储适配器新增 `create_download_url`：S3 预签名 GET、`Content-Disposition: attachment`；内存实现用于测试。
- 绑定、拒绝、下载授权/拒绝、撤销写入审计。

## 2. 修改文件

新增：

- `backend/migrations/versions/20261213_0005_attachment_link.py`
- `backend/src/caigou/platform/doc/subjects.py`
- `backend/tests/unit/test_doc_link_policy.py`
- `backend/tests/api/test_attachment_links.py`

修改：

- `backend/src/caigou/platform/doc/models.py`：`AttachmentLink`、撤销字段。
- `backend/src/caigou/platform/doc/values.py`：关联/下载视图与错误类型。
- `backend/src/caigou/platform/doc/repository.py`：关联查询。
- `backend/src/caigou/platform/doc/service.py`：绑定、列表、下载、撤销、不可变校验。
- `backend/src/caigou/platform/doc/storage.py`：下载预签名。
- `backend/src/caigou/platform/doc/permissions.py`：新权限与角色授权。
- `backend/src/caigou/api/attachments.py`：新 API 与错误映射。
- `backend/tests/unit/test_permissions.py`、`test_base_permissions.py`：角色权限期望。
- `backend/tests/integration/test_migrations.py`、`test_base_migration.py`：revision 0005 与关联表。
- `README.md`、`backend/README.md`。

## 3. 与方案的偏差

| 偏差 | 原因 | 影响 |
| --- | --- | --- |
| 业务上下文下载通过遍历附件关联查找，而非单条联合查询 | 关联数量有限，先保持仓储接口简单 | 关联很多时有额外查询；后续可加索引查询 |
| 不可变未提供独立 HTTP 冻结接口 | 由业务 Spec 通过 authorizer 或直接更新关联实现 | 本任务用测试 authorizer 验证；业务接入时注册 |
| 新增错误码 `ATTACHMENT_SUBJECT_FORBIDDEN`、`ATTACHMENT_LINK_NOT_FOUND`、`ATTACHMENT_ROLE_CONFLICT`、`ATTACHMENT_LINK_IMMUTABLE` | 区分业务授权、关联缺失、角色冲突和不可变 | 均为 Spec 允许的特有错误码 |

## 4. 实际验证

```bash
cd backend
uv run ruff check .
uv run mypy src
CAIGOU_TEST_DATABASE_URL=postgresql+asyncpg://caigou:caigou@localhost:5432/caigou_test uv run pytest -o addopts="" -q
```

结果：

- `ruff check`：All checks passed。
- `mypy src`：Success，57 个源文件。
- `pytest`：`248 passed, 1 warning in 43.99s`（含迁移往返、T04-02 单元 3 条、API 8 条）。

定向：

```bash
uv run pytest tests/unit/test_doc_link_policy.py tests/api/test_attachment_links.py -q
```

结果：11 passed。

## 5. 未解决事项与风险

- 真实业务对象授权策略尚未注册；SPEC-06 起需按业务对象类型注册 `SubjectAuthorizer`，否则绑定/带上下文下载默认拒绝。
- 撤销不删除对象存储内容；保留期和清理由后续任务处理。
- 不可变冻结接口由业务 Spec 调用，尚未提供统一 HTTP 入口。
- 前端附件上传/下载组件和审计查询页由 T04-04 交付。
