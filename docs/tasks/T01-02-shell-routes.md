# 任务 T01-02：应用壳、导航、路由与 404

本次只实现 SPEC-01 的 T01-02；不实现 API client、权限动作和健康检查逻辑。

## 必读

- `docs/specs/SPEC-01-frontend-foundation/spec.md` 第 9.4、10 节
- `docs/specs/SPEC-01-frontend-foundation/tasks.md` 的 T01-02

## 目标

建立应用壳：左侧导航、顶部栏、内容区、桌面布局，以及 `/`、`/system/health`、通配 404 路由。

## 必须完成

- `src/app/App.tsx`：应用根组件，渲染 RouterProvider。
- `src/app/providers.tsx`：ConfigProvider（中文）+ TanStack QueryClientProvider。
- `src/app/router.tsx`：createBrowserRouter，嵌套 AppLayout。
- `src/app/navigation.tsx`：导航项定义，只包含“概览”和“系统状态”。
- `src/app/layout/AppLayout.tsx`：Ant Design Layout + Sider(约 220px) + Header + Content。
- `src/app/pages/HomePage.tsx`：概览占位页，不含业务数据。
- `src/app/pages/NotFoundPage.tsx`：Ant Design Result 404 + 返回概览按钮。
- `src/app/pages/HealthPage.tsx`：本任务只放健康检查占位内容，T01-05 再实现真实请求。
- 更新 `src/main.tsx`，只负责挂载 App。
- 路由：
  - `/` → HomePage
  - `/system/health` → HealthPage 占位
  - `*` → NotFoundPage
- 导航根据当前路径高亮；点击导航可切换页面。
- 桌面优先：应用最小宽度 1280px；小于 1280px 保持桌面布局并横向滚动，不做移动端折叠。
- 顶部栏显示应用名称；内容区不写业务数据。
- 不修改 `package.json` 依赖；已有依赖足够。

## 范围

只允许修改/新增：

- `frontend/src/main.tsx`
- `frontend/src/app/**`

不得修改 backend、docs、.github、根 compose、frontend 依赖锁。

## 验证

```bash
cd frontend
pnpm lint
pnpm typecheck
pnpm build
pnpm dev --port 5199
```

dev 冒烟：

- `curl -s http://127.0.0.1:5199/` 返回 index.html。
- `curl -s http://127.0.0.1:5199/system/health` 返回 index.html（Vite SPA fallback）。
- `curl -s http://127.0.0.1:5199/not-exist` 返回 index.html。
- 如能用浏览器/无头工具，确认 `/`、`/system/health`、`/not-exist` 分别渲染概览、健康占位、404。

## 提交

```bash
git add frontend/src
git commit -m "feat(frontend): add app shell and routes (T01-02)"
```

## 最终回复

报告：文件、路由行为、验证结果、commit hash、遗留问题。
