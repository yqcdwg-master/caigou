# T04-01 附件上传核心 测试报告

| 项目 | 内容 |
| --- | --- |
| 任务号 | T04-01 |
| Revision | 1 |
| 阶段 | 测试（QA） |
| 角色 | QA |
| 结论 | PASS |
| 日期 | 2026-12-13 |
| 代码提交 | `f4fd3c9`（实现与审查修复）；最终文档提交见 PR head |

## 1. 测试结论

附件上传核心满足已确认需求和设计：上传意图、完成确认、文件校验、元数据查询、权限负例和审计均通过自动化验证。未发现阻断缺陷。

## 2. 覆盖的验收标准

| AC | 场景 | 结果 | 证据 |
| --- | --- | --- | --- |
| AC-01 | 创建上传意图并完成确认 | 通过 | `tests/api/test_attachments.py::test_upload_intent_complete_and_metadata` |
| AC-02 | 完成确认成功，元数据完整 | 通过 | 同上；断言 `CLEAN`、SHA-256、大小、文件名 |
| AC-03 | 哈希不匹配被拒绝 | 通过 | `test_hash_mismatch_is_rejected` |
| AC-04 | 非法类型/超限大小被拒绝 | 通过 | `test_type_mismatch_is_rejected`、`test_size_mismatch_is_rejected`、`tests/unit/test_doc_validation.py` |
| AC-05 | 越权读取被拒绝 | 通过 | `test_metadata_hidden_from_other_user`、`test_missing_permission_and_cross_org` |
| AC-06 | 上传过程可追溯 | 通过 | API 测试断言 `upload_intent_created`、`upload_completed`、`upload_denied`、`metadata_denied` |

## 3. 自动化测试

### 3.1 后端

```bash
cd backend
uv run ruff check .
uv run mypy src
CAIGOU_TEST_DATABASE_URL=postgresql+asyncpg://caigou:caigou@localhost:5432/caigou_test uv run pytest -o addopts="" -q
```

结果：

- `ruff check`：All checks passed。
- `mypy src`：Success，56 个源文件无问题。
- `pytest`：`237 passed, 1 warning in 35.35s`。

附件定向测试：

```bash
cd backend
uv run pytest tests/unit/test_doc_storage.py tests/unit/test_doc_validation.py tests/api/test_attachments.py -q
```

结果：21 passed（单元 13 + API 8）。

### 3.2 迁移

`pytest` 包含：

- `tests/integration/test_migrations.py::test_upgrade_downgrade_upgrade_on_empty_database`：空库升级到 head、回退到 base、再升级。
- `tests/integration/test_base_migration.py::test_downgrade_to_0002_then_upgrade_again`：head → `20261212_0002` → head。

结果：通过；`doc` schema 和两张表可正确建立/删除。

### 3.3 前端

```bash
cd frontend
pnpm lint
pnpm typecheck
pnpm test
pnpm build
```

结果：

- lint：通过。
- typecheck：通过。
- test：26 个文件、156 tests 全部通过。
- build：成功（仅既有 chunk 体积警告）。

## 4. CI 状态

- `backend`：通过。
- `frontend`：通过。
- `agent-bridge`：通过。
- `delivery-gate`：预期未就绪失败（材料/审批尚未齐全，非真实失败）。
- 一次 `frontend` 运行在 `BaseDataPage.test.tsx` 上因已知 jsdom 慢交互超时失败；同一提交重跑通过，与本任务代码无关。

## 5. 手工/环境验证

- `docker compose config -q`：通过，MinIO 与初始化服务语法正确。
- MinIO 容器启动冒烟：本机 Docker 镜像源返回“免费节点当前繁忙”，未能拉取镜像；对象存储代码由内存适配器单元测试覆盖，S3 预签名/HEAD 读取未做真实网络冒烟。此风险已记录。

## 6. 缺陷

无阻断缺陷。审查阶段发现并修复：

- 组织越界上传未写安全审计 → 已修复并补测试。
- 生产环境允许结构扫描器 → 已增加启动守卫。

## 7. 残余风险

- 真实 S3/MinIO 网络冒烟未完成（镜像拉取失败）。
- 生产杀毒引擎、KMS、对象版本化未接入。
- `PENDING` 过期附件清理未实现。
- 下载授权、业务绑定、撤销和审计查询在后续任务实现。

## 8. 结论

QA 通过，可进入发布准备。
