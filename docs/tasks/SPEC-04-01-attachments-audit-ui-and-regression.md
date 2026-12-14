# 任务契约：SPEC-04-01 附件组件、审计页面与集成验收

<!--
task_id = "SPEC-04-01"
title = "附件组件、审计页面与集成验收"
spec = "SPEC-04-attachments-and-audit"
role = "qa"
phase = "qa"
revision = 1
created_at = "2026-12-13"
updated_at = "2026-12-14"
manager = "codex"
base_branch = "main"
allowed_paths = [
  "docs/delivery/SPEC-04-01/test-report.md",
  "docs/delivery/SPEC-04-01/release.md",
  "docs/specs/SPEC-04-attachments-and-audit/tasks.md",
  "backend/tests/api/test_spec04_workflow.py",
  "backend/tests/api/test_spec04_minio_smoke.py",
  "frontend/src/app/navigation.test.ts",
  "frontend/src/app/pages/AuditEventsPage.test.tsx",
  "frontend/src/shared/api/attachments.test.ts",
  "frontend/src/shared/api/auditEvents.test.ts",
  "frontend/src/shared/api/client.test.ts",
  "frontend/src/shared/permissions/allowedActions.test.ts",
  "frontend/src/shared/ui/AttachmentList.test.tsx",
  "frontend/src/shared/ui/AttachmentUploader.test.tsx",
]
forbidden_paths = [
  "backend/src/",
  "backend/migrations/",
  "frontend/src/app/navigation.tsx",
  "frontend/src/app/router.tsx",
  "frontend/src/app/pages/AuditEventsPage.tsx",
  "frontend/src/shared/api/attachments.ts",
  "frontend/src/shared/api/auditEvents.ts",
  "frontend/src/shared/api/client.ts",
  "frontend/src/shared/ui/AttachmentList.tsx",
  "frontend/src/shared/ui/AttachmentUploader.tsx",
  "frontend/package.json",
  "frontend/pnpm-lock.yaml",
  "docs/delivery/SPEC-04-01/manifest.toml",
  "docs/delivery/SPEC-04-01/approvals.toml",
  "docs/delivery/SPEC-04-01/requirements.md",
  "docs/delivery/SPEC-04-01/design.md",
  "docs/delivery/SPEC-04-01/implementation.md",
  "docs/delivery/SPEC-04-01/code-review.md",
  "docs/tasks/",
  "docs/development/",
  ".github/",
  "tools/",
  ".agent-bridge/",
]
depends_on = ["T04-01", "T04-02", "T04-03", "T04-04"]
allowed_tools = [
  "Read",
  "Write",
  "Edit",
  "Glob",
  "Grep",
  "Bash(git status:*)",
  "Bash(git diff:*)",
  "Bash(git log:*)",
  "Bash(git show:*)",
  "Bash(rg:*)",
  "Bash(python3:*)",
  "Bash(node:*)",
  "Bash(pnpm:*)",
  "Bash(uv run:*)",
  "Bash(curl:*)",
]
timeout_seconds = 3600
verification = [
  "cd backend && uv run ruff check .",
  "cd backend && uv run mypy src",
  "cd backend && uv run pytest tests/api/test_attachments.py tests/api/test_attachment_links.py tests/api/test_audit_events.py tests/api/test_spec04_workflow.py",
  "cd backend && CAIGOU_TEST_DATABASE_URL=postgresql+asyncpg://caigou:caigou@localhost:5432/caigou_test uv run pytest",
  "cd frontend && pnpm lint",
  "cd frontend && pnpm typecheck",
  "cd frontend && pnpm test",
  "cd frontend && pnpm build",
  "test -s docs/delivery/SPEC-04-01/test-report.md",
  "test -s docs/delivery/SPEC-04-01/release.md",
]
-->

## 背景

T04-01～03 已通过 #9、#10、#11 合入 main。以 1187b87924f1d3465539e32362c8273f31f5b645 为基线，
在 task/SPEC-04-01 上补齐用户操作和集成证据。复用一个 Draft PR，全部通过后一次合并。

## 目标

T04-04 包含两项可独立验收的能力，T04-05 跨三个子系统，按经理手册 §3.1 细分。
每项各预计 1 人日。下列步骤共用主契约，文件数含测试，阶段材料统一管理。

| 子任务 | 范围和交付结果 | 依赖 | 预计文件数 | 验证方式 |
| --- | --- | --- | --- | --- |
| T04-04a | 可复用附件上传、列表、下载与对应前端调用 | T04-01、02 | 8 | 上传状态、错误、权限与下载测试 |
| T04-04b | 审计导航、查询、分页、CSV 导出与对应前端调用 | T04-03 | 9 | 筛选、翻页、导出、403 与入口权限测试 |
| T04-05a | 端到端 API 流程及权限负例、审计追踪 | T04-01～03、T04-04 | 4 | 逐项追踪 Spec AC-01～07 |
| T04-05b | 真实环境演练、README、Spec 与验收归档 | T04-05a | 6 | 全量回归、迁移、MinIO 冒烟、手工验收 |

## 必读

- docs/specs/SPEC-04-attachments-and-audit/ 下的 spec.md、tasks.md
- AGENTS.md、docs/development/MANAGER_PLAYBOOK.md、docs/delivery/README.md
- docs/delivery/T04-01～T04-03 的已批准材料与测试报告、README.md、现有附件和审计实现

## 交付物

QA 只提交 `test-report.md`、`release.md`，并在实际测试完成后更新 SPEC-04
`tasks.md` 的 T04-05 状态与证据。现有需求、设计、实现、代码审查、审批、契约和产品代码
均为只读输入。若测试需要调整既有验收用例，只能在允许的测试文件内修改并重新运行受影响回归。

## 禁止事项

仅可写当前角色的 allowed_paths，forbidden_paths 优先。不得改历史交付、已应用迁移、流程或业务边界。
不得新建第二个 PR、直接推送 main、强推、代签审批或操作生产环境。不得记录密钥、签名链接或真实业务资料。
页面权限只认 /me.allowedActions，浏览器令牌仅用 sessionStorage。不得以模拟结果替代真实冒烟。

## 验证

QA 按 `verification` 顺序执行静态检查、定向测试和全量门禁，并独立核对精确 head。
数据库地址仅对应 README 的本地专用测试库。QA 另需显式执行真实 MinIO 冒烟，记录
PostgreSQL 升级、回退、再升级和对象清理结果，附手工验收步骤及脱敏样例。任何失败、跳过
或环境缺口均须单列，未解决不得给出 PASS 或申请上线。

## 报告格式

按交付编号、子任务、revision 列状态、文件清单、提交、实际命令与结果、偏差、风险及阻塞。
QA 在 `test-report.md` 映射 AC-01～AC-10、缺陷与残余风险，在 `release.md` 给出发布前
检查、发布 dry-run、回滚、监控和 go/no-go 建议。两份报告均不得宣称已获上线批准或已执行
真实生产发布。
