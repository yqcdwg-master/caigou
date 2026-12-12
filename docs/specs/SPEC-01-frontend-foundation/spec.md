# SPEC-01 前端工程基础

| 项目 | 内容 |
| --- | --- |
| Spec 编号 | SPEC-01 |
| 状态 | VERIFYING（本地验收通过；远端 CI 首跑与浏览器矩阵手工验收待留档） |
| 负责人 | 前端 |
| 目标完成日 | 待排期 |
| 预计人日 | 7.5，必须小于等于 10 |
| 上游任务 | E01-01 前端部分 |
| 依赖 Spec | SPEC-00（本地验收通过；远端 CI 首跑作为合并/发布门禁，不阻塞本 Spec 本地实现） |
| 被依赖 Spec | SPEC-02、SPEC-03 及后续业务前端 |

## 1. 结果

新成员可以按 `frontend/README.md` 重复安装依赖并启动 React/TypeScript 应用壳，看到左侧导航、顶部栏和基础路由；访问不存在的路径会得到 404 页面；系统状态页通过 typed API client 调用后端 `/api/v1/health/live` 和 `/api/v1/health/ready`，成功时展示服务状态和追踪 ID，失败时把 `application/problem+json` 解析为统一错误对象并展示 `code`、`status`、`detail` 和 `traceId`。

本 Spec 完成后，后续业务 Spec 不再搭建前端工程基础设施，直接使用本 Spec 的应用壳、路由、API client、错误映射和权限动作展示工具。

依赖状态说明：

- SPEC-00 已完成本地验收：`uv sync --frozen`、Ruff、mypy、pytest（6 passed）和 Alembic upgrade/downgrade/upgrade 均通过。
- 经理决策（2026-12-12）：SPEC-01 状态置 READY，可在 SPEC-00 本地验收通过的基础上开始实现。
- SPEC-00 远端 CI 首跑作为合并/发布门禁，该门禁不阻塞 SPEC-01 本地实现；首次运行记录待仓库建立后补充。
- **不得写成远端 CI 已通过**；本 Spec 不虚构远端 CI 结果。
- 本 Spec 的前端 CI 同样在实现完成后首次远端运行，规格阶段只定义门禁内容。

## 2. 范围

- 建立 `frontend/` 工程骨架：Vite + React + TypeScript + Ant Design。
- 锁定依赖并生成锁文件，支持可重复、不可漂移的安装。
- 建立应用壳：左侧导航、顶部栏、内容区、桌面优先布局，最小适配宽度 1280px。
- 建立基础路由：概览页、系统状态页、通配 404 页面。
- 建立 typed API client：
  - 读取 `VITE_API_BASE_URL` 和 `VITE_API_TIMEOUT_MS`。
  - 每个请求自动生成并携带 `X-Trace-Id`，优先读取响应头中的 `X-Trace-Id`。
  - 使用 `AbortController` 实现超时。
  - 将 `application/problem+json` 映射为统一 `ApiError`，覆盖 `code`、`status`、`detail`、`instance`、`traceId`、`fieldErrors`、`details`。
  - 覆盖网络失败、超时、非 JSON 响应和无响应体的降级错误。
- 建立服务端 `allowedActions` 驱动的权限动作展示骨架：
  - 只提供展示层隐藏/禁用工具。
  - 不做角色判断、数据范围判断或真实鉴权。
- 建立测试与质量门禁：
  - Vitest + Testing Library + MSW（网络层 mock）。
  - ESLint、TypeScript typecheck、生产构建。
  - 前端 CI 与 `frontend/README.md`。
- 覆盖异常流程：后端 404、后端 503（如就绪检查 `NOT_READY`）、请求超时、未知路由。
- 覆盖 NFR-010：桌面最小 1280px；浏览器最新两个大版本手工验收。
- 覆盖 NFR-011 的前端约束：API 访问和领域数据只通过 typed client，页面不直接拼接请求，领域逻辑不依赖具体页面框架；本 Spec 只建立工程边界，不实现领域模块。

## 3. 非目标

