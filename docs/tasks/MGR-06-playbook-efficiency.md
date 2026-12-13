# MGR-06：经理手册交付效率优化（Dev Revision 5 返工）

你是受开发经理管理的 Dev Claude Code 员工。本阶段只按已批准设计修订经理手册，
不修改需求、设计、审查、测试、发布、审批或产品代码，也不执行 Git 写操作。

<!--
task_id = "MGR-06"
title = "经理手册交付效率优化"
spec = "MGR"
role = "dev"
phase = "implementation"
revision = 5
created_at = "2026-12-13"
updated_at = "2026-12-13"
manager = "codex"
base_branch = "main"
allowed_paths = [
  "docs/development/MANAGER_PLAYBOOK.md",
  "docs/delivery/MGR-06/implementation.md",
]
forbidden_paths = [
  "backend/",
  "frontend/",
  ".github/",
  "tools/agent_bridge/",
  "docs/specs/",
  "docs/tasks/",
  "docs/delivery/MGR-06/requirements.md",
  "docs/delivery/MGR-06/design.md",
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
  "Bash(git log:*)",
  "Bash(git show:*)",
  "Bash(rg:*)",
  "Bash(python3:*)",
]
timeout_seconds = 1800
verification = [
  "test -s docs/development/MANAGER_PLAYBOOK.md",
  "test -s docs/delivery/MGR-06/implementation.md",
  "rg -n '^## 3\\.' docs/development/MANAGER_PLAYBOOK.md",
  "rg -n '^## 4\\.' docs/development/MANAGER_PLAYBOOK.md",
  "rg -n '^## 5\\.' docs/development/MANAGER_PLAYBOOK.md",
  "rg -n '^## 7\\.' docs/development/MANAGER_PLAYBOOK.md",
  "rg -n '^## 10\\.' docs/development/MANAGER_PLAYBOOK.md",
  "rg -n '^## 14\\.' docs/development/MANAGER_PLAYBOOK.md",
  "rg -n 'run-release-check' docs/development/MANAGER_PLAYBOOK.md",
  "rg -n '四个必需 checks' docs/development/MANAGER_PLAYBOOK.md",
  "rg -n '经理标记 Ready' docs/development/MANAGER_PLAYBOOK.md",
  "rg -n '尚未全部' docs/development/MANAGER_PLAYBOOK.md",
  "rg -n 'code_review' docs/development/MANAGER_PLAYBOOK.md",
  "rg -n 'PR 标题/正文维护归 Dev' docs/development/MANAGER_PLAYBOOK.md",
  "rg -n 'Draft→Ready' docs/development/MANAGER_PLAYBOOK.md",
  "python3 -c 'import pathlib,re,sys; p=pathlib.Path(\"docs/development/MANAGER_PLAYBOOK.md\"); t=p.read_text(encoding=\"utf-8\"); links=re.findall(r\"\\]\\(([^)#]+)(?:#[^)]*)?\\)\",t); bad=[x for x in links if not x.startswith((\"http://\",\"https://\",\"mailto:\")) and not (p.parent/x).resolve().exists()]; print(\"broken links:\",bad); sys.exit(1 if bad else 0)'",
  "python3 -c 'import pathlib,re,sys; lines=pathlib.Path(\"docs/development/MANAGER_PLAYBOOK.md\").read_text(encoding=\"utf-8\").splitlines(); hits=[(i+1,l) for i,l in enumerate(lines) if re.search(\"已上线|已部署生产|已通知客户\",l)]; bad=[(i,l) for i,l in hits if not re.search(\"不得|禁止|不授权|未|没有\",l)]; print(\"affirmative deployment claims:\",bad); sys.exit(1 if bad else 0)'",
  "git diff --check",
  "git diff --stat",
]
-->

## 背景

用户已确认 requirements Revision 2 与 design Revision 3。TL 对 Revision 4 实现的复审结论为
`CHANGES_REQUESTED`，发现以下阻断与一致性问题：

- N1：§4.1 要求请求 `release` 审批前运行 `run-release-check`，但该命令只能在 release 已批准、
  `H2` 已形成、四个 checks 全绿且 PR 非 Draft 后通过，形成循环依赖。
- N2：§7.3 快速路径漏掉“经理标记 Ready”，导致 `run-release-check` 在 Draft PR 上不可执行。
- N3：“预期未就绪失败”只覆盖 `quality_gates` 为 `pending`，未覆盖返工时常见的
  `code_review=failed`。
- N4：§3.3 “PR 状态维护归 Dev”与经理独占 Draft→Ready 存在字面歧义。

本任务是同一任务的 Dev Revision 5，只关闭上述 N1～N4，并按 design §5 完成必要的一致性修订。

## 目标

