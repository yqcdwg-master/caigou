# 返工：修正 SPEC-01 规格

经理已验收上一版，规格整体可用，但需修正以下 3 点。只允许修改：

- `docs/specs/SPEC-01-frontend-foundation/spec.md`
- `docs/specs/SPEC-01-frontend-foundation/tasks.md`

不要修改其他文件，不要开始实现前端代码。

## 返工项

1. 当前仓库尚未初始化 Git。删除 T01-01 验证中对 `git diff --exit-code pnpm-lock.yaml` 的硬依赖，改为安装前后对锁文件做 SHA-256 校验（例如 `shasum -a 256`），并在任务备注中说明“仓库初始化 Git 后可改用 git diff”。
2. T01-03、T01-04、T01-05 的“修改范围”必须包含对应测试文件路径，不能只写源码文件。请给出与目录结构一致的测试文件，例如：
   - `frontend/src/shared/api/client.test.ts`
   - `frontend/src/shared/api/problem.test.ts`
   - `frontend/src/shared/permissions/allowedActions.test.ts`
   - `frontend/src/shared/ui/ActionButton.test.tsx`
   - `frontend/src/app/pages/HealthPage.test.tsx`
   可调整命名，但测试文件必须列入修改范围。
3. 将 `spec.md` 状态改为 `READY`，并在依赖说明中增加经理决策记录：
   - SPEC-00 本地验收已通过；
   - 远端 CI 首跑作为合并/发布门禁；
   - 该门禁不阻塞 SPEC-01 本地实现；
   - 不得写成远端 CI 已通过。

## 验收

- 只改两个文件。
- 三项全部落实。
- 最终回复列出改动位置和仍存在的待确认项。
