# 任务契约：SPEC-04-01 附件组件、审计页面与集成验收

<!--
task_id = "SPEC-04-01"
title = "附件组件、审计页面与集成验收"
spec = "SPEC-04-attachments-and-audit"
role = "dev"
phase = "implementation"
revision = 1
created_at = "2026-12-13"
updated_at = "2026-12-14"
manager = "codex"
base_branch = "main"
allowed_paths = [
  "docs/delivery/SPEC-04-01/implementation.md",
  "docs/specs/SPEC-04-attachments-and-audit/tasks.md",
  "frontend/src/",
  "frontend/README.md",
  "backend/tests/api/test_spec04_workflow.py",
  "backend/tests/api/test_spec04_minio_smoke.py",
  "README.md",
]
forbidden_paths = [
  "docs/delivery/SPEC-04-01/manifest.toml",
  "docs/delivery/SPEC-04-01/approvals.toml",
  "docs/delivery/SPEC-04-01/requirements.md",
  "docs/delivery/SPEC-04-01/design.md",
  "docs/delivery/SPEC-04-01/implementation.md",
  "docs/delivery/SPEC-04-01/code-review.md",
  "docs/delivery/SPEC-04-01/test-report.md",
  "docs/delivery/SPEC-04-01/release.md",
  "docs/tasks/", "docs/development/", ".github/", "tools/",
  "backend/migrations/", ".agent-bridge/",
]
depends_on = ["T04-01", "T04-02", "T04-03"]
allowed_tools = ["Read", "Write", "Edit", "Glob", "Grep", "Bash(git status:*)", "Bash(git diff:*)"]
timeout_seconds = 1800
verification = [
  "cd backend && uv run ruff check .",
  "cd backend && uv run mypy src",
  "cd frontend && pnpm lint",
  "cd frontend && pnpm typecheck",
  "cd backend && uv run pytest tests/api/test_attachments.py tests/api/test_attachment_links.py tests/api/test_audit_events.py",
  "cd frontend && pnpm test Attachment AuditEvents navigation allowedActions",
  "cd backend && CAIGOU_TEST_DATABASE_URL=postgresql+asyncpg://caigou:caigou@localhost:5432/caigou_test uv run pytest",
  "cd frontend && pnpm test",
  "cd frontend && pnpm build",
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

经理维护契约、任务记录、manifest.toml 和 approvals.toml。当前 PM 只提交 requirements.md。
确认需求后 TL 交付 design.md；确认技术方案后 Dev 按步骤提交实现、单测和 implementation.md。
TL 对完整差异出具 code-review.md 并通过后，QA 独立执行回归，提交验收证据、test-report.md 和 release.md。
交接时由经理更新本契约角色、路径和工具，后续阶段不继承写权限。所有阶段材料归入 docs/delivery/SPEC-04-01/。

## 禁止事项

仅可写当前角色的 allowed_paths，forbidden_paths 优先。不得改历史交付、已应用迁移、流程或业务边界。
不得新建第二个 PR、直接推送 main、强推、代签审批或操作生产环境。不得记录密钥、签名链接或真实业务资料。
页面权限只认 /me.allowedActions，浏览器令牌仅用 sessionStorage。不得以模拟结果替代真实冒烟。

## 验证

经理以 bridge 执行器预检 verification，交付前按顺序执行并核实无漏测。PM 阶段核对故事、验收条件、依赖和非目标。
数据库地址仅对应 README 的本地专用测试库。QA 另需记录 PostgreSQL 升级、回退、再升级和 MinIO 实际传输结果，
附手工验收步骤及脱敏样例。任何失败、跳过或环境缺口均须单列，未解决不得申请上线。

## 报告格式

按交付编号、子任务、revision 列状态、文件清单、提交、实际命令与结果、偏差、风险及阻塞。
Dev 逐项给出自测证据，QA 汇总验收覆盖、集成结果、回滚和 dry-run 清单。
