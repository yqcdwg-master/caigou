# 任务契约：T04-01 附件上传核心

<!--
task_id = "T04-01"
title = "附件上传核心"
spec = "SPEC-04-attachments-and-audit"
role = "dev"
phase = "implementation"
revision = 1
created_at = "2026-12-13"
updated_at = "2026-12-13"
manager = "codex"
base_branch = "main"
allowed_paths = [
  "docs/specs/SPEC-04-attachments-and-audit/",
  "docs/delivery/T04-01/",
  "docs/tasks/T04-01-attachment-upload-core.md",
  "backend/migrations/versions/",
  "backend/src/caigou/platform/doc/",
  "backend/src/caigou/platform/iam/",
  "backend/src/caigou/api/attachments.py",
  "backend/src/caigou/api/router.py",
  "backend/src/caigou/core/config.py",
  "backend/tests/",
  "backend/README.md",
  "backend/.env.example",
  "backend/pyproject.toml",
  "backend/uv.lock",
  "compose.yaml",
  "infra/minio/",
  "README.md",
]
forbidden_paths = [
  "docs/delivery/T04-01/manifest.toml",
  "docs/delivery/T04-01/approvals.toml",
  "docs/delivery/T04-02/",
  "docs/delivery/T04-03/",
  "docs/delivery/T04-04/",
  "docs/delivery/T04-05/",
  "docs/development/",
  "docs/openapi/",
  "docs/01-采购系统MVP需求文档.md",
  "docs/02-采购系统MVP模块清单.md",
  "docs/03-采购系统MVP功能设计.md",
  "docs/04-采购系统MVP开发任务拆分.md",
  "docs/05-采购系统MVP业务决策记录.md",
  "docs/06-采购系统MVP技术设计基线.md",
  "docs/07-Spec驱动开发任务拆分.md",
  "frontend/",
  ".github/",
  "tools/agent_bridge/",
  "main",
]
depends_on = ["SPEC-03"]
allowed_tools = [
  "Read",
  "Write",
  "Edit",
  "Glob",
  "Grep",
  "Bash(uv run:*)",
  "Bash(pnpm:*)",
  "Bash(git status:*)",
  "Bash(git diff:*)",
  "Bash(git add:*)",
  "Bash(git commit:*)",
  "Bash(git push -u origin task/T04-01)",
  "Bash(gh pr create:*)",
  "Bash(gh pr view:*)",
  "Bash(docker compose:*)",
]
timeout_seconds = 3600
verification = [
  "cd backend && uv run ruff check .",
  "cd backend && uv run mypy src",
  "cd backend && uv run pytest tests/unit/test_doc_storage.py tests/unit/test_doc_validation.py tests/api/test_attachments.py",
]
-->

## 背景

SPEC-02 已完成身份认证与数据范围，SPEC-03 已完成基础数据。SPEC-04 需要为后续采购申请、材料、报价、订单和验收提供安全的附件平台。本任务只做附件上传核心：创建上传意图、直传对象存储、完成确认、服务端校验和元数据查询；下载授权、业务绑定、撤销和审计查询由后续 `T04-02`、`T04-03`、`T04-04` 交付。

## 目标

- 新增 `doc` schema 迁移和附件/扫描 ORM，数据库只保存元数据、对象键和 SHA-256。
- 提供对象存储适配器：S3 兼容实现（本地 MinIO）和测试替身；对象键由服务端生成。
- 提供 `POST /api/v1/attachments/upload-intents`、`POST /api/v1/attachments/{id}/complete`、`GET /api/v1/attachments/{id}`。
- 完成确认校验对象存在、字节数、文件头类型和 SHA-256；非法文件不可进入 `CLEAN`。
- 注册附件权限，上传意图、完成确认、校验结果写入审计。
- 覆盖迁移、对象键、哈希、文件头、权限负例和状态机的自动化测试。

## 必读

- `docs/specs/SPEC-04-attachments-and-audit/spec.md`
- `docs/specs/SPEC-04-attachments-and-audit/tasks.md`
- `docs/delivery/T04-01/requirements.md`
- `docs/development/MANAGER_PLAYBOOK.md`
- `docs/delivery/README.md`
- `docs/06-采购系统MVP技术设计基线.md` §4.6、§8、§6.4、§7
- 既有实现：`backend/src/caigou/platform/base/`、`backend/src/caigou/platform/iam/permissions.py`、`backend/tests/api/conftest.py`

## 交付物

- 迁移：新增 `doc` schema 和 `doc.attachment`、`doc.file_scan`（`attachment_link` 留给 T04-02）。
- 后端：`platform/doc/` 模型、值对象、存储适配器、扫描接口、服务、权限注册；`api/attachments.py`；路由注册；配置项。
- 测试：对象存储适配器、文件头/哈希校验、上传意图/完成确认/元数据 API、权限负例、迁移升级/回退。
- 开发环境：MinIO 容器与 bucket 初始化，`.env.example` 配置。
- `docs/delivery/T04-01/implementation.md`（Dev）、`design.md`（TL）、`code-review.md`（TL）、`test-report.md` 与 `release.md`（QA）。

## 禁止事项

- 不实现下载地址、业务绑定、撤销、不可变规则和审计查询；这些属于后续任务。
- 不修改已应用迁移 `0001`、`0002`、`0003`。
- 不修改 `requirements.md`、`spec.md`、`tasks.md` 的业务范围；发现冲突停止并报告。
- 不写真实凭据、生产对象存储密钥或生产配置。
- 不推送 `main`，不 force push，不 merge/rebase 已发布分支。
- 不声称未执行的验证通过；不得用空文件冒充完成。

## 验证

```bash
cd backend
uv run ruff check .
uv run mypy src
uv run pytest tests/unit/test_doc_storage.py tests/unit/test_doc_validation.py tests/api/test_attachments.py
```

真实数据库迁移与对象存储冒烟由 `T04-05` 覆盖；本任务必须在本地执行定向测试并记录结果。

## 报告格式

1. 任务号与 `revision`。
2. 状态：完成 / 阻塞 / 失败。
3. 修改文件清单。
4. 实际执行的验证命令与结果（含失败输出摘要）。
5. 与已批准需求/方案的偏差及原因。
6. 未解决问题与风险。
7. Dev 额外提供：`task/T04-01` 分支、commit SHA、Draft PR 链接。
