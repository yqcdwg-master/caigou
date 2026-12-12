# 任务 T01-07：前端 README 与 SPEC-01 验收证据

本次只做文档和验收记录，不修改前端业务代码。

## 必读

- `frontend/` 当前实现
- `docs/specs/SPEC-01-frontend-foundation/spec.md`
- `docs/specs/SPEC-01-frontend-foundation/tasks.md`

## 交付物

只允许修改：

- `frontend/README.md`（新建）
- `docs/specs/SPEC-01-frontend-foundation/spec.md`
- `docs/specs/SPEC-01-frontend-foundation/tasks.md`

## README 必须包含

- 技术栈：React + TypeScript + Vite + Ant Design + TanStack Query。
- 前置条件：Node 22 LTS、pnpm 10.28.2（Corepack 或 pnpm/action-setup）。
- 安装与启动：
  - `corepack enable`
  - `pnpm install --frozen-lockfile`
  - `pnpm dev`
  - 默认地址 `http://localhost:5173`。
- 环境变量：
  - `VITE_API_BASE_URL` 默认 `/api/v1`
  - `VITE_API_TIMEOUT_MS` 默认 `10000`
  - `.env.local` 不提交，禁止写入密钥。
- 页面路由：`/`、`/system/health`、404。
- 后端联调：
  - 启动 PostgreSQL、后端迁移、uvicorn 8000。
  - Vite 代理 `/api` → `http://localhost:8000`。
  - 健康检查预期响应。
- 质量门禁：
  - `pnpm lint`、`pnpm typecheck`、`pnpm test`、`pnpm build`。
  - 当前测试 41 个，不需要后端即可运行（MSW）。
- CI：`.github/workflows/frontend.yml`，Node 22、pnpm 10.28.2、frozen 安装、四步门禁。
- 故障排查：
  - 端口冲突
  - 后端未启动导致 health 请求失败
  - 就绪检查 `NOT_READY` 时执行 Alembic
  - 生产部署 SPA 回退 `index.html`
  - chunk 体积告警属已知优化项。

## tasks.md 更新

- 将 T01-01～T01-07 状态全部更新为 DONE。
- 更新“当前基线”为已实现。
- 在执行记录中逐任务记录：
  - 日期 2026-12-12
  - 结果与证据
  - commit hash：
    - T01-01 `60f553c`
    - T01-02 `921cddf`
    - T01-03 `a69aeed` + 返工 `ce905a5`
    - T01-04 `766df80`
    - T01-05 `deb68a8`
    - T01-06 `dc43c2f`
    - T01-07 本次提交
- 记录测试数量、构建结果、CI 配置状态。
- 如实记录遗留项：远端 CI 首跑待留档、浏览器矩阵手工验收待执行、chunk 体积告警、成功响应 traceId 使用请求生成值。

## spec.md 更新

- 状态从 READY 改为 VERIFYING（不要写 DONE）。
- 在第 14 节“完成证据”下补充 2026-12-12 本地验收记录：
  - `pnpm install --frozen-lockfile`、lint、typecheck、test（41）、build 结果。
  - 提交 hash 汇总。
  - 明确远端 CI 和浏览器矩阵尚未执行，不得虚构。
- 不修改范围、AC、技术选型等实质内容。

## 验证

```bash
cd frontend
pnpm install --frozen-lockfile
pnpm lint
pnpm typecheck
pnpm test
pnpm build
```

再检查：

- README 中的命令和路径与实际一致。
- tasks.md 每个任务都有 commit/证据。
- spec.md 状态为 VERIFYING。

## 提交

```bash
git add frontend/README.md docs/specs/SPEC-01-frontend-foundation/spec.md docs/specs/SPEC-01-frontend-foundation/tasks.md
git commit -m "docs(frontend): add README and SPEC-01 acceptance evidence (T01-07)"
```

## 最终回复

报告：README 内容、tasks/spec 更新、验证结果、commit hash、剩余风险。