1. 从审批前置中彻底移除 `run-release-check`，明确它只能在
   `H2 → 四个必需 checks 全绿 → 经理标记 Ready` 之后、合并之前运行。
2. 审批前只要求精确 head 上三个代码 checks 为 `SUCCESS`，`delivery-gate` 仅允许预期未就绪失败；
   如需本地预检，使用只读 `delivery-gate` 诊断，不得声称其已通过。
3. 把“预期未就绪失败”统一定义为 `quality_gates` 尚未全部 `passed`，覆盖 `pending` 与
   已有对应角色通过结论的 `failed`，同时保留哈希不匹配、脚本异常、契约解析失败、PR 形状错误和
   基础设施失败等真实失败。
4. 明确 `quality_gates.delivery_gate = passed` 是经理依据静态证据链写入的门禁输入声明，
   不是 `run-release-check` 的输出；其正确性由 `H2` 的 `delivery-gate` CI 和合并前检查验证。
5. 修正 §3.3 角色表述：实现提交、PR 标题/正文维护归 Dev；Draft→Ready 只由经理在 `H2`
   四个必需 checks 全绿后执行。
6. 修正 §7.3 快速路径并同步 §4.2、§5.6、§5.7、§7.2、§10、§14，确保全文只有一个单向时序。

## 必读

- `AGENTS.md`
- `docs/development/MANAGER_PLAYBOOK.md`
- `docs/delivery/MGR-06/requirements.md`（Revision 2）
- `docs/delivery/MGR-06/design.md`（Revision 3）
- `docs/delivery/MGR-06/code-review.md`（Revision 2，N1～N5）
- `docs/delivery/MGR-06/implementation.md`（Revision 4）
- `tools/agent_bridge/delivery_gate.py`
- `tools/agent_bridge/README.md`

## 交付物

- 更新 `docs/development/MANAGER_PLAYBOOK.md`，版本保持 v1.2。
- 更新 `docs/delivery/MGR-06/implementation.md`，增加 Revision 5 返工记录、N1～N4 映射、
  实际验证命令与结果、与设计的偏差和残余风险。
- 不新增或修改其他文件。

## 禁止事项

- 不修改 `allowed_paths` 之外的文件；`forbidden_paths` 优先。
- 不修改需求、设计、审查、测试、发布、审批、任务契约、workflow、bridge 或产品代码。
- 不修改 `manifest.toml`、`approvals.toml` 或 `.agent-bridge/`。
- 不执行 Git 写操作、PR 操作、真实 GitHub 操作或部署。
- 不删除或弱化三个审批点、哈希与 `H1 -> H2` 绑定、四个必需 checks、分支保护或安全规则。
- 不把 `delivery-gate` 的任意错误解释为“预期未就绪”；不得放行哈希不匹配、脚本异常、
  契约解析失败、分支/PR 形状错误或基础设施失败。
- 不声称 `run-release-check` 在审批前已通过，也不声称执行了真实生产部署。
- 不把版本升为 v1.3；v1.2 尚未合并，本次在 v1.2 内修正。

## 关键时序

审批前（`H1` 候选，PR 仍 Draft）：

```text
三个代码 checks SUCCESS + delivery-gate 预期未就绪失败
→ 请求 release 审批
```

用户批准后：

```text
记录 H1、release approved、RELEASE_APPROVED、quality_gates
→ publish-stage 形成 H2
→ H2 四个必需 checks 全绿
→ 经理标记 Ready
→ run-release-check
→ merge-delivery
```

审批前禁止运行 `run-release-check`；`H2` 四 checks 全绿前禁止标记 Ready；Ready 后禁止新增 commit。

## 验证

实际执行元数据中的全部 `verification` 命令，并在 `implementation.md` 记录退出码与输出摘要。
必须额外人工核对：

- §4.1 第一阶段不再出现 `run-release-check`；
- §7.3 快速路径完整包含“四个 checks 全绿、经理标记 Ready、`run-release-check`、`merge-delivery`”；
- 预期失败枚举覆盖 `quality_gates` 尚未全部 `passed`，但未吞掉 design §4.5 的真实失败；
- §3.3 不再把 Draft→Ready 归给 Dev；
- 全文不存在 A 要求 B、B 又要求 A 的审批循环。

`git diff --stat` 只允许出现：

```text
docs/development/MANAGER_PLAYBOOK.md
docs/delivery/MGR-06/implementation.md
```

## 报告格式

1. 任务号与 `revision`。
2. 状态：完成 / 阻塞 / 失败。
3. 修改文件清单。
4. N1～N4 的逐项处置与落点。
5. 实际执行的验证命令、退出码与结果。
6. 与已批准设计 §5 的偏差及原因。
7. 未解决问题与残余风险。
