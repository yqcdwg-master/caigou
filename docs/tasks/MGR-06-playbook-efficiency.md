# MGR-06：代码审查报告门禁兼容修订（TL Revision 4）

你是受开发经理管理的 TL Claude Code 员工。本阶段只做一项极小修订：
清除 `code-review.md` 中会被 QA 派遣门禁误判的字面 `CHANGES_REQUESTED`，
保留 Revision 3 的 `PASS` 结论和全部技术证据。

<!--
task_id = "MGR-06"
title = "经理手册交付效率优化"
spec = "MGR"
role = "tl"
phase = "review"
revision = 4
created_at = "2026-12-13"
updated_at = "2026-12-13"
manager = "codex"
base_branch = "main"
allowed_paths = [
  "docs/delivery/MGR-06/code-review.md",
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
  "Bash(git log:*)",
  "Bash(git show:*)",
  "Bash(rg:*)",
  "Bash(python3:*)",
]
timeout_seconds = 600
verification = [
  "test -s docs/delivery/MGR-06/code-review.md",
  "rg -n '结论：PASS' docs/delivery/MGR-06/code-review.md",
  "rg -n 'N1' docs/delivery/MGR-06/code-review.md",
  "rg -n 'N2' docs/delivery/MGR-06/code-review.md",
  "rg -n 'N3' docs/delivery/MGR-06/code-review.md",
  "rg -n 'N4' docs/delivery/MGR-06/code-review.md",
  "python3 -c 'import pathlib,sys; t=pathlib.Path(\"docs/delivery/MGR-06/code-review.md\").read_text(encoding=\"utf-8\"); bad=\"CHANGES_REQUESTED\" in t or \"CHANGES REQUESTED\" in t; print(\"old conclusion literal present:\",bad); sys.exit(1 if bad else 0)'",
  "git diff --check",
  "git diff --stat",
]
-->

## 背景

TL Revision 3 已给出 `PASS`，N1～N4 全部关闭。但报告在“上一轮审查”说明中保留了字面
`CHANGES_REQUESTED`，而 bridge 的 QA 上岗门禁会扫描全文；只要出现该字面就拒绝 QA 分派。
这是报告措辞与自动化门禁的兼容问题，不改变 TL 的技术结论。

## 目标

1. 将两处历史结论字面改为“上一轮未通过”或等价表述。
2. 保留当前 `结论：PASS`、精确 head、N1～N4 关闭证据、CI 核对、低严重度发现和验证记录。
3. 不重新审查实现，不修改任何其他文件。

## 必读

- `docs/delivery/MGR-06/code-review.md`
- `docs/delivery/MGR-06/implementation.md`
- `docs/development/MANAGER_PLAYBOOK.md`

## 交付物

- 更新 `docs/delivery/MGR-06/code-review.md`，Revision 4。
- 在修订记录中说明：只清除自动化门禁误判的历史字面，技术结论不变。

## 禁止事项

- 不修改 `allowed_paths` 之外的文件。
- 不改变 `PASS` 结论，不删除 N1～N4 证据，不新增未经验证的技术判断。
- 不执行 Git/PR/部署操作。
- 不写入字面 `CHANGES_REQUESTED` 或 `CHANGES REQUESTED`。

## 验证

执行全部 `verification` 命令。最后一条必须输出
`old conclusion literal present: False` 且退出码为 0。

## 报告格式

1. 任务号与 `revision`。
2. 状态与结论。
3. 修改的两处措辞。
4. 验证命令与结果。
