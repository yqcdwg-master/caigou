# 任务契约：SPEC-03-01 基础数据与供应商后端实现

你是受开发经理管理的 Dev Claude Code 员工。只在已批准技术方案内实现后端、迁移和测试；不修改需求、设计或其他角色产物。

<!--
task_id = "SPEC-03-01"
title = "基础数据与供应商后端实现"
spec = "SPEC-03-base-data-and-suppliers"
role = "dev"
phase = "implementation"
revision = 3
created_at = "2026-12-12"
updated_at = "2026-12-12"
manager = "codex"
base_branch = "main"
allowed_paths = [
  "docs/delivery/SPEC-03-01/implementation.md",
  "backend/migrations/versions/20261212_0003_base.py",
  "backend/src/caigou/platform/base/",
  "backend/src/caigou/platform/iam/permissions.py",
  "backend/src/caigou/platform/iam/security_audit.py",
  "backend/src/caigou/api/",
  "backend/src/caigou/cli/bootstrap_iam.py",
  "backend/src/caigou/cli/seed_base_data.py",
  "backend/src/caigou/main.py",
  "backend/tests/",
]
forbidden_paths = [
  "frontend/",
  ".github/",
  "docs/tasks/",
  "docs/specs/",
  "docs/development/",
  "docs/delivery/SPEC-03-01/requirements.md",
  "docs/delivery/SPEC-03-01/design.md",
  "docs/delivery/SPEC-03-01/code-review.md",
  "docs/delivery/SPEC-03-01/test-report.md",
  "docs/delivery/SPEC-03-01/release.md",
  "tools/agent_bridge/",
]
depends_on = ["SPEC-02"]
allowed_tools = [
  "Read",
  "Write",
  "Edit",
  "Glob",
  "Grep",
  "Bash(uv run:*)",
  "Bash(uv sync:*)",
  "Bash(docker compose:*)",
  "Bash(git status:*)",
  "Bash(git diff:*)",
  "Bash(rg:*)",
  "Bash(python3:*)",
  "Bash(psql:*)",
]
timeout_seconds = 7200
verification = [
  "cd backend && uv run ruff check .",
  "cd backend && uv run mypy src",
  "cd backend && CAIGOU_TEST_DATABASE_URL=postgresql+asyncpg://caigou:caigou@localhost:5432/caigou_test uv run pytest -q",
]
-->

## 背景

用户已确认需求与技术方案：

- 需求 SHA-256：`3bac93e330f717be2ddce50f983ff43abef2b98772f415b120d4ffcc8cf9120f`
- 设计 SHA-256：`df0051ae32211ce18b91515fd6b41e4853bea471af92062da564b0a2d6a9f947`

本任务实现 SPEC-03 的后端垂直切片：迁移、ORM/值对象、权限注册、种子、供应商导入/查询、基础数据查询维护、手工汇率、审计和完整自动化测试。前端由后续 Dev 任务实现。

## 目标

严格按 `design.md` 实现：

1. `20261212_0003_base.py` 迁移，创建 7 张 `base` 表和约定约束/索引；不修改 `0001`、`0002`。
2. `platform/base` 的模型、值对象、仓储、服务、导入校验、权限和幂等 seed。
3. `GET /api/v1/suppliers`、`GET /api/v1/suppliers/{id}`、`POST /api/v1/suppliers/import`。
4. `/api/v1/base-data/{type}` 的列表、详情、创建、更新、启用/停用。
5. `/api/v1/fx-rates` 的列表、详情、登记。
6. 6 个权限注册、IAM 角色扩展、bootstrap 与现有关键流程兼容。
7. problem+json、ETag/If-Match、组织范围、403/404/409/422/428、审计和敏感信息约束。
8. 单元、API、真实 PostgreSQL 集成/迁移/并发/幂等/回滚测试；更新集成测试常量和 schema 重置。
9. 在 `implementation.md` 记录修改文件、实际验证、偏差和风险。

## 已确认口径

- 供应商全局共享；类别和交付地点按组织范围。
- 基础数据维护仅 `ADMIN`；采购员、采购负责人和审计只读。
- 手工汇率登记由采购员执行，权限为 `fx_rate:register`。
- 汇率依据附件不实现；`attachment_id` 只保留可空列，API 不接受该字段。
- 供应商状态为 `ACTIVE/INACTIVE/BLACKLISTED`；本 Spec 提供 `can_invite()/can_award()`，不实现下游邀请/授标流程。
- 不实现通用幂等表；供应商导入按 `externalId` upsert 安全重试。

## 必读

- `AGENTS.md`
- `docs/specs/SPEC-03-base-data-and-suppliers/spec.md`
- `docs/specs/SPEC-03-base-data-and-suppliers/tasks.md`
- `docs/delivery/SPEC-03-01/requirements.md`
- `docs/delivery/SPEC-03-01/design.md`
- `docs/development/MANAGER_PLAYBOOK.md`
- 现有后端迁移、IAM 权限/审计、API error、session、测试夹具和前端无关代码

## 交付物

- 上述允许路径内的生产代码、迁移、种子和测试。
- `docs/delivery/SPEC-03-01/implementation.md`，至少包含：
  - 修改文件清单；
  - 关键实现和与设计的偏差；
  - 三条 verification 的实际结果；
  - 迁移、bootstrap、seed 双跑和真实 PostgreSQL 结果；
  - 权限/审计/幂等/并发证据；
  - 未解决问题与残余风险。

## 禁止事项

- 不修改需求、设计、任务契约、Spec、workflow、bridge、前端或交付元数据；bridge 会自动维护 `manifest.toml`/`approvals.toml`，不得手工编辑。
- 不修改已应用迁移 `0001`、`0002`；只新增 `20261212_0003_base.py`。
- 不使用浮点处理汇率；不把真实令牌、密码、生产配置或敏感联系人写入仓库/日志。
- 不实现供应商门户、自动同步、附件上传、通用幂等、成本中心/项目、报价导入或下游采购业务。
- 不跳过权限、审计或组织范围；页面隐藏不能替代服务端校验。
- 不声称未执行的测试通过；不得用空测试或空断言冒充完成。
- 不自行 commit/push/merge/force push；由 bridge `publish-stage` 发布。

## 验证

实际执行元数据中的三条命令。真实 PostgreSQL 测试使用本地 `caigou_test` 库，测试夹具会创建/重置该库；禁止把 URL 指向开发库或生产库。失败时附完整摘要。

额外人工自检：

- `alembic upgrade head -> downgrade 20261212_0002 -> upgrade head` 通过；
- `bootstrap_iam` 与 `seed_base_data` 各双跑无重复；
- 供应商导入整批错误零写入；
- 所有 AC-01～AC-09 至少有后端自动化覆盖或明确说明前端待实现部分。

## 报告格式

用中文报告：

1. 任务号与 revision。
2. 状态：完成 / 阻塞 / 失败。
3. 修改文件清单。
4. 数据迁移、API、权限、审计、幂等实现摘要。
5. 实际执行的验证命令、通过数量与失败摘要。
6. 与已批准设计的偏差及原因。
7. 未解决问题与风险。