- 不实现采购申请、材料审核、案件、询价、报价、授标、订单、验收、财务、关闭、审计查询等业务页面和业务逻辑。
- 不实现真实 OIDC/SSO 登录、令牌刷新、用户信息、角色权限和数据范围；这些在 SPEC-02 实现。
- 不修改后端 API、数据库、根 Compose 或现有 Spec。
- 不接入 S3/MinIO、Outbox Worker、通知、导出。
- 不做移动端 App、移动端响应式布局或小于 1280px 的完整适配。
- 不引入表单库、复杂表单状态管理或业务表格方案；首个业务表单 Spec（预期 SPEC-06）再决策。
- 不引入金额/汇率计算库；本 Spec 无金额计算，只记录"禁止 `Number` 直接计算 decimal"的规则。
- 不做 E2E/Playwright 测试、可视化回归、性能压测。
- 不新增业务规则；文档冲突进入"待确认项"。

## 4. 业务规则

| 编号 | 规则 | 来源 |
| --- | --- | --- |
| BR-01 | 权限动作由服务端 `allowedActions` 驱动，前端只负责展示和防误操作，不作为安全边界。 | docs/06 第 14.3 节 |
| BR-02 | 前端请求必须携带追踪 ID，并与后端日志、审计保持一致。 | docs/06 第 6.1、13.6 节 |
| BR-03 | 金额、数量和汇率在 TypeScript 端使用十进制字符串或专用 decimal 工具，禁止直接转为 IEEE 754 浮点数参与计算。 | docs/06 第 6.1、14.3 节 |
| BR-04 | 页面只调用 typed API client；`features/*` 按业务域组织，共享 UI 放 `shared/ui`。 | docs/06 第 14.3 节 |
| BR-05 | 核心流程支持浏览器最新两个大版本，桌面端最小适配宽度 1280px。 | docs/01 NFR-010 |
| BR-06 | 核心领域模块不得依赖特定页面框架；API 类型、数据转换和权限动作类型保持与 React 组件解耦。 | docs/01 NFR-011、docs/06 第 14.3 节 |

本 Spec 不新增业务规则。权限动作编码、健康检查路径等未明确定义项记录在"待确认项"。

## 5. 数据变化

| 项 | 内容 |
| --- | --- |
| 新增/修改表 | 无 |
| 字段和约束 | 无 |
| Alembic revision | 无 |
| 历史数据 | 不涉及 |

前端只读取后端健康检查，不写数据库。环境变量和构建产物不属于业务数据。

## 6. API 变化

本 Spec 不新增或修改后端 API，只消费 SPEC-00 已有的健康检查。

| 方法 | 路径 | 说明 | 幂等 | 并发 |
| --- | --- | --- | --- | --- |
| `GET` | `/api/v1/health/live` | 进程存活检查，返回 `status`、`service`、`version` | 是 | 无 |
| `GET` | `/api/v1/health/ready` | 数据库和迁移版本检查，返回 `status`、`revision`；未就绪返回 503 | 是 | 无 |

说明：docs/06 第 13.4 节使用部署相对路径 `/health/live`、`/health/ready`；后端 SPEC-00 实际实现为 `/api/v1/health/live`、`/api/v1/health/ready`。本 Spec 以已实现的后端为准，路径差异记录为待确认项。

### 6.1 响应头与追踪

- 每个前端请求自动携带 `X-Trace-Id`，值为 `crypto.randomUUID()` 生成的 UUID；调用方显式传入时以调用方为准。
- 后端所有响应返回 `X-Trace-Id`。
- `ApiError.traceId` 取值优先级：problem 响应体 `traceId` > 响应头 `X-Trace-Id` > 本次请求生成值。
- UI 必须展示错误追踪 ID，便于按 `traceId` 查询后端日志。

### 6.2 错误契约

所有非 2xx 响应按 `application/problem+json` 解析：

```ts
export interface ProblemDetails {
  type: string;
  title: string;
  status: number;
  code: string;
  detail?: string;
  instance?: string;
  traceId?: string;
  fieldErrors?: FieldError[];
  details?: Record<string, unknown>;
}

export interface FieldError {
  field: string;
  message: string;
  code?: string;
}

export type ApiErrorKind = "problem" | "timeout" | "network" | "invalid-response";

export interface ApiError {
  kind: ApiErrorKind;
  status: number;          // 超时/网络失败时为 0
  code: string;            // 如 RESOURCE_NOT_FOUND、NOT_READY、REQUEST_TIMEOUT、NETWORK_ERROR
  title: string;
  detail?: string;
  instance?: string;
  traceId: string;
  fieldErrors?: FieldError[];
  details?: Record<string, unknown>;
  cause?: unknown;
}
```

