# 任务：编写 SPEC-01 前端工程基础规格

你是受开发经理管理的员工 agent。本次只做规格设计，不实现前端代码。

## 背景

- 仓库：`/Users/apple/code/caigou`
- 后端基础 Spec 已完成本地验收：`docs/specs/SPEC-00-backend-foundation/`
- 前端技术基线：React + TypeScript + Vite，桌面优先，Ant Design 组件体系
- 上游任务：E01-01 前端部分
- 覆盖 NFR：NFR-010（浏览器最新两个大版本，桌面最小 1280px）、NFR-011（核心领域不依赖特定页面框架）
- 下一 Spec：SPEC-02 IAM 和数据范围

## 必读文件

1. `docs/07-Spec驱动开发任务拆分.md`
2. `docs/06-采购系统MVP技术设计基线.md` 第 1、13、14.3、16 节
3. `docs/01-采购系统MVP需求文档.md` 的 NFR 部分
4. `docs/specs/_template/spec.md`
5. `docs/specs/_template/tasks.md`
6. `docs/specs/SPEC-00-backend-foundation/spec.md`
7. `docs/specs/SPEC-00-backend-foundation/tasks.md`
8. `backend/README.md`（仅用于理解后端启动和健康检查）

## 交付物

只允许新建或修改以下文件：

- `docs/specs/SPEC-01-frontend-foundation/spec.md`
- `docs/specs/SPEC-01-frontend-foundation/tasks.md`

不得修改后端、根 Compose、现有 Spec 或其他文档。

## spec.md 必须写清

- 结果：新成员可以启动 React/TS 应用壳，看到左侧导航和基础路由，API client 能调用后端健康检查并正确展示 `application/problem+json` 错误。
- 范围：
  - Vite + React + TypeScript + Ant Design 应用骨架
  - 路由与 404 页面
  - 桌面优先布局（最小适配 1280px）
  - typed API client、base URL、超时、`X-Trace-Id`、problem+json 错误映射
  - 服务端 `allowedActions` 驱动的权限动作骨架（只做展示层工具，不做真实鉴权）
  - Vitest + Testing Library、ESLint、TypeScript typecheck、生产构建
  - 前端 CI 与 README
- 非目标：
  - 不实现采购申请、材料、询价、订单等业务页面
  - 不实现真实 OIDC 登录、角色权限、数据范围
  - 不修改后端 API
  - 不接 S3/MinIO、Outbox Worker
  - 不做移动端 App
- 明确选择并说明理由：包管理器、路由库、服务端状态库（如 TanStack Query）、表单库是否本 Spec 引入、测试与 mocking 方案。
- 给出 `frontend/` 目录结构、环境变量、API 错误契约、权限动作类型。
- 写 3～8 个可执行 AC，至少覆盖：启动、路由/404、健康检查成功、后端 503/404 错误展示 traceId、权限动作隐藏/禁用、构建与 CI。
- 验证命令必须可直接执行，且包含可重复安装（锁文件 + frozen/ci 安装）。
- 明确 SPEC-00 依赖状态：SPEC-00 本地验收通过、远端 CI 首跑待留档；不得虚构已完成远端 CI。

## tasks.md 必须写清

- 5～8 个任务，每个不超过 2 人日。
- 每个任务包含：ID、任务、修改范围、验证方式、人日、状态。
- 推荐顺序：脚手架与依赖锁 → 路由/布局 → API client 与错误契约 → 权限动作骨架 → 测试与 CI → 文档与验收。
- 只写任务，不执行任务。
- 增加执行记录表，初始状态为 TODO。

## 质量要求

- 使用中文，遵循模板结构，不省略章节。
- 不发明业务规则；发现文档冲突时记录为待确认项，不静默假设。
- 技术选型必须与 `docs/06` 的 React/TS/Vite/Ant Design 基线一致。
- 规格应能让另一个开发者不读全部上游文档即可开始实现。
- 完成后在最终回复中列出：创建的文件、关键技术决策、待确认项、你实际运行的检查命令。

## 验收

经理将检查：

1. 两个文件存在且符合模板。
2. tasks.md 每个任务 ≤2 人日，范围与验证明确。
3. spec.md 的 AC、验证命令、非目标完整。
4. 没有修改允许范围外的文件。
