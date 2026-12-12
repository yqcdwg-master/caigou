# 任务 T01-03：typed API client 与 problem+json 错误映射

本次只实现 SPEC-01 的 T01-03；不实现健康检查页面、权限动作或业务接口。

## 必读

- `docs/specs/SPEC-01-frontend-foundation/spec.md` 第 6、9.2、9.3 节
- `docs/specs/SPEC-01-frontend-foundation/tasks.md` 的 T01-03

## 目标

在 `frontend/src/shared/` 建立可复用的 typed API client，统一处理 base URL、超时、`X-Trace-Id`、非 2xx problem+json 和网络/解析异常。

## 必须完成

- `src/shared/config/env.ts`：
  - 读取 `VITE_API_BASE_URL`，默认 `/api/v1`。
  - 读取 `VITE_API_TIMEOUT_MS`，默认 `10000`；非法或非正数回退默认值。
- `src/shared/api/types.ts`：
  - `ProblemDetails`、`FieldError`、`ApiErrorKind`、`ApiError`，与 spec 第 6.2 节一致。
- `src/shared/api/problem.ts`：
  - 校验 problem JSON 必需字段。
  - 提供从 Response 解析 problem 的函数，以及非 problem 的降级。
- `src/shared/api/client.ts`：
  - 泛型 `apiRequest<T>(path, options?)`。
  - 自动拼接 base URL 与路径，避免双斜杠。
  - 自动生成 `X-Trace-Id`（crypto.randomUUID，缺失时提供降级）。
  - 允许调用方显式传 trace ID。
  - `AbortController` 超时，映射 `REQUEST_TIMEOUT`。
  - 网络异常映射 `NETWORK_ERROR`。
  - 2xx 返回解析后的 JSON；204/空响应返回 undefined。
  - 非 2xx 解析 `application/problem+json`，映射 `code/status/detail/instance/traceId/fieldErrors/details`。
  - traceId 优先级：problem 响应体 > 响应头 `X-Trace-Id` > 本次请求生成值。
  - 非 JSON/缺少必需字段映射 `INVALID_RESPONSE`；无响应体非 2xx 映射 `UNKNOWN_ERROR`。
- 单元测试：
  - `src/shared/api/problem.test.ts`
  - `src/shared/api/client.test.ts`
  - 覆盖：合法 problem、404、503、超时、网络失败、非 JSON、空响应体、请求头生成、响应头回填、显式 traceId 优先。
- 不新增依赖；使用 Vitest 和 `vi.stubGlobal`/`vi.useFakeTimers` 等已有能力。
- 不实现 `health.ts`，不写页面。

## 范围

只允许修改/新增 `frontend/src/shared/` 下文件。

不得修改 backend、docs、.github、依赖、锁文件或 `src/app/**`。

## 验证

```bash
cd frontend
pnpm lint
pnpm typecheck
pnpm test
pnpm build
```

`pnpm test` 必须实际执行本任务测试并通过，不允许 `--passWithNoTests`。

## 提交

```bash
git add frontend/src/shared
git commit -m "feat(frontend): add typed API client and problem errors (T01-03)"
```

## 最终回复

报告：文件、错误映射规则、测试用例与结果、commit hash、遗留问题。