错误映射规则：

| 场景 | `kind` | `status` | `code` |
| --- | --- | --- | --- |
| 合法 problem+json 响应 | `problem` | 响应状态码 | 响应体 `code` |
| 超时（AbortController 触发） | `timeout` | `0` | `REQUEST_TIMEOUT` |
| 网络失败、DNS、连接拒绝 | `network` | `0` | `NETWORK_ERROR` |
| 非 JSON、缺少必需字段或无法解析 | `invalid-response` | 响应状态码或 `0` | `INVALID_RESPONSE` |
| 无响应体但状态码非 2xx | `invalid-response` | 响应状态码 | `UNKNOWN_ERROR` |

本 Spec 至少验证以下后端错误：

- `404 RESOURCE_NOT_FOUND`：请求不存在路径。
- `503 NOT_READY`：数据库未迁移或不可用，就绪检查失败。

后端完整错误码基线见 docs/06 第 6.4 节；前端不得自行发明业务错误码。

## 7. 权限与数据范围

| 动作 | 角色 | 数据范围 | 额外限制 |
| --- | --- | --- | --- |
| 访问应用壳和系统状态页 | 本 Spec 无真实身份 | 仅公共工程页面 | 不展示业务数据 |
| 展示动作按钮 | 服务端 `allowedActions` | 由服务端返回的当前对象动作集合 | 前端只做隐藏/禁用，不做鉴权 |
| 调用受保护业务 API | 非本 Spec | 非本 Spec | SPEC-02 实现 |
| 越权访问 | 非本 Spec | 非本 Spec | 后端返回 403，前端展示 problem 错误 |

### 7.1 权限动作类型

```ts
/** 服务端返回的动作编码，本 Spec 视为不透明字符串，不硬编码业务动作。 */
export type AllowedAction = string;

export interface ActionGate {
  allowedActions: readonly AllowedAction[];
  isAllowed: (action: AllowedAction) => boolean;
}
```

展示组件契约：

```ts
export interface ActionButtonProps {
  action: AllowedAction;
  allowedActions: readonly AllowedAction[];
  /** 默认 hide：不在 allowedActions 时不渲染。disable：渲染为禁用并显示提示。 */
  mode?: "hide" | "disable";
  children: React.ReactNode;
  onClick?: React.MouseEventHandler<HTMLElement>;
}
```

规则：

- 服务端未返回的动作视为不允许，禁止前端根据角色、状态或页面自行推断。
- `mode="hide"` 为默认；需要解释"为什么不能操作"时使用 `mode="disable"`。
- 禁用态提示只说明"当前操作不可用"，不臆造业务原因。
- 即使动作被展示，真实拒绝仍以后端 403/409 为准，并通过统一 problem 错误展示。
- `allowedActions` 的元素编码格式尚未在 docs/06 或 OpenAPI 中定义，本 Spec 按 opaque string 透传；测试使用示例值，不构成业务约定。

## 8. 审计、事件与通知

- 审计动作：本 Spec 无业务写操作，不产生业务审计。
- 案件事件：不涉及。
- Outbox 事件：不涉及。
- 通知：不涉及。
- 追踪：前端所有 API 请求携带 `X-Trace-Id`，错误界面展示 `traceId`；不记录令牌、密码、附件正文等敏感数据。

## 9. 文件与模块

### 9.1 目录结构

