# T04-01 附件上传核心 实现记录

| 项目 | 内容 |
| --- | --- |
| 任务号 | T04-01 |
| Revision | 1 |
| 阶段 | 实现（implementation） |
| 角色 | Dev |
| 日期 | 2026-12-13 |
| 分支 | `task/T04-01` |

## 1. 实现摘要

完成附件上传核心后端闭环：

- 新增 `doc` schema 迁移 `20261213_0004_doc`，创建 `doc.attachment` 和 `doc.file_scan`。
- 新增对象存储协议和 S3/MinIO 实现、测试用内存实现、未配置占位实现。
- 新增 `POST /api/v1/attachments/upload-intents`、`POST /api/v1/attachments/{id}/complete`、`GET /api/v1/attachments/{id}`。
- 完成确认时校验对象存在、大小、文件头、声明 Content-Type 和 SHA-256；通过后进入 `CLEAN`，失败进入 `REJECTED`。
- 注册 `attachment:create`、`attachment:read` 权限并扩展角色授权；管理员不获得附件业务权限。
- 上传意图创建、完成、拒绝和元数据越权写入 `audit.audit_event`。
- `compose.yaml` 增加 MinIO 与 bucket 初始化；`.env.example` 增加对象存储配置。

## 2. 修改文件

新增：

- `backend/migrations/versions/20261213_0004_doc.py`
- `backend/src/caigou/platform/doc/__init__.py`
- `backend/src/caigou/platform/doc/models.py`
- `backend/src/caigou/platform/doc/values.py`
- `backend/src/caigou/platform/doc/validation.py`
- `backend/src/caigou/platform/doc/storage.py`
- `backend/src/caigou/platform/doc/scan.py`
- `backend/src/caigou/platform/doc/permissions.py`
- `backend/src/caigou/platform/doc/repository.py`
- `backend/src/caigou/platform/doc/service.py`
- `backend/src/caigou/api/attachments.py`
- `backend/tests/unit/test_doc_validation.py`
- `backend/tests/unit/test_doc_storage.py`
- `backend/tests/api/test_attachments.py`

修改：

- `backend/src/caigou/core/config.py`：新增 S3、TTL、大小上限和扫描器配置。
- `backend/src/caigou/main.py`：启动时校验附件配置、创建存储/扫描器、导入附件权限。
- `backend/src/caigou/api/router.py`：注册附件路由。
- `backend/pyproject.toml` / `backend/uv.lock`：新增 `boto3`，为 `boto3.*`/`botocore.*` 添加 mypy 忽略缺失导入。
- `backend/tests/conftest.py`：测试库重置加入 `doc` schema。
- `backend/tests/integration/test_migrations.py`：预期 revision 与表清单加入 `doc`。
- `backend/tests/integration/test_base_migration.py`：head revision 更新为 `20261213_0004`。
- `backend/tests/unit/test_permissions.py`、`test_base_permissions.py`：角色权限期望加入附件权限。
- `compose.yaml`、`backend/.env.example`、`README.md`、`backend/README.md`：MinIO 与附件说明。

## 3. 与方案的偏差

| 偏差 | 原因 | 影响 |
| --- | --- | --- |
| 完成确认一次性读取完整对象（仍受 50 MB 上限约束），未实现流式临时文件 | MVP 文件上限固定，先保证哈希与文件头校验正确；避免额外临时文件清理 | 大文件会占用工作线程内存；后续可改流式 |
| 新增错误码 `ATTACHMENT_SIZE_MISMATCH` | 实际大小与声明不一致需要与哈希错误区分 | 已在实现和测试中使用，属于 Spec 允许的特有错误码 |
| `InMemoryObjectStorage` 增加 `last_upload_key` | 测试需要在 API 不暴露对象键的前提下模拟直传 | 仅测试替身使用 |
| 默认 `StructuralFileScanner` 标记 `CLEAN` | 生产杀毒引擎未接入；engine 名称明确为 `structural` | 生产上线前必须接入真实扫描引擎 |
| 本地未配置 S3 时使用 `UnavailableObjectStorage` | 避免破坏既有本地/测试启动 | 附件接口返回 503；配置 MinIO 后正常 |

## 4. 实际验证

```bash
cd backend
uv run ruff check .
uv run mypy src
CAIGOU_TEST_DATABASE_URL=postgresql+asyncpg://caigou:caigou@localhost:5432/caigou_test uv run pytest
```

结果：

- `ruff check`：All checks passed。
- `mypy src`：Success，无问题（56 个源文件）。
- `pytest`：全部通过，无失败（含迁移升级/回退、附件 API 8 条、附件单元测试 13 条）。

定向附件测试：

```bash
cd backend
uv run pytest tests/unit/test_doc_storage.py tests/unit/test_doc_validation.py tests/api/test_attachments.py
```

结果：全部通过。

## 5. 未解决事项与风险

- 生产杀毒引擎、KMS 和对象存储版本化未接入，需在 SPEC-20 前完成。
- `PENDING` 过期附件清理任务未实现。
- 下载授权、业务绑定、撤销和审计查询由 T04-02/T04-03/T04-04 继续实现。
