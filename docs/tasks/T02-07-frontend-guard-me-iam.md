# T02-07：前端路由守卫、`/me`、allowedActions 与退出

你是受开发经理管理的员工 agent。本任务在 T02-06 的 OIDC 登录基础上实现路由守卫、`/me`、当前用户展示、退出和 IAM 用户查询页。

## 必读

- `docs/specs/SPEC-02-iam-and-data-scope/spec.md`：§6.3～§6.5、§9.2～§9.3、AC-01、AC-09
- `docs/specs/SPEC-02-iam-and-data-scope/tasks.md`：T02-07
- T02-06 的 `AuthProvider.tsx`、`authConfig.ts`、`session.ts`、`tokenProvider.ts`、`client.ts`
- 当前 `AppLayout.tsx`、`router.tsx`、`ActionButton.tsx`、`ProblemAlert.tsx`
- `src/test/mocks/handlers.ts`

## 目标

### 1. Auth 上下文与路由守卫

- 扩展 `app/auth/AuthProvider.tsx`，通过 TanStack Query 请求 `GET /me`：
  - `queryKey: ["me"]`，`retry: false`，`staleTime: 60_000`，仅在已认证时启用。
  - 暴露 `principal`、`allowedActions`、`isAuthenticated`、`login`、`logout`。
  - 不把 OIDC SDK 类型暴露给页面。
- 新建 `app/auth/RequireAuth.tsx`：
  - 初始化中展示 loading；
  - 未登录跳 `/login`，保留完整站内 `returnTo`；
  - 已登录渲染 children。
- `/login`、`/auth/callback` 保持公开；其他业务路由必须受保护。

### 2. Typed API 与页面

- 新建 `shared/api/me.ts`：`GET /me` 类型和请求函数，camelCase 严格匹配 Spec。
- 新建 `shared/api/iamUsers.ts`：列表/详情类型和请求函数。
- 新建 IAM 用户列表页（建议 `/iam/users`）：
  - 使用 TanStack Query 调列表；
  - 分页、status、q、sort 至少支持基本 UI；
  - 403 使用 `ProblemAlert` 展示 code/detail/traceId，不清理会话；
  - 不根据角色推断权限。
- `ActionButton` 接入：
  - 页面必须实际从 `/me.allowedActions` 传入；
  - 使用预留动作 `iam_user:manage` 做展示控制；本 Spec 无写接口，按钮不得伪造写请求，可提示“后续版本提供”。
- 修改 `AppLayout.tsx`：
  - 展示当前用户显示名/邮箱；
  - 退出按钮清本地 OIDC 会话并跳 `/login`；Dex 不做 RP-initiated logout；
  - 增加 IAM 用户导航。
- 401 继续由统一 client 清理会话；路由守卫不得形成登录重定向循环。

### 3. 测试

新增/修改：

- `src/test/fixtures/me.ts`
- `src/test/fixtures/iamUsers.ts`
- `src/test/mocks/handlers.ts`
- `src/app/auth/RequireAuth.test.tsx`
- `src/shared/api/me.test.ts`
- `src/shared/api/iamUsers.test.ts`
- IAM 用户页测试
- `AppLayout` 用户/退出测试

覆盖：

- 未登录访问 `/` 跳 `/login` 且保留 returnTo。
- 已登录 `/me` 成功展示当前用户名。
- `allowedActions` 驱动 `ActionButton` 隐藏/显示；角色字段变化不影响判断。
- 401 清理会话；403 展示 `ProblemAlert` 和 `traceId`。
- IAM 列表分页/筛选、403 页面不崩溃。
- 退出后 sessionStorage 用户清理并跳登录。

## 禁止

- 不实现 IAM 写接口或伪造成功。
- 不修改后端、Compose、Dex、CI。
- 不根据角色数组自行计算权限。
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

## 报告

列出路由保护、`/me` 查询、allowedActions 驱动证据、IAM 页面、退出行为、测试结果与遗留风险。