```text
frontend/
  package.json
  pnpm-lock.yaml
  .nvmrc
  .env.example
  index.html
  vite.config.ts
  vitest.config.ts
  eslint.config.js
  tsconfig.json
  tsconfig.app.json
  tsconfig.node.json
  README.md
  src/
    main.tsx
    app/
      App.tsx
      providers.tsx
      router.tsx
      navigation.tsx
      layout/
        AppLayout.tsx
      pages/
        HomePage.tsx
        HealthPage.tsx
        HealthPage.test.tsx
        NotFoundPage.tsx
    shared/
      api/
        client.ts
        client.test.ts
        problem.ts
        problem.test.ts
        health.ts
        types.ts
      config/
        env.ts
      permissions/
        allowedActions.ts
        allowedActions.test.ts
      ui/
        ActionButton.tsx
        ActionButton.test.tsx
        ProblemAlert.tsx
        ProblemAlert.test.tsx
    features/
      .gitkeep                 # 业务域目录在后续 Spec 增加
    test/
      setup.ts
      mocks/
        handlers.ts
        server.ts
      fixtures/
        health.ts
        problem.ts
```

根目录 CI：

```text
.github/workflows/frontend.yml
```

### 9.2 模块边界

- `app/*`：路由、布局、全局 Provider。可以依赖 React、React Router、Ant Design 和 `shared/*`。
- `shared/api/*`：typed API client、problem 映射、健康检查 API 函数。不得依赖页面组件。
- `shared/permissions/*`：纯 TypeScript 权限动作工具，不得依赖页面框架。
- `shared/ui/*`：通用展示组件，不反向依赖 `app/*` 或未来业务页面。
- `features/*`：后续按业务域放置页面和领域交互；页面只调用 typed client，权限动作只消费服务端 `allowedActions`。
- 金额、数量和汇率相关工具在首个涉及的业务 Spec 引入；本 Spec 不添加占位实现。

### 9.3 环境变量

| 变量 | 默认值 | 说明 |
| --- | --- | --- |
| `VITE_API_BASE_URL` | `/api/v1` | API 基础路径；开发环境经 Vite 代理到后端，生产同域部署 |
| `VITE_API_TIMEOUT_MS` | `10000` | 单请求超时毫秒数，非法或非正数回退为默认值 |

- 仅 `VITE_` 前缀变量会暴露给浏览器，禁止把密钥写入前端环境变量。
- `.env.example` 提供可复制模板，`.env.local` 不提交。
- 开发代理：`/api` → `http://localhost:8000`，避免跨域；后端默认允许 `http://localhost:5173`，直连模式也可用。
- 生产：前端静态资源与 API 同域或由入口统一反向代理；如使用独立域名，需在部署时配置 CORS 和 base URL。

### 9.4 路由与布局

- `/`：概览页，只展示工程占位信息，不包含业务数据。
- `/system/health`：系统状态页，调用存活和就绪检查。
- `*`：404 页面，使用 Ant Design `Result status="404"`，提供返回概览入口。
- 左侧导航只包含"概览"和"系统状态"，不提前添加业务菜单。
- 布局：Ant Design `Layout` + `Sider` + `Header` + `Content`，`Sider` 固定宽度（约 220px），内容区自适应。
- 桌面优先：应用壳最小宽度 1280px；视口小于 1280px 时保持桌面布局并出现横向滚动，不做移动端折叠或汉堡菜单。
- 使用 `ConfigProvider` 设置中文语言包；主题使用 Ant Design 默认主题，品牌规范待 E00-06 原型确认。

### 9.5 质量工具

- ESLint：TypeScript、React Hooks、React Refresh 规则；`pnpm lint` 零告警。
- TypeScript：`strict`，禁止隐式 `any`；`pnpm typecheck` 通过。
- 生产构建：`pnpm build` 执行 `tsc -b` 和 `vite build`，输出 `dist/`。
- 测试：Vitest（jsdom）+ Testing Library + user-event + MSW。
- CI：Node 22 LTS、Corepack 启用 pnpm、缓存依赖、`--frozen-lockfile` 安装，依次执行 lint、typecheck、test、build，任一步失败阻断合并。

## 10. 验收场景

### AC-01 可重复安装并启动

```text
Given 新成员已安装 Node 22 LTS，并通过 Corepack 启用 package.json 中固定的 pnpm
When 在 frontend 目录执行 pnpm install --frozen-lockfile 和 pnpm dev
Then 依赖安装成功且不修改 pnpm-lock.yaml
And 开发服务器在 http://localhost:5173 启动
And 首页展示左侧导航、顶部栏和内容区，控制台无未捕获错误
```

### AC-02 桌面布局与浏览器范围

