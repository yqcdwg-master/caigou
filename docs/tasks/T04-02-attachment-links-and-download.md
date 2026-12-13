# 任务契约：T04-02 附件绑定与下载授权

<!--
task_id = "T04-02"
title = "附件绑定与下载授权"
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
  "docs/delivery/T04-02/",
  "docs/tasks/T04-02-attachment-links-and-download.md",
  "backend/migrations/versions/",
  "backend/src/caigou/platform/doc/",
  "backend/src/caigou/api/attachments.py",
  "backend/src/caigou/api/router.py",
  "backend/src/caigou/core/config.py",
  "backend/tests/",
  "backend/README.md",
  "backend/.env.example",
  "README.md",
]
forbidden_paths = [
  "docs/delivery/T04-02/manifest.toml",
  "docs/delivery/T04-02/approvals.toml",
  "docs/delivery/T04-01/",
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
depends_on = ["T04-01"]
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
  "Bash(git push -u origin task/T04-02)",
  "Bash(gh pr create:*)",
  "Bash(gh pr view:*)",
]
timeout_seconds = 3600
verification = [
  "cd backend && uv run ruff check .",
  "cd backend && uv run mypy src",
  "cd backend && uv run pytest tests/unit/test_doc_link_policy.py tests/api/test_attachment_links.py",
]
-->

## 背景

T04-01 已交付附件上传意图、完成确认、元数据查询和 `doc.attachment`/`doc.file_scan`。本任务补齐附件的业务绑定、下载授权、撤销和不可变保护，使后续采购申请、材料、报价、订单和验收 Spec 能安全引用附件。审计查询/导出与前端页面不在本任务。

## 目标

- 新增 `doc.attachment_link` 迁移与 ORM，支持附件绑定业务对象和文件角色。
- 提供绑定、下载地址、撤销 API；绑定幂等，同一角色冲突显式拒绝。
- 提供可注册的业务对象授权策略接口；本任务默认拒绝，测试用替身；无真实业务表依赖。
- 下载前校验用户状态、业务对象读权限、组织范围、附件 `CLEAN` 且未撤销；签发短期 S3 下载地址。
- 支持关联不可变标记；不可变后拒绝撤销、删除和改绑。
- 绑定、下载授权、下载拒绝、撤销写入审计。
- 覆盖单元、API、迁移和权限负例测试。

## 必读

- `docs/specs/SPEC-04-attachments-and-audit/spec.md`
- `docs/specs/SPEC-04-attachments-and-audit/tasks.md`
- `docs/delivery/T04-02/requirements.md`
- `docs/delivery/T04-01/design.md`、`implementation.md`
- `docs/development/MANAGER_PLAYBOOK.md`
- `docs/delivery/README.md`
- `docs/06-采购系统MVP技术设计基线.md` §8、§7
- 既有实现：`backend/src/caigou/platform/doc/`、`backend/src/caigou/api/attachments.py`、`backend/tests/api/test_attachments.py`

## 交付物

- 迁移：新增 `doc.attachment_link`（不改动 `20261213_0004`）。
- 后端：关联模型/仓储/服务、业务对象授权策略接口、下载 URL 签发、撤销、不可变规则、权限注册和审计。
- API：`POST /attachments/{id}/links`、`POST /attachments/{id}/download-url`、`POST /attachments/{id}/revoke`；必要时补充查询关联。
- 测试：授权策略单元测试、绑定/下载/撤销 API 测试、幂等/冲突/不可变/跨组织负例、迁移测试。
- 文档：`implementation.md`、`design.md`、`code-review.md`、`test-report.md`、`release.md`。

## 禁止事项

- 不实现采购申请、材料、报价、订单等业务表或页面。
- 不实现审计查询/导出（T04-03）和前端附件组件（T04-04）。
- 不修改 T04-01 迁移 `20261213_0004` 或已应用迁移。
- 不修改需求范围；发现冲突停止并报告。
- 不推送 `main`，不 force push，不 merge/rebase 已发布分支。
- 不声称未执行的验证通过；不得用空文件冒充完成。

## 验证

```bash
cd backend
uv run ruff check .
uv run mypy src
uv run pytest tests/unit/test_doc_link_policy.py tests/api/test_attachment_links.py
```

真实数据库迁移与全量回归在 QA 阶段复跑。

## 报告格式

1. 任务号与 `revision`。
2. 状态：完成 / 阻塞 / 失败。
3. 修改文件清单。
4. 实际执行的验证命令与结果（含失败输出摘要）。
5. 与已批准需求/方案的偏差及原因。
6. 未解决问题与风险。
7. Dev 额外提供：`task/T04-02` 分支、commit SHA、Draft PR 链接。
