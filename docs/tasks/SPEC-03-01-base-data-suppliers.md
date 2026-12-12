# 任务契约：SPEC-03-01 基础数据与供应商前端实现

你是受开发经理管理的 Dev Claude Code 员工。只在已批准技术方案内实现前端页面、API client 和测试；后端已完成，不修改后端、需求、设计或其他角色产物。

<!--
task_id = "SPEC-03-01"
title = "基础数据与供应商前端实现"
spec = "SPEC-03-base-data-and-suppliers"
role = "dev"
phase = "implementation"
revision = 4
created_at = "2026-12-12"
updated_at = "2026-12-12"
manager = "codex"
base_branch = "main"
allowed_paths = [
  "docs/delivery/SPEC-03-01/implementation.md",
  "frontend/src/",
]
forbidden_paths = [
  "backend/",
  ".github/",
  "docs/tasks/",
  "docs/specs/",
  "docs/development/",
  "docs/delivery/SPEC-03-01/requirements.md",
  "docs/delivery/SPEC-03-01/design.md",
  "docs/delivery/SPEC-03-01/code-review.md",
  "docs/delivery/SPEC-03-01/test-report.md",
  "docs/delivery/SPEC-03-01/release.md",
  "tools/agent_bridge/",
]
depends_on = ["SPEC-02"]
allowed_tools = [
  "Read",
  "Write",
  "Edit",
  "Glob",
  "Grep",
  "Bash(pnpm:*)",
  "Bash(git status:*)",
  "Bash(git diff:*)",
  "Bash(rg:*)",
  "Bash(python3:*)",
]
timeout_seconds = 5400
verification = [
  "cd frontend && pnpm lint",
  "cd frontend && pnpm typecheck",
  "cd frontend && pnpm test",
  "cd frontend && pnpm build",
]
-->

## 背景

后端实现已由 `c733237` 发布，包含供应商、基础数据、手工汇率、权限和审计 API。用户已确认需求与技术方案：

- 需求 SHA-256：`3bac93e330f717be2ddce50f983ff43abef2b98772f415b120d4ffcc8cf9120f`
- 设计 SHA-256：`df0051ae32211ce18b91515fd6b41e4853bea471af92062da564b0a2d6a9f947`

本任务补齐 SPEC-03 前端垂直切片，并把结果追加到 `implementation.md`。

## 目标

严格按 `design.md` §6 实现：

1. 类型化 API client：供应商、基础数据、手工汇率；金额/汇率保持字符串。
2. `/base/suppliers` 列表：关键词、状态、分页/排序、同步时间、状态文字风险、详情联系人。
3. `/base/suppliers/import`：JSON 文件/粘贴、成功计数/警告、422 逐行错误、整批未写入提示。
4. `/base/data/{categories|uoms|currencies|delivery-locations}` 通用查询维护页。
5. `/base/fx-rates` 查询/登记页，汇率字符串校验，附件不展示。
6. `navigationItems` 动作过滤、`RequireAction` 路由守卫和 `ForbiddenPage`。
7. `allowedActions` 驱动所有写按钮；不按角色名推断。
8. ETag/If-Match、409 刷新、403/404/422 problem+json 与 traceId 展示。
9. MSW fixtures/handlers 和页面/API/守卫测试；不降低既有测试。
10. 追加 `implementation.md` 的前端修改、实际验证、偏差和风险。

## 已确认口径

- 供应商全局共享；类别和交付地点按组织范围，前端不得传参数扩大范围。
- 基础数据维护仅 `base_data:manage`；采购员、采购负责人和审计只读。
- 汇率登记使用 `fx_rate:register`，由采购员执行。
- 供应商状态为 `ACTIVE/INACTIVE/BLACKLISTED`，页面必须显示文字风险说明。
- 汇率依据附件不实现，页面不得展示上传控件或发送 `attachmentId`。
- 令牌仍只存于 `sessionStorage`，不得写入 `localStorage`。

## 必读

- `AGENTS.md`
- `docs/delivery/SPEC-03-01/requirements.md`
- `docs/delivery/SPEC-03-01/design.md` §3、§4、§6、§7
- `docs/delivery/SPEC-03-01/implementation.md`
- `frontend/src/app/router.tsx`、`navigation.tsx`、`layout/AppLayout.tsx`
- `frontend/src/app/auth/RequireAuth.tsx`、`shared/permissions/`、`shared/ui/`
- `frontend/src/shared/api/client.ts`、`problem.ts`、`iamUsers.ts`
- `frontend/src/app/pages/IamUsersPage.tsx` 及其测试、MSW handlers
- 后端 `backend/src/caigou/api/{suppliers,base_data,fx_rates}.py` 的实际响应契约

## 交付物

- `frontend/src/` 内新增/修改的 API client、页面、路由、导航、守卫、fixtures/handlers 和测试。
- `docs/delivery/SPEC-03-01/implementation.md` 追加前端实现与四条 verification 的实际结果。

## 禁止事项

- 不修改后端、迁移、需求、设计、任务契约、Spec、workflow、bridge 或交付元数据；bridge 会自动维护 `manifest.toml`/`approvals.toml`，不得手工编辑。
- 不新增第三方依赖，除非先停止并报告；当前依赖已足够。
- 不使用 `InputNumber`、`Number()`、`parseFloat` 处理汇率；不把令牌写入 `localStorage`。
- 不硬编码角色名推断动作；不出示附件上传或供应商门户入口。
- 不实现询价、报价、申请、案件、订单等下游页面。
- 不声称未执行的验证通过；不得用空测试或空断言冒充完成。
- 不自行 commit/push/merge/force push。

## 验证

实际执行元数据中的四条命令。若 worktree 的 `node_modules` 缺失，可使用 `pnpm install --frozen-lockfile`，不得修改依赖版本。失败时附完整摘要。

额外人工自检：

- 供应商三种状态均显示明确文字，不仅依赖颜色；
- 无权限用户看不到对应菜单/按钮，并能直接访问 URL 时看到禁用页；
- 422 导入错误表显示行号、字段和原因；
- 409 版本冲突会刷新详情，不静默覆盖；
- 任何汇率展示/提交均为字符串。

## 报告格式

用中文报告：

1. 任务号与 revision。
2. 状态：完成 / 阻塞 / 失败。
3. 修改文件清单。
4. 页面、路由、API client、权限与错误处理摘要。
5. 实际执行的验证命令和通过数量。
6. 与已批准设计的偏差及原因。
7. 未解决问题与风险。
