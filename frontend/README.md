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
| `VITE_OIDC_AUTHORITY` | `http://localhost:5556/dex` | 开发 Dex issuer / OIDC authority |
| `VITE_OIDC_CLIENT_ID` | `caigou-web` | public client ID，无 client secret |
| `VITE_OIDC_REDIRECT_URI` | `http://localhost:5173/auth/callback` | 必须与 Dex 注册完全一致 |
| `VITE_OIDC_SCOPE` | `openid profile email offline_access federated:id` | 需要刷新令牌时保留 `offline_access`；`federated:id` 让 Dex 返回 `federated_claims`，后端据此映射开发身份 |
| `VITE_OIDC_TOKEN_KIND` | `id_token` | 开发发送 Dex `id_token`；生产按 IdP 约定切换 |
| `VITE_OIDC_POST_LOGOUT_REDIRECT_URI` | 空 | 生产支持 RP-initiated logout 时配置 |

只暴露 `VITE_` 前缀变量给浏览器，禁止把密钥写入前端环境变量。

## 开发登录（Dex）

登录页、callback 和会话管理在 T02-06 实现。当前阶段只验证 Dex 基础设施和手工登录跳转。

启动并检查 discovery：

```bash
# 仓库根目录
docker compose up -d dex
docker compose ps dex
curl -fsS http://localhost:5556/dex/.well-known/openid-configuration
```

开发参数：

| 项 | 值 |
| --- | --- |
| issuer | `http://localhost:5556/dex` |
| client id | `caigou-web`（public client，无 secret） |
| redirect URI | `http://localhost:5173/auth/callback` |
| Dex 登录入口 | `http://localhost:5556/dex` |
| JWKS | `http://localhost:5556/dex/keys` |
| scope | `openid profile email offline_access federated:id` |

开发账号（密码统一为 `password`）：

| 邮箱 | Dex userID（SPEC-02 种子 subject） | 角色 |
| --- | --- | --- |
| `applicant@example.com` | `dev-applicant` | `APPLICANT` |
| `applicant2@example.com` | `dev-applicant-2` | `APPLICANT` |
| `buyer@example.com` | `dev-buyer` | `BUYER` |
| `deptbuyer@example.com` | `dev-dept-buyer` | `BUYER` |
| `manager@example.com` | `dev-manager` | `PURCHASE_MANAGER` |
| `manager2@example.com` | `dev-manager-2` | `PURCHASE_MANAGER` |
| `receiver@example.com` | `dev-receiver` | `RECEIVER` |
| `finance@example.com` | `dev-finance` | `FINANCE_CLERK` |
| `auditor@example.com` | `dev-auditor` | `AUDITOR` |
| `admin@example.com` | `dev-admin` | `ADMIN` |
| `disabled@example.com` | `dev-disabled` | `APPLICANT`（后端种子中停用） |

开发身份映射：Dex 2.41.1 的 `sub` 是 opaque 编码（例如 `dev-admin` 为 `CglkZXYtYWRtaW4SBWxvY2Fs`），不等于上表的 `userID`。前端请求 scope 必须包含 `federated:id`，后端 `dex` 适配器会校验 `id_token.federated_claims.connector_id == "local"`，并使用 `federated_claims.user_id` 映射到 `iam.app_user.subject`；因此 AC-01 的 `user.subject` 为 `dev-admin`。缺少 `federated_claims` 或取值不匹配返回 401 `TOKEN_INVALID`，不得回退到 opaque `sub` 或按邮箱绑定。

生产 `oidc` 模式仍使用标准 `sub` 作为身份键，不使用本开发适配。该映射只用于 Dex 开发环境，不得带入生产。

> `password` 仅限本地开发，禁止共享、预发布或生产使用。生产必须替换为公司 OIDC/SSO，并禁止 Dex 静态密码和开发密钥。

手工验证 Authorization Code + PKCE（不需要先实现登录页）：

```bash
verifier=$(openssl rand -base64 32 | tr '+/' '-_' | tr -d '=')
challenge=$(printf '%s' "$verifier" | openssl dgst -sha256 -binary | openssl base64 -A | tr '+/' '-_' | tr -d '=')
open "http://localhost:5556/dex/auth?client_id=caigou-web&redirect_uri=http%3A%2F%2Flocalhost%3A5173%2Fauth%2Fcallback&response_type=code&scope=openid%20profile%20email%20offline_access%20federated%3Aid&state=dev-state&code_challenge=${challenge}&code_challenge_method=S256"
```

预期：

- 打开 Dex 登录页，使用 `admin@example.com / password` 登录。
- 跳转到 `http://localhost:5173/auth/callback?code=...&state=dev-state`。
- callback 页面在 T02-06 实现，当前出现 404 属预期；URL 必须带 `code` 和 `state`。
- `state` 在真实实现中必须随机生成并校验；`dev-state` 仅用于手工验证。

Dex 的 access token 默认为 opaque，`id_token` 为 JWT；开发环境 API 使用 `id_token`，生产按公司 OIDC 约定切换。

## 页面路由

| 路径 | 页面 |
| --- | --- |
| `/` | 概览占位页 |
| `/system/health` | 系统状态页（存活/就绪检查） |
| 其他任意路径 | 404 页面，可返回概览 |

桌面优先布局，应用最小宽度 1280px；视口更窄时保持桌面布局并横向滚动。

## 后端联调

```bash
# 仓库根目录：启动 PostgreSQL 和 Dex
docker compose up -d postgres dex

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
| Dex discovery 失败或 `5556` 被占用 | issuer 固定为 `http://localhost:5556/dex`；改端口需同步修改 `infra/dex/config.yaml`、后端和前端 OIDC 配置 |
| Dex 登录提示 redirect URI 不匹配 | 确认使用 `http://localhost:5173/auth/callback`，必须与 `infra/dex/config.yaml` 完全一致 |
| 登录后 callback 出现 404 | callback 页面在 T02-06 实现，当前 404 属预期；确认 URL 带 `code` 和 `state` |
