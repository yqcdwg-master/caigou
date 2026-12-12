# 任务 T01-06：测试 setup、静态检查与前端 CI

本次只实现 SPEC-01 的 T01-06；不写 README，不实现业务功能。

## 必读

- `docs/specs/SPEC-01-frontend-foundation/spec.md` 第 9.5、10 AC-07 节
- `docs/specs/SPEC-01-frontend-foundation/tasks.md` 的 T01-06

## 目标

建立统一测试环境与 CI 门禁，使干净检出后 `pnpm lint/typecheck/test/build` 可重复通过。

## 必须完成

- 新增 `frontend/src/test/setup.ts`：
  - `import '@testing-library/jest-dom/vitest'`
  - 统一提供 jsdom 缺失的 `ResizeObserver`、`matchMedia` 等测试 polyfill。
  - 不引入生产代码依赖。
- 更新 `frontend/vitest.config.ts`：
  - `setupFiles: ['./src/test/setup.ts']`
  - 保留 jsdom 环境。
- 可清理测试文件中重复的局部 jest-dom/ResizeObserver/matchMedia stub，改为使用全局 setup；不得降低测试覆盖。
- 更新 `frontend/package.json` scripts（如需）：
  - 保留 `lint`、`typecheck`、`test`、`build`。
  - 可增加 `test:watch`，不得引入新依赖。
- 更新 `frontend/eslint.config.js`：
  - 忽略 `dist/`、`coverage/` 等构建产物（如尚未忽略）。
  - 保持 lint 零告警。
- 新增 `.github/workflows/frontend.yml`：
  - 触发：pull_request、push main。
  - Node 22 LTS。
  - 使用固定 pnpm 版本（与 `packageManager` 一致）。
  - `pnpm install --frozen-lockfile`。
  - 依次 `pnpm lint`、`pnpm typecheck`、`pnpm test`、`pnpm build`。
  - 工作目录 `frontend`。
  - 任一步失败阻断。
  - 优先使用 `pnpm/action-setup@v4` + `actions/setup-node@v4` 的稳定组合；如坚持 Corepack，必须确保 CI 可稳定安装固定 pnpm。规格目标是 frozen 可重复安装，不因工具安装方式降低门禁。
- 不修改 backend、docs、根 compose、锁文件。

## 验证

```bash
cd frontend
pnpm install --frozen-lockfile
pnpm lint
pnpm typecheck
pnpm test
pnpm build
```

额外检查：

- `pnpm test` 仍为全部用例通过（当前 41 个，清理 stub 后不得减少断言覆盖）。
- 用 Python `yaml.safe_load` 或等价方式解析 `.github/workflows/frontend.yml`，确认 YAML 合法。
- `git status` 只包含本任务文件。

## 提交

```bash
git add frontend .github/workflows/frontend.yml
git commit -m "ci(frontend): add test setup and CI gate (T01-06)"
```

## 最终回复

报告：修改文件、CI 步骤、测试结果、commit hash、遗留问题。