```text
Given 视口宽度为 1280x800
When 打开任意基础路由
Then 左侧导航、顶部栏和内容区完整可见，无控件被裁切
And 视口宽度缩小到 1024px 时保持桌面布局并出现横向滚动，不切换为移动端布局
And 在 Chrome、Edge、Firefox、Safari 各自最新两个大版本中手工打开，布局和路由行为一致
```

### AC-03 路由与 404

```text
Given 应用已启动
When 通过左侧导航进入"系统状态"
Then URL 为 /system/health 且对应导航项高亮
When 直接访问 /not-exist
Then 展示 404 页面和返回概览按钮
And 点击返回按钮回到 /
When 直接刷新 /system/health
Then 页面由前端路由正常渲染，不返回静态服务器 404
```

### AC-04 健康检查成功

```text
Given 后端已启动、PostgreSQL 可用且已执行 alembic upgrade head
When 打开 /system/health
Then 页面分别展示存活检查和服务就绪检查的成功状态
And 就绪检查展示后端返回的 revision
And 页面展示本次请求的 traceId
And 浏览器请求头包含 X-Trace-Id
```

### AC-05 后端错误展示

```text
Given 后端返回 application/problem+json
When 请求 /api/v1/not-exist 返回 404 RESOURCE_NOT_FOUND
Then 页面展示错误标题、HTTP 状态、错误 code、detail 和 traceId
And 展示的 traceId 与响应体或响应头中的值一致
When 数据库未迁移或不可用导致 /api/v1/health/ready 返回 503 NOT_READY
Then 页面展示 NOT_READY 错误，不崩溃、不出现未处理的 Promise rejection
And 用户可点击重试重新发起请求
```

### AC-06 权限动作隐藏与禁用

```text
Given 组件收到服务端返回的 allowedActions = ["demo:action"]
When allowedActions 不包含目标动作且 mode 为默认 hide
Then 目标按钮不渲染
When allowedActions 包含目标动作
Then 目标按钮可点击
When allowedActions 不包含目标动作且 mode = "disable"
Then 目标按钮渲染为禁用态并显示"当前操作不可用"提示
And 前端不根据角色或业务状态自行推断动作是否允许
```

### AC-07 质量门禁与构建

```text
Given 干净检出且已执行 pnpm install --frozen-lockfile
When 依次执行 pnpm lint、pnpm typecheck、pnpm test、pnpm build
Then 所有命令退出码为 0
And 生成 dist/ 静态产物
When 提交 Pull Request 触发前端 CI
Then CI 执行与本地相同的 lint、typecheck、test、build
And 任一步失败阻断合并
（远端 CI 首次运行记录在实现完成后留档，规格阶段不得声称已通过）
```

## 11. 测试计划

- 单元测试：
  - `problem.ts` 解析合法 problem、缺失可选字段、非 JSON、空响应体。
  - 超时映射为 `REQUEST_TIMEOUT`，网络失败映射为 `NETWORK_ERROR`。
  - `X-Trace-Id` 生成、透传、响应头回填和优先级。
  - `allowedActions` 的 `isAllowed` 与 `ActionButton` 的 hide/disable 行为。
- 集成测试（MSW，Node/jsdom）：
  - 健康检查成功渲染。
  - 就绪检查 503 `NOT_READY` 渲染错误和 traceId。
  - 404 `RESOURCE_NOT_FOUND` 渲染错误和 traceId。
  - 超时和网络失败降级。
- API 测试：本 Spec 不修改后端；以 SPEC-00 已有接口契约为准，不复制后端测试。
- 前端组件测试：应用壳渲染、导航高亮、404 页面、错误提示组件。
- E2E：本 Spec 不引入；后续在关键纵向切片稳定后单独规划。
- 权限负例：仅验证展示层；真实 401/403/数据范围在 SPEC-02 验证。
- 并发/幂等：不涉及。
- 可重复安装：`pnpm install --frozen-lockfile` 前后对 `pnpm-lock.yaml` 做 SHA-256 校验，值必须一致（当前仓库尚未初始化 Git）。

## 12. 迁移、回滚和兼容

