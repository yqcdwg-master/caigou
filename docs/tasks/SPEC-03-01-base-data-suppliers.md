# 任务契约：SPEC-03-01 汇率页前端测试稳定性修复

你是受开发经理管理的 QA Claude Code 员工。本次只修复 `FxRatesPage` 测试中 antd 下拉交互的 CI 时序不稳定，并更新测试/发布证据；不修改生产代码、迁移或需求设计。

<!--
task_id = "SPEC-03-01"
title = "汇率页前端测试稳定性修复"
spec = "SPEC-03-base-data-and-suppliers"
role = "qa"
phase = "qa"
revision = 9
created_at = "2026-12-13"
updated_at = "2026-12-13"
manager = "codex"
base_branch = "main"
allowed_paths = [
  "docs/delivery/SPEC-03-01/test-report.md",
  "docs/delivery/SPEC-03-01/release.md",
  "frontend/src/app/pages/FxRatesPage.test.tsx",
  "frontend/src/test/",
]
forbidden_paths = [
  "backend/",
  "frontend/src/app/pages/FxRatesPage.tsx",
  "frontend/src/shared/",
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
  "Bash(python3:*)",
  "Bash(pnpm:*)",
  "Bash(node:*)",
]
timeout_seconds = 5400
verification = [
  "test -s docs/delivery/SPEC-03-01/test-report.md",
  "test -s docs/delivery/SPEC-03-01/release.md",
  "cd frontend && pnpm test -- src/app/pages/FxRatesPage.test.tsx",
  "cd frontend && pnpm lint && pnpm typecheck && pnpm test && pnpm build",
]
-->

## 背景

`SPEC-03-01` 已通过 QA，但 PR #6 的 `frontend` CI 在 push `6b52a6c`（仅发布审批元数据）后连续两次失败：

- 测试文件：`frontend/src/app/pages/FxRatesPage.test.tsx`
- 失败用例：
  - `非法汇率（指数记法）被客户端拦截，不发送请求`
  - `登记请求的 rate 为字符串且不包含 attachmentId`
- 失败断言：`expect(combobox).toHaveAttribute('aria-expanded', 'true')`
- 实际：`aria-expanded="false"`；测试等待后仍未打开 antd Select
- 同一文件在本地和首次 CI 曾通过，说明是测试交互时序不稳定，而非产品断言失效。

经理已按制度追加 `release` invalidated 事件，当前 manifest 为 `REWORK`，需修复测试后重新测试和审批。

## 目标

1. 修复 `selectOption` 辅助函数的 antd Select 打开方式，消除 CI 时序不稳定：
   - 优先使用 antd 可靠响应的事件（如 `fireEvent.mouseDown(combobox)` 或点击实际 selector 容器）；
   - 不要使用固定 `sleep`；
   - `waitFor` 应有合理超时，但不得通过大幅增加测试总时长掩盖问题；
   - 选择选项、关闭下拉的等待仍需保留。
2. 保持两个测试的业务断言不变：非法指数记法被拦截、`rate` 为字符串、请求不含 `attachmentId`。
3. 只修改 `frontend/src/app/pages/FxRatesPage.test.tsx`（必要时可提取 `frontend/src/test/` 下辅助函数）；不得修改 `FxRatesPage.tsx` 或任何生产代码。
4. 实际验证：
   - 单独运行 `FxRatesPage.test.tsx` 至少 5 次，全部通过；
   - 运行前端全量 `lint`、`typecheck`、`test`、`build`，全部通过；
   - 记录实际命令、计数、耗时和任何警告。
5. 更新 `test-report.md`：
   - 增加 revision 9 小节，记录 CI 失败、根因、修复、稳定性复跑结果；
   - 更新测试环境/目标 commit/前端测试结论；
   - 不得删除既有 216/156 等历史证据，只追加说明。
6. 更新 `release.md`：
   - 发布前检查中前端门禁状态改为修复后的最新结果；
   - 记录该测试稳定性修复和残余风险；
   - `release_mode` 仍为 `dry-run`，不得声称生产发布。

## 必读

- `AGENTS.md`
- `docs/development/MANAGER_PLAYBOOK.md` §5.6、§10
- `docs/delivery/SPEC-03-01/test-report.md`
- `docs/delivery/SPEC-03-01/release.md`
- `docs/delivery/SPEC-03-01/code-review.md` §6
- `frontend/src/app/pages/FxRatesPage.test.tsx`
- `frontend/src/app/pages/FxRatesPage.tsx`（只读）
- `frontend/package.json`、测试 setup 与 MSW handlers

## 交付物

- 修复后的 `frontend/src/app/pages/FxRatesPage.test.tsx`
- 更新后的 `docs/delivery/SPEC-03-01/test-report.md`
- 更新后的 `docs/delivery/SPEC-03-01/release.md`
- 可选：`frontend/src/test/` 下的稳定辅助函数

## 禁止事项

- 不修改生产代码、`FxRatesPage.tsx`、其他页面、API client、权限、迁移、需求、设计、实现报告、代码审查、任务契约、Spec、workflow、bridge 或交付元数据。
- 不删除或弱化两个失败用例的断言；不得跳过测试、使用 `test.skip`、`--passWithNoTests` 或空断言。
- 不使用固定 `sleep` 掩盖时序。
- 不执行 `git add`、`git commit`、`git push`、`git merge`、`git rebase`。
- 不连接生产环境，不执行真实部署。
- 不声称未执行的命令通过。

## 验证

实际执行元数据中的命令。若本机 `pnpm` corepack shim 损坏，可使用缓存 pnpm 10.28.2 的 Node 入口执行同一 `package.json` 脚本，并在报告中写明等价命令；不得修改依赖或 lockfile。

额外自检：

- `FxRatesPage.test.tsx` 连续 5 次全绿；
- 全量前端 26 文件/156 用例全绿；
- 生产代码无 diff；
- `test-report.md` 和 `release.md` 不夸大结果；
- `release.md` 仍明确 `dry-run`。

## 报告格式

用中文报告：

1. 任务号与 revision。
2. 状态：完成 / 阻塞 / 失败。
3. 根因与修复方式。
4. 修改文件清单。
5. 5 次稳定性复跑与全量门禁的实际结果。
6. 残余风险。
