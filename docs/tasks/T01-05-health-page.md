# 任务 T01-05：系统状态页与健康检查

本次只实现 SPEC-01 的 T01-05；不实现业务页面、登录或权限接口。

## 必读

- `docs/specs/SPEC-01-frontend-foundation/spec.md` 第 6、9.4、10 节
- `docs/specs/SPEC-01-frontend-foundation/tasks.md` 的 T01-05

## 目标

把 `/system/health` 占位页替换为真实健康检查页面：调用 `/health/live` 和 `/health/ready`，展示成功状态、revision、traceId；失败时用 `ProblemAlert` 展示 problem 错误并支持重试。

## 必须完成

- `src/shared/api/health.ts`：
  - `HealthLiveResponse`、`HealthReadyResponse` 类型。
  - `getHealthLive()`、`getHealthReady()`，使用 `apiRequest`。
- `src/shared/ui/ProblemAlert.tsx`：
  - 展示 title、HTTP status、code、detail、instance、traceId、fieldErrors（如有）。
  - traceId 可见，便于按追踪 ID 查日志。
- `src/app/pages/HealthPage.tsx`：
  - 使用 TanStack Query 分别请求 live/ready。
  - 成功：展示服务状态、版本、revision、traceId。
  - 失败：展示 ProblemAlert，不崩溃、不产生未处理 Promise rejection。
  - 重试按钮触发重新请求。
  - 页面标题、说明清晰，不展示内部连接串。
- `src/test/mocks/handlers.ts`、`server.ts`：MSW v2 handlers，覆盖健康检查成功和错误。
- `src/test/fixtures/health.ts`、`problem.ts`：可复用响应样例。
- 测试：
  - `src/app/pages/HealthPage.test.tsx`
  - `src/shared/ui/ProblemAlert.test.tsx`
  - 覆盖：live/ready 成功展示 revision 和 traceId；ready 503 `NOT_READY`；404 `RESOURCE_NOT_FOUND`；重试按钮再次请求。
  - timeout/network 已在 T01-03 client 测试覆盖，本任务不重复造轮子。

## 允许的集成调整

为了让错误快速展示、避免默认自动重试拖慢页面，可修改 `src/app/providers.tsx`，为 QueryClient 设置合理的 `defaultOptions`（例如健康检查类查询 `retry: false`，重试由按钮触发）。不要扩大到其他页面。

## 范围

只允许修改/新增：

- `frontend/src/shared/api/health.ts`
- `frontend/src/shared/ui/ProblemAlert.tsx`
- `frontend/src/shared/ui/ProblemAlert.test.tsx`
- `frontend/src/app/pages/HealthPage.tsx`
- `frontend/src/app/pages/HealthPage.test.tsx`
- `frontend/src/app/providers.tsx`（仅 QueryClient 默认参数）
- `frontend/src/test/**`

不得修改 backend、docs、.github、依赖、锁文件、路由或其他页面。

## 验证

```bash
cd frontend
pnpm lint
pnpm typecheck
pnpm test
pnpm build
```

如后端已启动，可额外用 `pnpm dev` 手工验证，但自动化验收以 MSW 测试为准。

## 提交

```bash
git add frontend/src
git commit -m "feat(frontend): add health status page (T01-05)"
```

## 最终回复

报告：文件、页面状态、测试用例与结果、commit hash、遗留问题。
