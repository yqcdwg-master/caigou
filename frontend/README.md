# 采购系统前端

SPEC-01 建立的前端工程基础：应用壳、基础路由、typed API client、健康检查页与权限动作展示骨架。

## 技术栈

- React + TypeScript
- Vite
- Ant Design
- TanStack Query（服务端状态）
- React Router（数据路由）
- Vitest + Testing Library + MSW（测试）
- pnpm（锁文件提交，支持 frozen 安装）

## 前置条件

- Node.js 22 LTS（仓库 `frontend/.nvmrc` 为 `22`；本机 Node 24 也可用于本地验证）
- pnpm `10.28.2`（与 `package.json` 的 `packageManager` 一致）
  - 通过 Corepack 启用：`corepack enable`
  - CI 使用 `pnpm/action-setup@v4` 安装同一版本

## 安装与启动

```bash
cd frontend
corepack enable
pnpm install --frozen-lockfile
pnpm dev
```

默认开发地址：`http://localhost:5173`。

常用脚本：

| 命令 | 说明 |
| --- | --- |
| `pnpm dev` | 启动 Vite 开发服务器 |
| `pnpm build` | `tsc -b && vite build`，产物输出 `dist/` |
| `pnpm lint` | ESLint（零告警门禁） |
| `pnpm typecheck` | TypeScript 严格类型检查 |
| `pnpm test` | Vitest 单次运行（MSW，无需后端） |
| `pnpm test:watch` | Vitest 监视模式 |

## 环境变量

复制 `.env.example` 为 `.env.local`（`.env.local` 不提交）：

| 变量 | 默认值 | 说明 |
| --- | --- | --- |
| `VITE_API_BASE_URL` | `/api/v1` | API 基础路径，开发经 Vite 代理到后端 |
| `VITE_API_TIMEOUT_MS` | `10000` | 单请求超时毫秒数；空、非法或非正数回退默认值 |

只暴露 `VITE_` 前缀变量给浏览器，禁止把密钥写入前端环境变量。

## 页面路由

| 路径 | 页面 |
| --- | --- |
| `/` | 概览占位页 |
| `/system/health` | 系统状态页（存活/就绪检查） |
| 其他任意路径 | 404 页面，可返回概览 |

桌面优先布局，应用最小宽度 1280px；视口更窄时保持桌面布局并横向滚动。

## 后端联调

```bash
# 仓库根目录：启动 PostgreSQL
docker compose up -d postgres

# backend 目录
cd backend
uv sync --frozen
uv run alembic upgrade head
uv run uvicorn caigou.main:app --reload --port 8000
```

如后端需要环境变量，可将 `backend/.env.example` 复制为 `backend/.env`。

- Vite 开发代理：`/api` → `http://localhost:8000`，避免跨域。
- 后端 CORS 默认允许 `http://localhost:5173`。

健康检查预期：

- `GET /api/v1/health/live` → `{"status":"ok","service":"采购系统 MVP","version":"0.1.0"}`
- `GET /api/v1/health/ready` → `{"status":"ok","revision":"20261212_0001"}`（数据库已迁移时）
- 未知路径 → `404`、`application/problem+json`，包含 `code=RESOURCE_NOT_FOUND` 和 `traceId`

```bash
curl -s http://localhost:8000/api/v1/health/live
curl -s http://localhost:8000/api/v1/health/ready
curl -si http://localhost:8000/api/v1/not-exist
```

## 质量门禁

```bash
cd frontend
pnpm lint
pnpm typecheck
pnpm test
pnpm build
```

- 当前测试共 **41 个**，使用 MSW，不需要启动后端。
- 四步全部通过方视为本地验收通过。

## CI

`.github/workflows/frontend.yml`：

- 触发：`pull_request`、`push` 到 `main`
- Node 22 LTS，pnpm `10.28.2`（`pnpm/action-setup@v4`）
- `pnpm install --frozen-lockfile`
- 依次执行 `pnpm lint`、`pnpm typecheck`、`pnpm test`、`pnpm build`
- 任一步失败阻断合并

## 故障排查

| 现象 | 处理 |
| --- | --- |
| 5173 端口被占用 | 停止占用进程，或 `pnpm dev --port <端口>`；后端代理目标仍为 8000 |
| 健康检查报 `NETWORK_ERROR` | 确认后端已在 `http://localhost:8000` 启动，且 PostgreSQL 可用 |
| 就绪检查返回 `NOT_READY` | 数据库未迁移或不可用；在 `backend` 执行 `uv run alembic upgrade head` 后重试 |
| 直接访问 `/system/health` 出现服务器 404 | 生产入口需配置 SPA 回退到 `index.html` |
| 构建提示 chunk 超过 500 kB | 已知优化项（Ant Design 体积），不阻塞本 Spec |
