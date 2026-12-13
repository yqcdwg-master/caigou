# 采购系统前端

React 19 + TypeScript + Vite + Ant Design 6 + TanStack Query + React Router 7。

覆盖 SPEC-01 工程基础、SPEC-02 IAM、SPEC-03 基础数据与供应商，以及 SPEC-04 附件和审计前端：Dex OIDC Authorization Code + PKCE 登录、callback、会话续期、路由守卫、`/me` 当前用户、IAM 用户只读查询、`allowedActions` 操作控制、附件组件、审计筛选分页导出和退出。

## 技术栈

- React + TypeScript
- Vite
- Ant Design
- TanStack Query（服务端状态）
- React Router（数据路由）
- `oidc-client-ts` + `react-oidc-context`（Authorization Code + PKCE）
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
| `VITE_OIDC_AUTHORITY` | `http://localhost:5556/dex` | 开发 Dex issuer / OIDC authority |
| `VITE_OIDC_CLIENT_ID` | `caigou-web` | public client ID，无 client secret |
| `VITE_OIDC_REDIRECT_URI` | `http://localhost:5173/auth/callback` | 必须与 Dex 注册完全一致 |
| `VITE_OIDC_SCOPE` | `openid profile email offline_access federated:id` | `federated:id` 让 Dex 返回 `federated_claims`，后端据此映射开发身份 |
| `VITE_OIDC_TOKEN_KIND` | `id_token` | 开发发送 Dex `id_token`；生产按 IdP 约定切换 |
| `VITE_OIDC_POST_LOGOUT_REDIRECT_URI` | 空 | 生产支持 RP-initiated logout 时配置；开发 Dex 不配置 |

只暴露 `VITE_` 前缀变量给浏览器，禁止把密钥写入前端环境变量。

## 开发登录（Dex）

先在仓库根目录启动 PostgreSQL、Dex 和后端（见 `../backend/README.md` 的快速开始），再打开 `http://localhost:5173`。

正常流程：

1. 未登录访问任意业务路径会跳转 `/login`，并把原始站内路径写入 `returnTo`。
2. 点击“登录”，浏览器跳转 Dex。
3. 使用开发账号 `admin@example.com / password` 登录（仅限本地）。
4. Dex 回调 `/auth/callback`，前端用 Authorization Code + PKCE（S256）换取令牌并跳回原路径。
5. 已认证后前端请求 `GET /me`，展示当前用户与 `allowedActions`。

开发参数：

| 项 | 值 |
| --- | --- |
| issuer | `http://localhost:5556/dex` |
| client id | `caigou-web`（public client，无 secret） |
| redirect URI | `http://localhost:5173/auth/callback` |
| JWKS | `http://localhost:5556/dex/keys` |
| scope | `openid profile email offline_access federated:id` |

开发账号列表见 `../backend/README.md`。`password` 仅限本地开发，禁止共享、预发布或生产使用。

### 会话与安全行为

- 令牌、OIDC user 和 state 只存 `sessionStorage`；**禁止写入 `localStorage`**。
- 页面刷新或 access token 即将过期时，使用 refresh token 静默续期；无 refresh token 或刷新失败时清理会话并回登录页，不使用隐藏 iframe 轮询。
- 任意受保护请求返回 **401**：统一 client 清理内存令牌、`sessionStorage` 中 `oidc.*` 和 Query 缓存，路由守卫回到 `/login`。
- **403**：页面使用 `ProblemAlert` 展示 `code`、`detail` 和 `traceId`，不清理会话、不强制退出（账号级 `USER_DISABLED`/`USER_NOT_PROVISIONED` 除外）。
- 退出：清理 `sessionStorage` 中的 OIDC 会话、内存令牌和 TanStack Query 缓存，跳转 `/login`；开发 Dex 不做 RP-initiated logout。
- 权限按钮只读取服务端 `/me.allowedActions`，不根据角色数组自行推断。

