# 任务契约：SPEC-03-01 测试证据提交状态校正

你是受开发经理管理的 QA Claude Code 员工。测试稳定性修复已由经理发布为 `a91e483`；本次只校正 `test-report.md` 和 `release.md` 中“未提交/待提交”的过期表述，并补充新 commit 证据；不修改测试或生产代码。

<!--
task_id = "SPEC-03-01"
title = "测试证据提交状态校正"
spec = "SPEC-03-base-data-and-suppliers"
role = "qa"
phase = "qa"
revision = 10
created_at = "2026-12-13"
updated_at = "2026-12-13"
manager = "codex"
base_branch = "main"
allowed_paths = [
  "docs/delivery/SPEC-03-01/test-report.md",
  "docs/delivery/SPEC-03-01/release.md",
]
forbidden_paths = [
  "backend/",
  "frontend/",
  ".github/",
  "docs/tasks/",
  "docs/specs/",
  "docs/development/",
  "docs/delivery/SPEC-03-01/requirements.md",
  "docs/delivery/SPEC-03-01/design.md",
  "docs/delivery/SPEC-03-01/implementation.md",
  "docs/delivery/SPEC-03-01/code-review.md",
  "tools/agent_bridge/",
]
depends_on = ["SPEC-02"]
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
]
timeout_seconds = 1800
verification = [
  "test -s docs/delivery/SPEC-03-01/test-report.md",
  "test -s docs/delivery/SPEC-03-01/release.md",
  "! rg -n '未提交|待经理安排提交' docs/delivery/SPEC-03-01/test-report.md docs/delivery/SPEC-03-01/release.md",
  "rg -n 'a91e483' docs/delivery/SPEC-03-01/test-report.md docs/delivery/SPEC-03-01/release.md",
]
-->

## 背景

- QA revision 9 修复了 `frontend/src/app/pages/FxRatesPage.test.tsx` 的 antd Select 时序不稳定，并更新了测试/发布证据。
- 经理已独立复跑单文件 5 次，每次 4/4 通过；随后将测试修复发布为 commit `a91e48370d2a46f2676aeea86708b2099e45d09d`。
- 当前工作区干净；但 revision 9 报告中仍写有“测试修复未提交/待经理安排提交”等过期表述，需要校正为已提交事实。

## 目标

1. 只修改 `docs/delivery/SPEC-03-01/test-report.md` 和 `docs/delivery/SPEC-03-01/release.md`。
2. 将 revision 9 中“未提交”“待经理安排提交”“工作区可见”等表述改为：
   - 测试修复已发布为 `a91e483`；
   - 发布后工作区干净（除 bridge 编排元数据外）；
   - `a91e483` 仅修改 `frontend/src/app/pages/FxRatesPage.test.tsx`、`test-report.md`、`release.md`、`manifest.toml`。
3. 保留 revision 9 的根因、5 次复跑、全量门禁和 `dry-run` 声明，不删除历史。
4. 明确当前测试结论仍为 `PASS`，release 审批已失效、待用户重新 `批准上线`。
5. 不得重新运行或声称新的测试数字；沿用已记录的 5×4/4、26 文件/156 用例。

## 必读

- `docs/delivery/SPEC-03-01/test-report.md`
- `docs/delivery/SPEC-03-01/release.md`
- `git show --stat a91e483`

## 交付物

- 更新后的 `docs/delivery/SPEC-03-01/test-report.md`
- 更新后的 `docs/delivery/SPEC-03-01/release.md`

## 禁止事项

- 不修改任何代码、测试、配置、需求、设计、实现报告、代码审查、任务契约、Spec、workflow、bridge 或交付元数据。
- 不执行 `git add/commit/push/merge/rebase/checkout`。
- 不改变测试结论、审批状态或发布模式。
- 不删除存在过的 CI 失败事实。

## 验证

执行元数据中的四条命令：文件非空、过期表述已清除、两份文件都引用 `a91e483`。

## 报告格式

用中文报告：

1. 任务号与 revision。
2. 状态。
3. 修改的过期表述。
4. 实际验证命令与结果。