- 升级步骤：安装固定 Node LTS → Corepack 启用固定 pnpm → `pnpm install --frozen-lockfile` → `pnpm build` → 部署 `dist/`。
- 回滚：应用回滚到上一版静态产物或镜像；依赖回滚通过恢复 `package.json` 和 `pnpm-lock.yaml` 后重新 frozen 安装，不使用浮动版本。
- 数据库迁移：无。
- 历史数据兼容：无。
- 浏览器兼容：Chrome、Edge、Firefox、Safari 最新两个大版本；桌面最小 1280px；不承诺旧版浏览器和移动端。
- SPA 路由：部署入口必须把未知路径回退到 `index.html`，否则直接访问 `/system/health` 会出现服务器 404。该部署配置在实现阶段写入 README，正式入口配置在部署 Spec 中确认。

## 13. 验证命令

以下命令可直接执行；任一步失败即视为本 Spec 未通过。

```bash
# 1. 可重复安装（首次需 Node 22 LTS；仓库尚未初始化 Git）
cd frontend
corepack enable
shasum -a 256 pnpm-lock.yaml | tee /tmp/pnpm-lock.sha256
pnpm install --frozen-lockfile

# 2. 质量门禁
pnpm lint
pnpm typecheck
pnpm test
pnpm build

# 3. 锁文件未被安装过程修改（SHA-256 与安装前一致）
shasum -a 256 -c /tmp/pnpm-lock.sha256
```

后端联合验收（另一个终端）：

```bash
# 仓库根目录
docker compose up -d postgres

cd backend
uv sync --frozen
uv run alembic upgrade head
uv run uvicorn caigou.main:app --reload --port 8000
```

```bash
# 前端终端
cd frontend
pnpm dev

# 验证后端健康检查
curl -s http://localhost:8000/api/v1/health/live
curl -s http://localhost:8000/api/v1/health/ready

# 验证 problem+json 错误
curl -si http://localhost:8000/api/v1/not-exist
```

预期：

- `/api/v1/health/live`：`{"status":"ok","service":"采购系统 MVP","version":"0.1.0"}`。
- `/api/v1/health/ready`：`{"status":"ok","revision":"20261212_0001"}`（数据库已迁移时）。
- `/api/v1/not-exist`：返回 `404`，`Content-Type: application/problem+json`，包含 `code=RESOURCE_NOT_FOUND` 和 `traceId`。

CI 等价命令（`.github/workflows/frontend.yml`）：

```bash
pnpm install --frozen-lockfile
pnpm lint
pnpm typecheck
pnpm test
pnpm build
```

## 14. 完成证据

- 测试结果：`pnpm test` 输出和用例清单。
- 手工验收：1280×800 和 1920×1080 截图；404 页面、健康检查成功、503/404 错误展示截图。
- 浏览器验证：Chrome、Edge、Firefox、Safari 最新两个大版本记录。
- 构建产物：`frontend/dist/` 构建日志。
- CI 运行记录：前端 CI 首次远端运行待实现后留档；SPEC-00 远端 CI 首跑同样待留档，本 Spec 不虚构。
- 遗留事项：真实登录、角色权限和数据范围进入 SPEC-02；业务页面进入后续业务 Spec；E2E、品牌主题和部署入口回退配置在后续 Spec 或部署文档确认。

### 14.1 本地验收记录（2026-12-12）

在 `frontend/` 执行：

| 命令 | 结果 |
| --- | --- |
| `corepack enable` / `pnpm install --frozen-lockfile` | 成功，使用 pnpm 10.28.2，锁文件未被修改 |
| `pnpm lint` | 通过，0 error / 0 warning |
| `pnpm typecheck` | 通过（`tsc -b`） |
| `pnpm test` | 通过：6 个测试文件、41 个用例（Vitest + MSW，无需后端） |
| `pnpm build` | 通过，生成 `frontend/dist/`；存在 chunk >500 kB 告警 |

提交记录：

| 任务 | commit |
| --- | --- |
| T01-01 脚手架与锁文件 | `60f553c` |
| T01-02 应用壳与路由 | `921cddf` |
| T01-03 typed API client | `a69aeed`，返工 `ce905a5` |
| T01-04 allowedActions | `766df80` |
| T01-05 健康检查页 | `deb68a8` |
| T01-06 测试 setup 与 CI | `dc43c2f` |
| T01-07 README 与验收证据 | 本次提交 |

