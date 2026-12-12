# SPEC-01 执行任务

当前基线：

- `frontend/` 已按本 Spec 完成工程搭建、应用壳、基础路由、typed API client、健康检查页和权限动作展示骨架。
- SPEC-00 后端本地验收通过；远端 CI 首跑作为合并/发布门禁。
- SPEC-01 状态为 VERIFYING：本地验收通过，远端 CI 首次运行和浏览器矩阵手工验收待留档，不虚构远端结果。
- 本文件任务 T01-01～T01-07 均已完成，证据见下方执行记录。

规则：

- 每个任务不超过 2 人日。
- 每个任务必须有修改范围和验证方式。
- 任务完成后勾选并记录证据。
- 发现范围外问题，新增任务或新开 Spec，不直接夹带。

| ID | 任务 | 修改范围 | 验证方式 | 人日 | 状态 |
| --- | --- | --- | --- | --- | --- |
| T01-01 | 建立 Vite + React + TypeScript + Ant Design 脚手架并锁定依赖 | `frontend/package.json`、`frontend/pnpm-lock.yaml`、`frontend/.nvmrc`、`frontend/index.html`、`frontend/vite.config.ts`、`frontend/vitest.config.ts`、`frontend/tsconfig*.json`、`frontend/eslint.config.js`、`frontend/.env.example`、`frontend/src/main.tsx` | 干净环境 `corepack enable && pnpm install --frozen-lockfile` 成功；`pnpm dev` 启动；安装前后 `shasum -a 256 pnpm-lock.yaml` 输出一致 | 1.0 | DONE |
| T01-02 | 建立应用壳、左侧导航、桌面布局与基础路由/404 | `frontend/src/app/App.tsx`、`providers.tsx`、`router.tsx`、`navigation.tsx`、`layout/AppLayout.tsx`、`pages/HomePage.tsx`、`pages/NotFoundPage.tsx` | 1280×800 下导航/顶部栏/内容区完整可见；`/`、`/system/health`、未知路径分别正确渲染；导航高亮和 404 返回按钮可用 | 1.0 | DONE |
| T01-03 | 实现 typed API client、超时、`X-Trace-Id` 和 problem+json 错误映射 | `frontend/src/shared/api/client.ts`、`frontend/src/shared/api/client.test.ts`、`frontend/src/shared/api/problem.ts`、`frontend/src/shared/api/problem.test.ts`、`frontend/src/shared/api/types.ts`、`frontend/src/shared/config/env.ts` | 单元测试覆盖：problem 解析、404/503 映射、超时 `REQUEST_TIMEOUT`、网络 `NETWORK_ERROR`、非 JSON 降级、请求头生成与响应头回填 | 1.5 | DONE |
| T01-04 | 建立 `allowedActions` 权限动作展示骨架 | `frontend/src/shared/permissions/allowedActions.ts`、`frontend/src/shared/permissions/allowedActions.test.ts`、`frontend/src/shared/ui/ActionButton.tsx`、`frontend/src/shared/ui/ActionButton.test.tsx` | 单元/组件测试验证：缺失动作默认不渲染；允许时渲染；`mode="disable"` 渲染禁用态和提示；不根据角色或状态推断 | 1.0 | DONE |
| T01-05 | 实现系统状态页、健康检查调用与错误展示 | `frontend/src/shared/api/health.ts`、`frontend/src/app/pages/HealthPage.tsx`、`frontend/src/app/pages/HealthPage.test.tsx`、`frontend/src/shared/ui/ProblemAlert.tsx`、`frontend/src/shared/ui/ProblemAlert.test.tsx`、`frontend/src/test/mocks/`、`frontend/src/test/fixtures/` | MSW 测试覆盖：live/ready 成功展示 revision 和 traceId；ready 503 `NOT_READY`；404 `RESOURCE_NOT_FOUND`；超时/网络失败；重试按钮可再次请求 | 1.5 | DONE |
| T01-06 | 建立测试、静态检查和前端 CI 门禁 | `frontend/src/test/setup.ts`、`frontend/package.json` scripts、`frontend/eslint.config.js`、`.github/workflows/frontend.yml` | `pnpm lint`、`pnpm typecheck`、`pnpm test`、`pnpm build` 全部通过；CI 配置含 frozen 安装和四步门禁，任一步失败阻断 | 1.0 | DONE |
| T01-07 | 补齐前端 README、环境变量和验收证据 | `frontend/README.md`、`docs/specs/SPEC-01-frontend-foundation/tasks.md` | 新成员按 README 完成安装/启动/测试；README 含后端联调、环境变量、故障排查；AC-01～AC-07 证据登记完整 | 0.5 | DONE |

