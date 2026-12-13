# T03-07：前端测试确定性修复（SPEC-03 遗留 flaky）

你是受开发经理管理的 PM Claude Code 员工。本阶段只产出需求，不写技术方案、代码或测试实现。

<!--
task_id = "T03-07"
title = "前端测试确定性修复（BaseDataPage/FxRatesPage flaky）"
spec = "SPEC-03-base-data-and-suppliers"
role = "pm"
phase = "requirements"
revision = 1
created_at = "2026-12-13"
updated_at = "2026-12-13"
manager = "codex"
base_branch = "main"
allowed_paths = [
  "docs/delivery/T03-07/requirements.md",
]
forbidden_paths = [
  "backend/",
  "frontend/",
  ".github/",
  "tools/agent_bridge/",
  "docs/development/",
  "docs/specs/",
  "docs/tasks/",
  "docs/delivery/T03-07/design.md",
  "docs/delivery/T03-07/implementation.md",
  "docs/delivery/T03-07/code-review.md",
  "docs/delivery/T03-07/test-report.md",
  "docs/delivery/T03-07/release.md",
  "docs/delivery/T03-07/manifest.toml",
  "docs/delivery/T03-07/approvals.toml",
  ".agent-bridge/",
]
depends_on = ["SPEC-03-01"]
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
timeout_seconds = 1200
verification = [
  "test -s docs/delivery/T03-07/requirements.md",
  "rg -n '^### AC-0[1-5]' docs/delivery/T03-07/requirements.md",
  "rg -n 'BaseDataPage|FxRatesPage|20_000|确定性|flaky' docs/delivery/T03-07/requirements.md",
  "rg -n '不改变产品行为|不跳过|不放大超时|不增加固定 sleep' docs/delivery/T03-07/requirements.md",
  "python3 -c 'import sys,pathlib,re; p=pathlib.Path(\"docs/delivery/T03-07/requirements.md\"); text=p.read_text(encoding=\"utf-8\"); links=re.findall(r\"\\]\\(([^)#]+)(?:#[^)]*)?\\)\", text); bad=[l for l in links if not l.startswith((\"http://\",\"https://\",\"mailto:\")) and not (p.parent/l).resolve().exists()]; print(\"broken links:\", bad); sys.exit(1 if bad else 0)'",
  "git diff --check",
]
-->

## 背景

SPEC-03-01 已合并到 `main`（`65ea514`），但 `frontend` 必需检查在后续 PR 的精确 head 上仍会
失败，阻断其他交付：

- 2026-12-13T02:06Z（`da1b0e8`，PR #7）：`src/app/pages/BaseDataPage.test.tsx:135`
  的“409 版本冲突会重新拉取详情刷新表单，不静默覆盖”用例 20s 超时，并伴生
  `ReferenceError: window is not defined` 的 teardown 后未捕获异常。
- 2026-12-13 更早一次：`FxRatesPage` 下拉选择测试因 `aria-expanded` 时序失败（影响 release
  审批，已由 QA 修复过一次，但同类不确定性仍在）。

这与 MGR-06（纯文档任务）无关，属 SPEC-03 交付代码的测试确定性缺陷，必须独立修复，
不得夹带进文档任务。

## 目标

1. 定位上述用例在 CI（较慢、并发、jsdom）下的真实时序根因，并修复测试交互或被测异步
   收尾方式，使测试在无固定 sleep、无放大超时、无跳过用例的前提下稳定通过。
2. 保证不改变采购系统生产行为；若发现真实产品缺陷，只报告，不在本任务内改产品逻辑。
3. 让 `frontend` 必需检查在任务分支的精确 head 上稳定为 `SUCCESS`。

## 必读

- `AGENTS.md`
- `docs/specs/SPEC-03-base-data-and-suppliers/spec.md`（相关 AC 与测试约定）
- `docs/specs/SPEC-03-base-data-and-suppliers/tasks.md`（T03-07）
- `docs/delivery/SPEC-03-01/requirements.md`、`test-report.md`（既有 flaky 记录）
- `frontend/src/app/pages/BaseDataPage.test.tsx`
- `frontend/src/app/pages/FxRatesPage.test.tsx`
- `frontend/src/app/pages/BaseDataPage.tsx`、`FxRatesPage.tsx`
- `frontend/src/test/` 下的 mocks / setup
- `.github/workflows/` 中 `frontend` job 实际执行的命令

## 交付物

- `docs/delivery/T03-07/requirements.md`：背景、用户故事、Given/When/Then AC、
  范围内/范围外、风险、开放问题。

需求必须写清：

- 目标用例与复现条件（CI 慢环境、并发、jsdom）。
- 明确禁止用提高 `testTimeout`（当前 20_000ms）、`it.skip`、固定 `sleep` 掩盖失败。
- AC 至少覆盖：单文件连续运行 5 次全绿；全量前端测试、lint、typecheck、build 通过；
  `frontend` CI 必检在任务 head 上为 SUCCESS；生产代码行为不变；改动路径仅限前端测试
  与测试辅助。
- 与 SPEC-03-01 已验收 AC 的对应关系，避免改变业务断言。

## 禁止事项

- 不写技术方案、修复步骤、代码或测试实现。
- 不修改 `allowed_paths` 之外文件。
- 不改变业务优先级或 SPEC-03 范围。
- 不执行 Git 写操作、PR、merge 或部署。

## 验证

实际执行元数据中的全部命令；链接检查必须输出 `broken links: []`，`git diff --check` 无输出。

## 报告格式

1. 任务号与 revision。
2. 状态：完成 / 阻塞 / 失败。
3. 需求摘要与 AC 清单。
4. 实际执行的验证命令与结果。
5. 开放问题、风险与建议的后续任务。
