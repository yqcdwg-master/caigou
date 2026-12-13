# 任务契约：T04-03 审计查询与导出

<!--
task_id = "T04-03"
title = "审计查询与导出"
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
  "docs/delivery/T04-03/",
  "docs/tasks/T04-03-audit-query-and-export.md",
  "backend/migrations/versions/",
  "backend/src/caigou/platform/audit/",
  "backend/src/caigou/api/audit_events.py",
  "backend/src/caigou/api/router.py",
  "backend/src/caigou/core/config.py",
  "backend/tests/",
  "backend/README.md",
  "backend/.env.example",
  "README.md",
]
forbidden_paths = [
  "docs/delivery/T04-03/manifest.toml",
  "docs/delivery/T04-03/approvals.toml",
  "docs/delivery/T04-01/",
  "docs/delivery/T04-02/",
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
depends_on = ["T04-02"]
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
  "Bash(git push -u origin task/T04-03)",
  "Bash(gh pr create:*)",
  "Bash(gh pr view:*)",
]
timeout_seconds = 3600
verification = [
  "cd backend && uv run ruff check .",
  "cd backend && uv run mypy src",
  "cd backend && uv run pytest tests/unit/test_audit_query.py tests/api/test_audit_events.py",
]
-->

## 背景

T04-01/T04-02 已把附件上传、绑定、下载、撤销和拒绝写入 `audit.audit_event`。本任务交付审计查询与有界 CSV 导出 API，供审计角色按单据、操作人、动作和时间追溯；审计页面由 T04-04 实现，通用异步导出由 SPEC-17 实现。

## 目标

- 新增 `platform/audit/` 仓储和服务：过滤、时间倒序、游标分页。
- 新增 `GET /api/v1/audit-events` 与 `GET /api/v1/audit-events/export`。
- 注册 `audit:read`、`audit:export`，仅授予 AUDITOR。
- 新增审计查询索引迁移；不改写历史事件。
- 导出为有界同步 CSV，超限返回 `EXPORT_TOO_LARGE`，导出成功写 `audit.exported`。
- 覆盖过滤、分页、权限负例、CSV 内容和导出留痕测试。

## 必读

- `docs/specs/SPEC-04-attachments-and-audit/spec.md`
- `docs/specs/SPEC-04-attachments-and-audit/tasks.md`
- `docs/delivery/T04-03/requirements.md`
- `docs/delivery/T04-01/design.md`、`T04-02/design.md`
- `docs/development/MANAGER_PLAYBOOK.md`
- `docs/delivery/README.md`
- `docs/06-采购系统MVP技术设计基线.md` §4.6、§7、§11
- 既有实现：`backend/src/caigou/platform/iam/security_audit.py`、`backend/src/caigou/api/iam_users.py`

## 交付物

- 迁移：新增审计查询索引（不改动 `0001`～`0005`）。
- 后端：审计仓储/服务、查询参数校验、游标编码、CSV 序列化、权限注册和导出审计。
- API：`GET /audit-events`、`GET /audit-events/export`。
- 测试：查询/分页/过滤、权限 403、CSV 内容、超限、导出留痕、迁移升级/回退。
- 文档：`implementation.md`、`design.md`、`code-review.md`、`test-report.md`、`release.md`。

## 禁止事项

- 不实现前端审计页面（T04-04）或通用异步导出（SPEC-17）。
- 不修改业务单据、附件上传/下载规则或通知。
- 不修改已应用迁移 `0001`～`0005`。
- 不修改需求范围；发现冲突停止并报告。
- 不推送 `main`，不 force push，不 merge/rebase 已发布分支。
- 不声称未执行的验证通过；不得用空文件冒充完成。

## 验证

```bash
cd backend
uv run ruff check .
uv run mypy src
uv run pytest tests/unit/test_audit_query.py tests/api/test_audit_events.py
```

全量回归和迁移往返在 QA 阶段复跑。

## 报告格式

1. 任务号与 `revision`。
2. 状态：完成 / 阻塞 / 失败。
3. 修改文件清单。
4. 实际执行的验证命令与结果（含失败输出摘要）。
5. 与已批准需求/方案的偏差及原因。
6. 未解决问题与风险。
7. Dev 额外提供：`task/T04-03` 分支、commit SHA、Draft PR 链接。