未执行项（不得视为已通过）：

- 远端 CI `.github/workflows/frontend.yml` 尚未首次运行，首次运行记录待推送后留档。
- Chrome、Edge、Firefox、Safari 最新两个大版本浏览器矩阵与 1280×800、1920×1080 截图手工验收尚未执行。
- 已知遗留：构建 chunk 体积告警；健康检查成功响应的 traceId 使用前端请求生成值。


## 15. 技术选型与理由

| 项目 | 选择 | 理由 |
| --- | --- | --- |
| 包管理器 | pnpm，锁文件 `pnpm-lock.yaml`，版本写入 `package.json` 的 `packageManager` | 安装快、依赖提升严格、支持 `--frozen-lockfile` 可重复安装；Corepack 固定版本，避免开发机差异。备选 npm 可用 `npm ci`，但本 Spec 统一为 pnpm。 |
| 路由库 | React Router 数据路由 | 支持嵌套布局、错误边界和通配 404；社区成熟，与 docs/06 的单页应用基线一致。具体主版本以锁文件为准。 |
| 服务端状态库 | TanStack Query | 本 Spec 只有健康检查，但需要统一的加载、错误、重试和缓存约定；为后续业务列表和详情建立同一模式，避免引入 Redux。具体主版本以锁文件为准。 |
| HTTP 客户端 | 原生 `fetch` 封装 | 减少依赖；原生支持 `AbortController` 超时、请求/响应头和流式响应；便于 MSW 在网络层 mock。不引入 axios。 |
| 表单库 | 本 Spec 不引入 | 本 Spec 无表单。建议后续直接用 Ant Design `Form`；若表单复杂度上升，在首个表单 Spec 评估是否引入 React Hook Form，不在本 Spec 预留抽象。 |
| 测试与 mock | Vitest + Testing Library + user-event + MSW | Vitest 与 Vite 配置一致；Testing Library 面向用户行为；MSW 在 fetch 层拦截，能复用 problem+json 和健康检查响应，避免为 HTTP 客户端写定制 mock。 |
| UI 体系 | Ant Design + 少量全局 CSS | 与 docs/06 基线一致；提供 Layout、Menu、Result、Alert、Button 等基础组件。不引入 Tailwind 或第二套组件库。 |
| 代码质量 | ESLint + TypeScript strict + Vite build | 满足本 Spec 门禁；不引入 Prettier 等未要求的格式化工具，避免扩大范围。 |
| 运行时 | Node 22 LTS，pnpm 版本由 Corepack 固定 | 满足 Vite 现代工具链要求；具体公司标准待确认。 |

## 16. 待确认项

| 编号 | 事项 | 当前处理 | 需要谁确认 |
| --- | --- | --- | --- |
| Q-01 | 健康检查路径：docs/06 第 13.4 节写 `/health/live`、`/health/ready`，SPEC-00 实际为 `/api/v1/health/live`、`/api/v1/health/ready` | 本 Spec 采用已实现的 `/api/v1` 路径，不修改后端 | 开发经理/后端 |
| Q-02 | `allowedActions` 数组元素的编码规则和动作清单未在 docs/06 或 OpenAPI 中定义 | 前端按 opaque string 透传，测试示例值不代表业务约定 | 架构/后端，预计 SPEC-02 明确 |
| Q-03 | 公司是否统一 Node/pnpm 版本和 CI Runner | 暂定 Node 22 LTS；pnpm 版本写入 `packageManager`，以锁文件为准 | 开发经理/运维 |
| Q-04 | 品牌主题、字体、颜色规范依赖 E00-06 页面原型 | 本 Spec 使用 Ant Design 默认主题，不自定义品牌 | 产品/UX |
| Q-05 | 生产入口路径前缀、同域部署方式和 SPA 回退配置 | 本 Spec 默认 `/api/v1` 同域和入口回退 `index.html` | 运维/部署 Spec |
| Q-06 | 远端 CI 平台使用 GitHub Actions 还是公司等价流水线 | 以 `.github/workflows/frontend.yml` 为默认描述，公司流水线可替换 | 开发经理/运维 |
