# 任务契约：SPEC-03-01 前端汇率测试确定性修复

你是受开发经理管理的 QA Claude Code 员工。revision 12 的测试交互优化已由经理独立验证通过；本次只补齐 QA 证据、复跑门禁并确认改动范围，不再继续优化测试。不得修改生产代码、需求、设计或其他角色产物。

<!--
task_id = "SPEC-03-01"
title = "前端汇率测试确定性修复"
spec = "SPEC-03-base-data-and-suppliers"
role = "qa"
phase = "qa"
revision = 13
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
  "! rg -n 'mouseDown\\(dateInput\\)|mouseDown\\(.*汇率日期' frontend/src/app/pages/FxRatesPage.test.tsx",
  "python3 -c \"from pathlib import Path; t=Path('docs/delivery/SPEC-03-01/test-report.md').read_text(encoding='utf-8'); r=Path('docs/delivery/SPEC-03-01/release.md').read_text(encoding='utf-8'); assert '## 10. Revision 12' in t and '## 11. Revision 13' in t, 'test-report 缺少 revision 12/13 章节'; assert '### 5.5 Revision 12' in r and '### 5.6 Revision 13' in r, 'release 缺少 revision 12/13 章节'; assert '49042951498' in t and '49042951498' in r, '缺少第二次 CI 失败证据'; assert 'PASS' in t and 'dry-run' in r.lower(); print('revision 13 evidence OK')\"",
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
- revision 11 将 `userEvent` 改为 `fireEvent`，测试修复已发布为 `5af4313`；但新 CI run `49042951498` 仍失败。
- 第二次 CI 的 `FxRatesPage.test.tsx` 文件耗时 42.73 秒：前两条只读用例约 2 秒；`非法汇率` 用例 18.71 秒勉强通过；`登记请求的 rate` 用例 20.09 秒超时。失败不再是下拉未展开，而是两个表单用例仍过慢。
- 经理本地单条复跑显示两个表单用例各约 4.3 秒（单文件 4/4 约 11 秒），说明 DatePicker 弹层与 antd motion 在慢速 CI 上被进一步放大；继续增加超时不是首选。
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
   - 追加 revision 12 章节；
   - 记录 `ad2641f` 的 CI run `49041891411`，以及 `5af4313` 的 CI run `49042951498` 与 20 秒超时事实；
   - 记录第二轮针对性优化、各用例耗时、5 次复跑和全量门禁结果；
   - 保留历史失败事实，不删除既有 revision 9/10/11 记录；
   - `release_mode` 仍为 `dry-run`，测试结论仍为 `PASS`；
   - 明确 `release` 审批已失效、待用户重新批准。
7. 按“Revision 12 追加要求”消除 DatePicker 弹层与 antd 动效开销，并记录优化前后的单用例耗时对比。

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

## Revision 13 追加要求

revision 12 的 QA 会话已完成测试交互优化并跑完 5 次单文件复跑，但在写证据前预算耗尽。当前工作区中的 `FxRatesPage.test.tsx` 是**定稿测试代码**，不要再做大规模重构：

1. 先审查当前 `git diff`，确认只包含 `FxRatesPage.test.tsx` 的测试交互优化和 bridge 维护的 `manifest.toml`。
2. 复跑前端全量 `vitest run`、`lint`、`typecheck`、`build`，记录实际计数和耗时。
3. 更新 `test-report.md`：
   - 新增 `## 10. Revision 12`：第二次 CI run `49042951498`、`非法汇率` 18.71 秒、`登记请求` 20.09 秒超时；revision 12 的 ConfigProvider 动效禁用、DatePicker 弹层移除、精确 DOM 查询与选中态等待。
   - 记录 QA 已完成的 5 次单文件复跑：文件 7.98s/7.07s/7.16s/7.07s/7.24s，两个表单用例 2.60～2.76s。
   - 新增 `## 11. Revision 13`：说明本次仅补证据与复跑门禁，测试代码未再改动，结论仍为 `PASS`。
4. 更新 `release.md`：
   - 新增 `### 5.5 Revision 12` 与 `### 5.6 Revision 13`；
   - 保留 `release` 审批失效、`dry-run` 与待用户重新 `批准上线` 的结论。
5. 不删除 revision 9/10/11 的历史失败与修复记录。

## Revision 12 追加要求

revision 11 的 `fireEvent` 改造只解决了输入事件成本；第二次 CI 证明两个表单用例仍接近或超过 20 秒。请按以下顺序处理：

1. **不要打开 DatePicker 弹层。**
   - 删除 `fillRateDate` 中的 `fireEvent.mouseDown(dateInput)`；日期只通过 `fireEvent.change` 写入，再用 `fireEvent.keyDown(Enter)`、`fireEvent.blur` 提交。
   - 确认登记请求中的 `rateDate` 仍为 `2026-12-10`；若直接写入无法让 antd 表单提交日期，改用最小化的测试专用交互，但不得打开完整日历弹层。
2. **禁用测试中的 antd 动效。**
   - 在 `renderPage` 中用 `ConfigProvider` 包裹 `FxRatesPage`，设置 `theme={{ token: { motion: false } }}`（如当前 antd 版本支持，可同时禁用 button wave）。
   - 这是测试包装，不得修改 `FxRatesPage.tsx` 或全局主题。
3. **减少动画等待。**
   - 选择币种后不要再固定等待 `aria-expanded` 变为 `false`；改为等待本次选择已生效的可观察状态（例如 combo 的选中文本/值），避免为空等 antd 关闭动画而付出固定成本。
   - 不得使用固定 `sleep`，不得降低业务断言强度。
4. **以单用例耗时验收。**
   - 连续 5 次运行单文件，每次 4/4；报告中列出每条表单用例耗时，而不仅是文件总耗时。
   - 目标：本机两个表单用例各不超过 3 秒、单文件总耗时不超过 10 秒；若未达到，继续定位，不得直接以 PASS 收尾。
5. **在完整套件中复测。**
   - 除单文件外，实际运行前端全量 `vitest run`，记录 `FxRatesPage.test.tsx` 在完整套件中的总耗时和两个表单用例耗时。CI 慢速环境仍需留出 20 秒余量。
6. **保留业务断言与历史事实。**
   - 指数记法被客户端拦截，且不发送登记请求；
   - 登记请求 `rate` 为字符串、`rateDate` 正确、不含 `attachmentId`；
   - `test-report.md` 新增 `## 10. Revision 12`，`release.md` 新增 `### 5.5 Revision 12`，保留 revision 9/10/11 全部历史失败与修复记录。
