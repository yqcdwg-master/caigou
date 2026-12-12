# SPEC-01 执行任务

当前基线：

- 仓库尚无 `frontend/` 目录，本 Spec 从零建立前端工程。
- SPEC-00 后端本地验收通过；远端 CI 首跑作为合并/发布门禁，不阻塞本 Spec 本地实现，且不得写成远端 CI 已通过。前端实现可在本地联调，但不虚构远端 CI 已完成。
- SPEC-01 状态为 READY。
- 本文件只定义任务，尚未开始实现；执行记录初始为 TODO。

规则：

- 每个任务不超过 2 人日。
- 每个任务必须有修改范围和验证方式。
- 任务完成后勾选并记录证据。
- 发现范围外问题，新增任务或新开 Spec，不直接夹带。

| ID | 任务 | 修改范围 | 验证方式 | 人日 | 状态 |
| --- | --- | --- | --- | --- | --- |
| T01-01 | 建立 Vite + React + TypeScript + Ant Design 脚手架并锁定依赖 | `frontend/package.json`、`frontend/pnpm-lock.yaml`、`frontend/.nvmrc`、`frontend/index.html`、`frontend/vite.config.ts`、`frontend/vitest.config.ts`、`frontend/tsconfig*.json`、`frontend/eslint.config.js`、`frontend/.env.example`、`frontend/src/main.tsx` | 干净环境 `corepack enable && pnpm install --frozen-lockfile` 成功；`pnpm dev` 启动；安装前后 `shasum -a 256 pnpm-lock.yaml` 输出一致 | 1.0 | TODO |
| T01-02 | 建立应用壳、左侧导航、桌面布局与基础路由/404 | `frontend/src/app/App.tsx`、`providers.tsx`、`router.tsx`、`navigation.tsx`、`layout/AppLayout.tsx`、`pages/HomePage.tsx`、`pages/NotFoundPage.tsx` | 1280×800 下导航/顶部栏/内容区完整可见；`/`、`/system/health`、未知路径分别正确渲染；导航高亮和 404 返回按钮可用 | 1.0 | TODO |
| T01-03 | 实现 typed API client、超时、`X-Trace-Id` 和 problem+json 错误映射 | `frontend/src/shared/api/client.ts`、`frontend/src/shared/api/client.test.ts`、`frontend/src/shared/api/problem.ts`、`frontend/src/shared/api/problem.test.ts`、`frontend/src/shared/api/types.ts`、`frontend/src/shared/config/env.ts` | 单元测试覆盖：problem 解析、404/503 映射、超时 `REQUEST_TIMEOUT`、网络 `NETWORK_ERROR`、非 JSON 降级、请求头生成与响应头回填 | 1.5 | TODO |
| T01-04 | 建立 `allowedActions` 权限动作展示骨架 | `frontend/src/shared/permissions/allowedActions.ts`、`frontend/src/shared/permissions/allowedActions.test.ts`、`frontend/src/shared/ui/ActionButton.tsx`、`frontend/src/shared/ui/ActionButton.test.tsx` | 单元/组件测试验证：缺失动作默认不渲染；允许时渲染；`mode="disable"` 渲染禁用态和提示；不根据角色或状态推断 | 1.0 | TODO |
| T01-05 | 实现系统状态页、健康检查调用与错误展示 | `frontend/src/shared/api/health.ts`、`frontend/src/app/pages/HealthPage.tsx`、`frontend/src/app/pages/HealthPage.test.tsx`、`frontend/src/shared/ui/ProblemAlert.tsx`、`frontend/src/shared/ui/ProblemAlert.test.tsx`、`frontend/src/test/mocks/`、`frontend/src/test/fixtures/` | MSW 测试覆盖：live/ready 成功展示 revision 和 traceId；ready 503 `NOT_READY`；404 `RESOURCE_NOT_FOUND`；超时/网络失败；重试按钮可再次请求 | 1.5 | TODO |
| T01-06 | 建立测试、静态检查和前端 CI 门禁 | `frontend/src/test/setup.ts`、`frontend/package.json` scripts、`frontend/eslint.config.js`、`.github/workflows/frontend.yml` | `pnpm lint`、`pnpm typecheck`、`pnpm test`、`pnpm build` 全部通过；CI 配置含 frozen 安装和四步门禁，任一步失败阻断 | 1.0 | TODO |
| T01-07 | 补齐前端 README、环境变量和验收证据 | `frontend/README.md`、`docs/specs/SPEC-01-frontend-foundation/tasks.md` | 新成员按 README 完成安装/启动/测试；README 含后端联调、环境变量、故障排查；AC-01～AC-07 证据登记完整 | 0.5 | TODO |

推荐执行顺序：T01-01 → T01-02 → T01-03 → T01-04 → T01-05 → T01-06 → T01-07。

备注：当前仓库尚未初始化 Git，T01-01 的锁文件一致性使用安装前后 `shasum -a 256 pnpm-lock.yaml` 比对；仓库初始化 Git 后可改用 `git diff --exit-code pnpm-lock.yaml`。

任务边界说明：

- T01-03 只实现 API 基础设施，不实现业务接口。
- T01-05 只消费 SPEC-00 健康检查，不修改后端。
- T01-06 的 CI 以 `.github/workflows/frontend.yml` 为默认；若公司使用等价流水线，只替换触发和运行载体，不减少门禁步骤。
- 真实登录、角色权限和数据范围不在本 Spec，转入 SPEC-02。

## 执行记录

| 日期 | 任务 | 结果 | 证据 | 备注 |
| --- | --- | --- | --- | --- |
| 待填写 | T01-01～T01-07 | TODO | 待填写 | 实现尚未开始；完成后逐项记录命令输出和截图 |