## 页面路由

| 路径 | 页面 |
| --- | --- |
| `/login` | 公开登录页 |
| `/auth/callback` | 公开 OIDC 回调页 |
| `/` | 概览占位页（受保护） |
| `/system/health` | 系统状态页（受保护） |
| `/base/suppliers` | 供应商查询页（受保护，需服务端允许） |
| `/base/data/*` | 基础数据查询页（受保护，需服务端允许） |
| `/base/fx-rates` | 手工汇率页（受保护，需服务端允许） |
| `/audit/events` | 审计查询与 CSV 导出页（受保护，需 `audit:read`） |
| `/iam/users` | IAM 用户查询页（受保护，需服务端允许） |
| 其他任意路径 | 受保护 404 页面 |

`/iam/users` 支持分页、`status` 筛选、`q` 搜索和 `displayName/email` 排序。页面不发送 `orgId`/`deptId`，数据范围完全由服务端决定；`iam_user:manage` 仅控制“新建用户”按钮展示，本 Spec 无写接口。

`AttachmentUploader` 和 `AttachmentList` 是嵌入业务页面的可复用组件。上传组件在本地计算 SHA-256，
通过短期 URL 直传对象存储且不附加业务 Bearer token，随后调用完成确认。下载按钮只由
`attachment:download` 控制。`/audit/events` 使用服务端游标翻页，导出按钮只由
`audit:export` 控制；非法游标返回错误时保留上一页结果。

桌面优先布局，应用最小宽度 1280px；视口更窄时保持桌面布局并横向滚动。

## 后端联调

```bash
# 仓库根目录：启动 PostgreSQL 和 Dex
docker compose up -d postgres dex

# backend 目录
cd backend
uv sync --frozen
uv run alembic upgrade head
uv run python -m caigou.cli.bootstrap_iam
CAIGOU_ENVIRONMENT=local uv run python -m caigou.cli.seed_dev
uv run uvicorn caigou.main:app --reload --port 8000
```

- Vite 开发代理：`/api` → `http://localhost:8000`，避免跨域。
- 后端 CORS 默认允许 `http://localhost:5173`。

健康检查预期：

- `GET /api/v1/health/live` → `{"status":"ok","service":"采购系统 MVP","version":"0.1.0"}`
- `GET /api/v1/health/ready` → `{"status":"ok","revision":"20261212_0002"}`（数据库已迁移时）
- 未知路径 → `404`、`application/problem+json`，包含 `code=RESOURCE_NOT_FOUND` 和 `traceId`

## 质量门禁

```bash
cd frontend
pnpm install --frozen-lockfile
pnpm lint
pnpm typecheck
pnpm test
pnpm build
```

- 当前测试共 **31 个文件 / 178 个测试**，使用 MSW，不需要启动后端、Dex 或 MinIO。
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
| 登录后 403 `USER_NOT_PROVISIONED` | 后端未执行 `seed_dev`，或 Dex `federated_claims.user_id` 与种子 `subject` 不一致 |
| 登录后 401 `TOKEN_INVALID` | 确认 scope 含 `federated:id`，且前端 `VITE_OIDC_TOKEN_KIND=id_token` |
| 登录后 `USER_DISABLED` | 该开发账号在种子中为停用状态；改用 `admin@example.com` 等启用账号 |
| 直接访问 `/iam/users` 出现服务器 404 | 生产入口需配置 SPA 回退到 `index.html` |
| 构建提示 chunk 超过 500 kB | 已知优化项（Ant Design 体积），不阻塞本 Spec |
| Dex discovery 失败或 `5556` 被占用 | issuer 固定为 `http://localhost:5556/dex`；改端口需同步修改 `infra/dex/config.yaml`、后端和前端 OIDC 配置 |
| Dex 登录提示 redirect URI 不匹配 | 确认使用 `http://localhost:5173/auth/callback`，必须与 `infra/dex/config.yaml` 完全一致 |
