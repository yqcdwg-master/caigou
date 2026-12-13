# MGR-06：经理手册交付效率优化（TL Revision 3 复审）

你是受开发经理管理的 TL Claude Code 员工。本阶段只审查 Dev Revision 5 的实际 diff，
产出代码审查报告，不修改手册、需求、设计、实现或其他交付文件，也不决定上线。

<!--
task_id = "MGR-06"
title = "经理手册交付效率优化"
spec = "MGR"
role = "tl"
phase = "review"
revision = 3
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
  "Bash(git rev-parse:*)",
  "Bash(git merge-base:*)",
  "Bash(rg:*)",
  "Bash(shasum:*)",
  "Bash(python3:*)",
  "Bash(gh pr view:*)",
  "Bash(gh pr checks:*)",
  "Bash(gh run view:*)",
]
timeout_seconds = 1800
verification = [
  "test -s docs/delivery/MGR-06/code-review.md",
  "rg -n '^# ' docs/delivery/MGR-06/code-review.md",
  "rg -n '结论：' docs/delivery/MGR-06/code-review.md",
  "rg -n '783dbbc' docs/delivery/MGR-06/code-review.md",
  "rg -n 'N1' docs/delivery/MGR-06/code-review.md",
  "rg -n 'N2' docs/delivery/MGR-06/code-review.md",
  "rg -n 'N3' docs/delivery/MGR-06/code-review.md",
  "rg -n 'N4' docs/delivery/MGR-06/code-review.md",
  "rg -n 'run-release-check' docs/delivery/MGR-06/code-review.md",
  "rg -n '经理标记 Ready' docs/delivery/MGR-06/code-review.md",
  "rg -n '尚未全部' docs/delivery/MGR-06/code-review.md",
  "rg -n 'PR 标题/正文维护归 Dev' docs/delivery/MGR-06/code-review.md",
  "python3 -c 'import pathlib,re,sys; p=pathlib.Path(\"docs/delivery/MGR-06/code-review.md\"); t=p.read_text(encoding=\"utf-8\"); links=re.findall(r\"\\]\\(([^)#]+)(?:#[^)]*)?\\)\",t); bad=[x for x in links if not x.startswith((\"http://\",\"https://\",\"mailto:\")) and not (p.parent/x).resolve().exists()]; print(\"broken links:\",bad); sys.exit(1 if bad else 0)'",
  "git diff --check",
  "git diff --stat",
]
-->

## 背景

用户已确认 requirements Revision 2 与 design Revision 3。Dev Revision 5 已在
`docs/development/MANAGER_PLAYBOOK.md` 与本实现报告中返工，目标是关闭上一轮复审的 N1～N4。
精确审查 head 为 `783dbbc`；Dev 实现提交为 `5d15191`，其后 `783dbbc` 只更新经理阶段元数据。

## 目标

1. 独立审查 `main...783dbbc` 的实际 diff，不把 Dev 报告或 CI 结果当作充分证据。
2. 逐项判定 N1～N4 是否关闭：
   - N1：审批前不得运行或要求 `run-release-check`；只允许只读 `delivery-gate` 诊断。
   - N2：`H2 → 四个必需 checks 全绿 → 经理标记 Ready → run-release-check → merge-delivery`
     顺序在正文与快速路径中一致。
   - N3：“预期未就绪失败”覆盖 `quality_gates` 尚未全部 `passed`，但不吞掉真实失败。
   - N4：Dev 维护实现提交与 PR 标题/正文，Draft→Ready 只由经理执行。
3. 检查是否引入新的循环依赖、审批放宽、门禁弱化、角色越界或未授权改动。
4. 核对 `783dbbc` 上 `backend`、`frontend`、`agent-bridge` 为 `SUCCESS`，`delivery-gate`
   仅为预期未就绪失败；若存在真实失败，结论不得为 `PASS`。
5. 给出明确结论：`PASS` 或 `CHANGES_REQUESTED`，并列出证据位置与残余风险。

## 必读

- `AGENTS.md`
- `docs/development/MANAGER_PLAYBOOK.md` v1.2
- `docs/delivery/MGR-06/requirements.md`（Revision 2）
- `docs/delivery/MGR-06/design.md`（Revision 3）
- `docs/delivery/MGR-06/implementation.md`（Revision 5）
- `docs/delivery/MGR-06/code-review.md`（Revision 2，N1～N5）
- `tools/agent_bridge/delivery_gate.py`
- `tools/agent_bridge/publish.py`
- `tools/agent_bridge/README.md`

## 交付物

- 更新 `docs/delivery/MGR-06/code-review.md`，Revision 3。
- 必须包含：审查结论、精确 head、diff 范围、N1～N4 关闭表、AC-02 复核、
  release 时序复核、实际执行的验证命令与结果、残余风险。
- 只允许修改上述一个文件。

## 禁止事项

- 不修改 `allowed_paths` 之外的文件；`forbidden_paths` 优先。
- 不修改手册、需求、设计、实现、测试、发布、审批、任务契约、workflow、bridge 或产品代码。
- 不修改 `manifest.toml`、`approvals.toml` 或 `.agent-bridge/`。
- 不执行 Git 写操作、PR 操作、合并、部署或真实 GitHub 写入。
- 不以 Dev 自述、摘要或 CI `SUCCESS` 代替实际 diff 审查。
- 不放宽三个审批点、哈希与 `H1 -> H2` 绑定、四个必需 checks、dry-run 或安全规则。
- 不把 `delivery-gate` 的任意错误归为预期未就绪；不虚构生产或客户影响。
- 不因纯文档改动而跳过 AC-02 的可执行性复核。

## 审查重点

1. §4.1 第一阶段表格和阶段语义是否已无审批前 `run-release-check` 前置。
2. §5.6、§5.7、§7.2、§7.3、§10 是否与唯一顺序一致，且 Ready 在四 checks 之后、
   `run-release-check` 之前。
3. “预期未就绪失败”是否覆盖 `quality_gates` 非 `passed`，并保留哈希不匹配、脚本异常、
   契约解析失败、分支/PR 形状错误、基础设施失败等真实失败。
4. `quality_gates.delivery_gate = passed` 是否明确为静态证据链输入声明，而非
   `run-release-check` 输出。
5. §3.3 与 §5.4 是否消除 Dev/经理在 PR 状态上的歧义。
6. 是否保留 AC-01、AC-03～AC-06 与 F1～F8 的既有有效规则，未删除或弱化。

## 验证

实际执行元数据中的全部 `verification` 命令，并在报告中记录退出码与输出摘要。
另需实际读取 exact head 的 CI 状态并记录各 check 结论。

## 报告格式

1. 任务号与 `revision`。
2. 审查结论：`PASS` 或 `CHANGES_REQUESTED`。
3. 精确 head、diff 范围与 CI 状态。
4. N1～N4 逐项关闭判定与证据。
5. AC-02 和 release 时序复核。
6. 发现（按严重度编号）与建议。
7. 实际执行的验证命令、退出码与结果。
8. 残余风险。
