# 返工：修正 API client 的显式 traceId 优先级

只修改 T01-03 范围内的文件：

- `frontend/src/shared/api/client.ts`
- `frontend/src/shared/api/problem.ts`
- 对应测试文件

## 问题

当前 `apiRequest` 的 `requestTraceId` 在检查请求头之前生成。调用方通过 `headers: { 'X-Trace-Id': 'custom' }` 显式传入时，请求头保留了 custom，但网络/超时/无 problem traceId 的错误回退使用了自动生成值，违反 spec“调用方显式传入时以调用方为准”。

同时，problem 响应体的 `traceId` 若为空字符串，应按缺失处理，回退到响应头或请求 traceId。

## 必须完成

1. `client.ts`：
   - 构造 `requestHeaders` 后，按 `explicitTraceId` → 请求头已有 `X-Trace-Id`（非空）→ 自动生成的顺序确定 `requestTraceId`。
   - 若请求头为空字符串，生成并写入非空 trace ID。
2. `problem.ts`：
   - problem 响应体 `traceId` 只有非空字符串才优先；否则回退响应头/请求 traceId。
3. 测试：
   - 调用方仅通过请求头传入 `X-Trace-Id` 时，网络错误对象的 `traceId` 等于该值。
   - problem 响应体 `traceId: ""` 时，回退到响应头。

## 验证

```bash
cd frontend
pnpm lint
pnpm typecheck
pnpm test
pnpm build
```

## 提交

```bash
git add frontend/src/shared
git commit -m "fix(frontend): honor explicit trace id header (T01-03)"
```

最终回复报告改动、测试结果和 commit hash。
