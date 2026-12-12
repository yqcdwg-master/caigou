# 任务契约：SPEC-03-01 前端汇率测试确定性修复

你是受开发经理管理的 QA Claude Code 员工。本次只修复 `FxRatesPage` 测试在 CI 上超过 20 秒超时的问题，并更新测试与发布证据；不得修改生产代码、需求、设计或其他角色产物。

<!--
task_id = "SPEC-03-01"
title = "前端汇率测试确定性修复"
spec = "SPEC-03-base-data-and-suppliers"
role = "qa"
phase = "qa"
revision = 11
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
  "frontend/package.json",
  "frontend/vite.config.ts",
  "frontend/pnpm-lock.yaml",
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
  "Bash(node:*)",
  "Bash(pnpm:*)",
  "Bash(uv run:*)",
]
timeout_seconds = 5400
verification = [
  "test -s docs/delivery/SPEC-03-01/test-report.md",
  "test -s docs/delivery/SPEC-03-01/release.md",
  "! rg -n 'userEvent|user\\.type|user\\.click' frontend/src/app/pages/FxRatesPage.test.tsx",
  "rg -n 'fireEvent\\.change|fireEvent\\.click|fireEvent\\.mouseDown' frontend/src/app/pages/FxRatesPage.test.tsx",
  "python3 -c \"from pathlib import Path; t=Path('docs/delivery/SPEC-03-01/test-report.md').read_text(encoding='utf-8'); r=Path('docs/delivery/SPEC-03-01/release.md').read_text(encoding='utf-8'); assert '## 9. Revision 11' in t, 'test-report 缺少 revision 11 章节'; assert '### 5.4 Revision 11' in r, 'release 缺少 revision 11 章节'; assert '49041891411' in t and '49041891411' in r, '缺少 CI run 证据'; assert '20' in t and '超时' in t, '缺少 20 秒超时事实'; assert 'PASS' in t and 'dry-run' in r.lower(); print('revision 11 evidence OK')\"",
  "cd frontend && node node_modules/vitest/vitest.mjs run src/app/pages/FxRatesPage.test.tsx --reporter=dot",
]
-->

## 背景

- PR #6 的 `frontend` CI 在 `ad2641f` 上仍失败：run `49041891411` 中，`FxRatesPage.test.tsx` 的两条用例在 20 秒处超时。
- 上一轮已修复 `aria-expanded` 未展开问题；当前失败原因是测试交互仍大量使用 `userEvent.type/click`，在 CI 的 jsdom 环境中执行过慢，导致：
  - `非法汇率（指数记法）被客户端拦截，不发送请求`
  - `登记请求的 rate 为字符串且不包含 attachmentId`
  两条用例均触发 `Test timed out in 20000ms`。
- 经理本地连续 5 次复跑该文件均通过，每次 4/4，但单次约 17～18 秒；CI 环境更慢，必须降低测试交互成本，而不是提高超时。
- revision 10 仅校正了测试证据中的提交状态，未修改测试交互。
- 当前 `release` 审批为 `invalidated`，测试和证据稳定后仍需用户重新明确 `批准上线`。

## 目标

1. 将 `FxRatesPage.test.tsx` 中所有表单交互改为确定性的 `fireEvent`：
   - 打开 antd Select 保留 `fireEvent.mouseDown`；
   - 输入框使用 `fireEvent.change`；
   - 选项、按钮使用 `fireEvent.click`；
   - 日期选择使用 `fireEvent.change`，必要时配合 `fireEvent.keyDown`/`fireEvent.blur`；
   - 不保留 `userEvent` 导入、`user.type` 或 `user.click` 慢路径。
2. 保留两条超时用例的全部业务断言：
   - 指数记法被客户端拦截，且不发送登记请求；
   - 登记请求的 `rate` 为字符串，且不包含 `attachmentId`。
3. 不使用固定 `sleep`，不通过放大 `20_000ms` 超时或跳过用例来规避失败。
4. 单文件连续 5 次通过，每次 4/4；记录每次耗时。
5. 前端全量 `lint`、`typecheck`、`test`、`build` 通过，记录实际计数。
6. 更新 `test-report.md` 与 `release.md`：
   - 追加 revision 11 章节；
   - 记录 `ad2641f` 的 CI run `49041891411` 与 20 秒超时事实；
   - 记录确定性交互改造、5 次复跑和全量门禁结果；
   - 保留历史失败事实，不删除既有 revision 9/10 记录；
   - `release_mode` 仍为 `dry-run`，测试结论仍为 `PASS`；
   - 明确 `release` 审批已失效、待用户重新批准。

## 必读

- `AGENTS.md`
- `docs/development/MANAGER_PLAYBOOK.md` §5.6、§9、§10
- `docs/delivery/SPEC-03-01/test-report.md`
- `docs/delivery/SPEC-03-01/release.md`
- `frontend/src/app/pages/FxRatesPage.test.tsx`
- `frontend/src/app/pages/FxRatesPage.tsx`
- `frontend/package.json`

## 交付物

- 更新后的 `frontend/src/app/pages/FxRatesPage.test.tsx`
- 更新后的 `docs/delivery/SPEC-03-01/test-report.md`
- 更新后的 `docs/delivery/SPEC-03-01/release.md`

## 禁止事项

- 不修改生产代码、API、权限、迁移、依赖、lockfile、workflow、bridge、任务契约、Spec、需求、设计、实现报告或代码审查。
- 不提高单用例超时，不跳过用例，不写空断言，不使用固定 `sleep`。
- 不执行 `git add`、`git commit`、`git push`、`git merge`、`git rebase`、`git checkout`。
- 不改变业务断言或测试结论；测试失败时必须如实报告，不得掩盖。
- 不把 `release_mode` 改为真实发布；本轮固定 `dry-run`。
- 不决定上线，只更新 QA 测试与发布证据。

## 验证

实际执行元数据中的全部命令，并额外运行：

```bash
cd frontend
node node_modules/vitest/vitest.mjs run src/app/pages/FxRatesPage.test.tsx --reporter=dot
```

连续 5 次。随后运行 `pnpm lint`、`pnpm typecheck`、`pnpm test`、`pnpm build`；若本机 `pnpm` shim 不可用，可使用同一版本的缓存入口，但必须在报告中写明等价命令。

## 报告格式

用中文报告：

1. 任务号与 revision。
2. 状态。
3. 测试交互改造内容。
4. 5 次单文件复跑结果与每次耗时。
5. 前端全量门禁结果。
6. 更新的证据章节与验证命令结果。
