# 任务 T01-01：建立前端脚手架并锁定依赖

你是受开发经理管理的员工 agent。本次只实现 SPEC-01 的 T01-01，不提前实现 T01-02 及后续任务。

## 必读

- `docs/specs/SPEC-01-frontend-foundation/spec.md` 第 2、9、13、15 节
- `docs/specs/SPEC-01-frontend-foundation/tasks.md` 的 T01-01

## 目标

在 `frontend/` 从零建立 Vite + React + TypeScript + Ant Design 工程骨架，并生成可重复安装的 pnpm 锁文件。

## 必须完成

- 创建 `frontend/package.json`，使用 pnpm，写入 `packageManager` 固定版本（当前本机 pnpm 10.28.2，可用该版本）。
- 安装并在 `package.json` 声明：
  - React、React DOM
  - Ant Design
  - React Router
  - TanStack Query
  - Vite、TypeScript、ESLint、Vitest、Testing Library、user-event、MSW
- 创建 `pnpm-lock.yaml`。
- 创建 `frontend/.nvmrc`，内容为 `22`（CI 目标 Node 22 LTS；本机 Node 24 可用于验证，但不要把本机版本写死到 CI）。
- 创建 `index.html`、`vite.config.ts`、`vitest.config.ts`、`tsconfig*.json`、`eslint.config.js`。
- 创建 `.env.example`，包含 `VITE_API_BASE_URL=/api/v1`、`VITE_API_TIMEOUT_MS=10000`。
- 创建 `src/main.tsx`，只渲染一个最小可启动占位页，不实现应用壳、导航、路由、API client 或业务页面。
- `package.json` scripts 至少包含：`dev`、`build`、`lint`、`typecheck`、`test`。
- Vite 开发代理：`/api` → `http://localhost:8000`。
- 构建输出 `dist/`。
- 不创建 T01-02 及后续的文件（`src/app/*`、`src/shared/*`、mocks、README 等留到后续任务）。

## 范围限制

- 只允许修改/新增 `frontend/` 下文件。
- 不得修改 `backend/`、`docs/`、`.github/`、根 `compose.yaml`。
- 不执行 `git commit` 之外的 Git 写操作；不要 push。
- 不使用 `--dangerously-skip-permissions`。

## 验证

依次执行并记录结果：

```bash
cd frontend
corepack enable
pnpm install --frozen-lockfile
pnpm lint
pnpm typecheck
pnpm build
```

说明：

- 若 `pnpm test` 因尚无测试而退出，保留脚本但不要伪造测试；本次以 lint/typecheck/build 为准。
- 安装前后对 `pnpm-lock.yaml` 执行 `shasum -a 256`，确认 frozen 安装不修改锁文件。

## 提交

验收通过后，只提交本任务文件：

```bash
git add frontend
git commit -m "feat(frontend): scaffold Vite React app (T01-01)"
```

## 最终回复

报告：创建的文件、依赖关键版本、验证命令结果、commit hash、遗留问题。
