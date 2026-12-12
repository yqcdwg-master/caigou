# T02-06：前端 OIDC PKCE 登录、callback 与会话

你是受开发经理管理的员工 agent。本任务实现前端 OIDC Authorization Code + PKCE、登录页、callback、sessionStorage 会话和 API Bearer 注入；路由守卫、`/me`、`allowedActions` 页面留在 T02-07。

## 必读

- `docs/specs/SPEC-02-iam-and-data-scope/spec.md`：§6.1、§9.2～§9.4、AC-01、AC-02、AC-09、AC-10
- `docs/specs/SPEC-02-iam-and-data-scope/tasks.md`：T02-06
- 当前 `frontend/src`
- `frontend/package.json`、`pnpm-lock.yaml`
- `frontend/src/shared/api/client.ts`

## 目标

### 1. 依赖与配置

- 安装并锁定 `oidc-client-ts`、`react-oidc-context`；不要升级无关依赖。
- 新建 `src/app/auth/authConfig.ts`，从 `VITE_OIDC_*` 读取：
  - authority、clientId、redirectUri、scope、tokenKind、postLogoutRedirectUri。
- 使用 Authorization Code + PKCE，public client，无 client secret。
- 明确 `response_type=code`、`code_challenge_method=S256`，禁止隐式流。
- 配置 `sessionStorage` 用户存储，禁止 `localStorage`。
- 禁止隐藏 iframe；续期使用 refresh token，失败或无 refresh token 时重新登录。

### 2. Auth 接入

- 新建 `src/app/auth/AuthProvider.tsx`：包装 `react-oidc-context` 的 Provider 和项目会话上下文，避免业务组件直接依赖 SDK 类型。
- 新建 `src/app/auth/session.ts`：会话清理、returnTo 安全校验（只允许站内路径，拒绝 `//` 和外部 URL）。
- 新建 `src/shared/auth/tokenProvider.ts`：同步读取当前用户令牌，按 `VITE_OIDC_TOKEN_KIND` 选择 `id_token` 或 access token。
- 修改 `src/shared/api/client.ts`：默认注入 `Authorization: Bearer ...`，允许显式跳过；401 清理 OIDC 会话。
- 修改 `src/app/App.tsx`：在 QueryClient 外层接入 OIDC AuthProvider。

### 3. 页面与路由

- 新建 `src/app/pages/LoginPage.tsx`：
  - 未登录显示开发登录入口；
  - 点击 `signinRedirect`，state 保存安全的 `returnTo`；
  - 已登录访问 `/login` 时跳回 returnTo 或 `/`。
- 新建 `src/app/pages/AuthCallbackPage.tsx`：
  - 调用 `signinRedirectCallback`；
  - 成功后跳转安全 returnTo，默认 `/`；
  - 失败显示 problem/错误提示，不泄露令牌或完整 OIDC 响应。
- 修改 `router.tsx` 增加 `/login`、`/auth/callback`；callback 不得包在业务 Layout 中。
- 本任务不实现 `RequireAuth`、`/me`、用户菜单/退出按钮；T02-07 完成。

### 4. 测试

新建/修改：

- `src/test/mocks/oidc.ts`
- `src/app/auth/authConfig.test.ts`
- `src/app/auth/session.test.ts`
- `src/app/pages/LoginPage.test.tsx`
- `src/app/pages/AuthCallbackPage.test.tsx`
- `src/shared/auth/tokenProvider.test.ts`
- `src/shared/api/client.test.ts`

覆盖：

- 配置生成正确 redirect、PKCE、sessionStorage、无 secret。
- 登录发起携带安全 returnTo；恶意 returnTo 回落 `/`。
- callback 成功跳转；失败不泄露敏感信息。
- sessionStorage 有用户/state，localStorage 无令牌和用户信息。
- token kind 选择正确。
- API 自动带 Bearer；401 清理会话。
- 测试必须 mock OIDC，不要求真实 Dex 或浏览器跳转。

## 禁止

- 不在前端根据角色推断权限。
- 不实现 `/me` 查询、路由守卫、IAM 用户页。
- 不修改后端、Compose、Dex、CI。
- 不执行 `git commit` 或 `git push`。

## 验证

```bash
cd frontend
pnpm install --frozen-lockfile
pnpm lint
pnpm typecheck
pnpm test
pnpm build
```

如新增依赖，先执行一次 `pnpm install` 更新锁文件，再执行 frozen 校验；报告实际命令。

## 报告

列出依赖版本、OIDC 配置、sessionStorage 证据、PKCE/state 测试、401 清理、测试结果与遗留风险。