推荐执行顺序：T01-01 → T01-02 → T01-03 → T01-04 → T01-05 → T01-06 → T01-07。

备注：T01-01 执行时仓库已初始化 Git，锁文件一致性使用安装前后 `shasum -a 256 pnpm-lock.yaml` 比对，并确认 `--frozen-lockfile` 安装未修改锁文件。

任务边界说明：

- T01-03 只实现 API 基础设施，不实现业务接口。
- T01-05 只消费 SPEC-00 健康检查，不修改后端。
- T01-06 的 CI 以 `.github/workflows/frontend.yml` 为默认；若公司使用等价流水线，只替换触发和运行载体，不减少门禁步骤。
- 真实登录、角色权限和数据范围不在本 Spec，转入 SPEC-02。

## 执行记录

| 日期 | 任务 | 结果 | 证据 | 备注 |
| --- | --- | --- | --- | --- |
| 2026-12-12 | T01-01 | DONE | `corepack enable`、`pnpm install --frozen-lockfile` 成功；`pnpm lint`、`pnpm typecheck`、`pnpm build` 通过；锁文件前后 SHA-256 一致（`e18eee8c…20a9d288`） | commit `60f553c` |
| 2026-12-12 | T01-02 | DONE | 应用壳、左侧导航、顶部栏、`/`、`/system/health`、通配 404；`pnpm lint/typecheck/build` 通过；dev 下三条路径均返回 index.html | commit `921cddf` |
| 2026-12-12 | T01-03 | DONE | typed API client、problem+json 映射；Vitest 覆盖 404/503、超时、网络失败、非 JSON、空响应体、请求头生成、响应头回填与 traceId 优先级 | commit `a69aeed`；返工 `ce905a5`（显式 `X-Trace-Id` 优先级） |
| 2026-12-12 | T01-04 | DONE | `allowedActions` 与 `ActionButton` hide/disable 行为；权限工具 4 用例、按钮 4 用例通过 | commit `766df80` |
| 2026-12-12 | T01-05 | DONE | 健康检查页、`ProblemAlert`、MSW handlers/fixtures；页面 4 用例（成功、503、404、重试）、告警 2 用例通过 | commit `deb68a8` |
| 2026-12-12 | T01-06 | DONE | 全局测试 setup、eslint ignores、`frontend.yml`；frozen 安装、lint、typecheck、test（41 用例）、build 全部通过；YAML 解析合法 | commit `dc43c2f` |
| 2026-12-12 | T01-07 | DONE | 新增 `frontend/README.md`；SPEC 状态置 VERIFYING；验收命令复跑结果：frozen 安装成功、lint 0 告警、typecheck 通过、test 6 文件/41 用例通过、build 生成 `dist/` | 本次提交 |

遗留项：

- 远端 CI（`.github/workflows/frontend.yml`）尚未首次运行，首次运行记录待仓库推送后留档；不得写成已通过。
- Chrome/Edge/Firefox/Safari 最新两个大版本的浏览器矩阵手工验收待执行。
- 生产构建存在 chunk 超过 500 kB 的告警，属已知性能优化项，不阻塞本 Spec。
- 健康检查成功响应的 traceId 使用前端请求生成值，未读取响应头；如需以响应头为准需扩展 API client。
