# MGR-06：经理手册交付效率优化

你是受开发经理管理的 PM Claude Code 员工。本阶段只产出需求文档，不写技术方案、
不修改产品代码，也不决定是否上线。

<!--
task_id = "MGR-06"
title = "经理手册交付效率优化"
spec = "MGR"
role = "pm"
phase = "requirements"
revision = 1
created_at = "2026-12-13"
updated_at = "2026-12-13"
manager = "codex"
base_branch = "main"
allowed_paths = [
  "docs/delivery/MGR-06/requirements.md",
]
forbidden_paths = [
  "backend/",
  "frontend/",
  ".github/",
  "tools/agent_bridge/",
  "docs/development/",
  "docs/specs/",
  "docs/tasks/",
  "docs/delivery/MGR-06/design.md",
  "docs/delivery/MGR-06/implementation.md",
  "docs/delivery/MGR-06/code-review.md",
  "docs/delivery/MGR-06/test-report.md",
  "docs/delivery/MGR-06/release.md",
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
  "Bash(git show:*)",
  "Bash(rg:*)",
]
timeout_seconds = 1200
verification = [
  "test -s docs/delivery/MGR-06/requirements.md",
  "rg -n '^### AC-0[1-6]' docs/delivery/MGR-06/requirements.md",
  "rg -n '任务切片|CI|审批|证据|bridge|时效' docs/delivery/MGR-06/requirements.md",
]
-->

## 背景

SPEC-03 完整交付使用 13 个 bridge job、约 118 分钟纯执行时间，交付规模约 73 个文件、
13,533 行新增，并经历并发缺陷返工、2 次前端 CI 失败、1 次 release 审批失效和多次
QA 证据补写。当前经理手册需要把复盘结论转成可执行约束，减少后续任务的返工和等待。

## 目标

1. 明确一个 Spec 必须拆成多个可独立验收的 `TASK-ID`，并给出文件数、AC 数和时长上限。
2. 要求在请求审批前完成精确 head 的 CI 和证据检查，避免审批后才发现可修复问题。
3. 规定审批申请包、80% 预算收口、同 revision 续作和失败后的停止条件。
4. 补齐 bridge 命令预检、merge 非零但已成功、远端删除超时和 cleanup 后状态异常的处理。
5. 用 SPEC-03 实测数据记录改进依据，但不虚构真实生产发布。

## 必读

- `AGENTS.md`
- `docs/development/MANAGER_PLAYBOOK.md`
- `docs/delivery/README.md`
- `docs/tasks/README.md`
- `.agent-bridge/deliveries/SPEC-03-01/delivery.json`
- `docs/delivery/SPEC-03-01/test-report.md`

## 交付物

- `docs/delivery/MGR-06/requirements.md`

## 禁止事项

- 不写技术方案、接口设计、测试实现或代码。
- 不修改经理手册、任务契约、其他交付文件或 `manifest.toml`/`approvals.toml`。
- 不决定上线，不执行 Git 写操作或真实 GitHub 操作。
- 不删除 SPEC-03 的失败、返工和等待事实。
- 不把实测数据扩写成未发生的生产部署或客户影响。

## 验证

实际执行元数据中的全部命令。需求必须包含 §1～§6 和 AC-01～AC-06，失败时附输出摘要。

## 报告格式

1. 任务号与 revision。
2. 状态：完成 / 阻塞 / 失败。
3. 修改文件清单。
4. 实际执行的验证命令与结果。
5. 需求中的范围外事项和残余风险。
