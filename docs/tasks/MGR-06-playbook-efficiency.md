# MGR-06：经理手册交付效率优化（QA Revision 1）

你是受开发经理管理的 QA Claude Code 员工。本阶段只验证已通过 TL 复审的交付，
产出测试报告与发布清单；不修改实现，不决定上线，不执行真实部署。

<!--
task_id = "MGR-06"
title = "经理手册交付效率优化"
spec = "MGR"
role = "qa"
phase = "qa"
revision = 1
created_at = "2026-12-13"
updated_at = "2026-12-13"
manager = "codex"
base_branch = "main"
allowed_paths = [
  "docs/delivery/MGR-06/test-report.md",
  "docs/delivery/MGR-06/release.md",
]
forbidden_paths = [
  "backend/",
  "frontend/",
  ".github/",
  "tools/agent_bridge/",
  "docs/specs/",
  "docs/tasks/",
  "docs/development/",
  "docs/delivery/MGR-06/requirements.md",
  "docs/delivery/MGR-06/design.md",
  "docs/delivery/MGR-06/implementation.md",
  "docs/delivery/MGR-06/code-review.md",
  "docs/delivery/MGR-06/manifest.toml",
  "docs/delivery/MGR-06/approvals.toml",
  ".agent-bridge/",
]
depends_on = []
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
  "Bash(git rev-parse:*)",
  "Bash(rg:*)",
  "Bash(shasum:*)",
  "Bash(python3:*)",
  "Bash(gh pr view:*)",
  "Bash(gh pr checks:*)",
  "Bash(gh run view:*)",
]
timeout_seconds = 1200
verification = [
  "test -s docs/delivery/MGR-06/test-report.md",
  "test -s docs/delivery/MGR-06/release.md",
  "rg -n '^# ' docs/delivery/MGR-06/test-report.md",
  "rg -n '^# ' docs/delivery/MGR-06/release.md",
  "rg -n '结论：' docs/delivery/MGR-06/test-report.md",
  "rg -n '3102926' docs/delivery/MGR-06/test-report.md",
  "rg -n 'N1' docs/delivery/MGR-06/test-report.md",
  "rg -n 'run-release-check' docs/delivery/MGR-06/test-report.md",
  "rg -n 'dry-run' docs/delivery/MGR-06/release.md",
  "rg -n '回滚' docs/delivery/MGR-06/release.md",
  "python3 -c 'import pathlib,re,sys; files=[pathlib.Path(\"docs/delivery/MGR-06/test-report.md\"),pathlib.Path(\"docs/delivery/MGR-06/release.md\")]; bad=[]\nfor p in files:\n t=p.read_text(encoding=\"utf-8\"); bad += [(str(p),x) for x in re.findall(r\"\\]\\(([^)#]+)(?:#[^)]*)?\\)\",t) if not x.startswith((\"http://\",\"https://\",\"mailto:\")) and not (p.parent/x).resolve().exists()]\nprint(\"broken links:\",bad); sys.exit(1 if bad else 0)'",
  "git diff --check",
  "git diff --stat",
]
-->

## 背景

requirements Revision 2 与 design Revision 3 已获用户确认。Dev Revision 5 已关闭
N1～N4，TL Revision 3 复审结论为 `PASS`。本任务只做 QA 验证和发布准备。

QA 输入代码 head：`3102926`（含 TL PASS 与经理阶段元数据）。若 PR head 因 QA 契约
提交前移，只能在报告中如实记录，不得虚构 CI。

## 目标

1. 核对实际 diff、审批哈希、TL `PASS`、关键文档规则与精确 head 的三项代码 checks。
2. 验证文档可执行性：N1 审批前无 `run-release-check`、N2 Ready 顺序正确、
   N3 预期失败枚举完整、N4 角色边界无歧义。
3. 编写 `test-report.md`：测试范围、命令、结果、证据、缺陷与残余风险。
4. 编写 `release.md`：发布范围、dry-run 步骤、检查清单、回滚方案和上线前待办。
5. 不执行真实部署、真实 `run-release-check`、PR Ready、合并或生产变更。

## 必读

- `AGENTS.md`
- `docs/development/MANAGER_PLAYBOOK.md`
- `docs/delivery/MGR-06/requirements.md`
- `docs/delivery/MGR-06/design.md`
- `docs/delivery/MGR-06/implementation.md`
- `docs/delivery/MGR-06/code-review.md`
- `docs/delivery/MGR-06/approvals.toml`

## 交付物

- `docs/delivery/MGR-06/test-report.md`
- `docs/delivery/MGR-06/release.md`

## 禁止事项

- 不修改 `allowed_paths` 之外的文件。
- 不修改产品代码、手册、需求、设计、实现、审查、审批、任务契约、workflow 或 bridge。
- 不执行 Git 写操作、PR 操作、合并、部署或真实 GitHub 写入。
- 不运行审批前禁止的 `run-release-check`；不声称它已通过。
- 不虚构 CI、生产部署、客户通知或迁移结果。
- 不决定是否上线；只提供 QA 结论和发布建议。

## 验证要求

- 实际读取当前 PR head 的 `backend`、`frontend`、`agent-bridge`、`delivery-gate` 状态。
- 执行文档链接检查、`git diff --check`，并核对关键规则关键词。
- 本任务只改文档，不要求运行前后端产品测试；如未运行需明确说明原因，不得声称已跑。
- `release.md` 必须写明 `release_mode = dry-run`，并明确真实部署不在本任务授权内。

## 报告格式

1. 任务号与 `revision`。
2. QA 结论：`PASS` / `FAIL` / `BLOCKED`。
3. 精确 head、diff 范围与 CI 状态。
4. 测试用例与结果。
5. 缺陷与残余风险。
6. 发布建议、dry-run 边界与回滚方案。
