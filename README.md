# 采购系统

面向公司采购业务的 Web 系统。当前仓库交付 SPEC-00/01 工程基础、SPEC-02 IAM 数据面、SPEC-03 基础数据与供应商，以及 SPEC-04 附件与审计能力，业务申请、订单等模块在后续 Spec 中实现。

## 项目组成

| 目录/文件 | 内容 |
| --- | --- |
| `backend/` | FastAPI + SQLAlchemy 2.0 async + Alembic + PostgreSQL 16 |
| `frontend/` | React 19 + TypeScript + Vite + Ant Design + TanStack Query |
| `infra/dex/` | 开发环境 Dex（轻量 OIDC Provider）配置 |
| `compose.yaml` | 本地 PostgreSQL 与 Dex |
| `docs/specs/` | 各 Spec 的规格、任务与验收证据 |

## 当前能力

- SPEC-00/01：健康检查、统一 problem+json 错误契约、数据库迁移、前端应用壳与 typed API client。
- SPEC-02（IAM 与数据范围）：
  - 本地 Dex OIDC Authorization Code + PKCE 登录、callback、刷新与退出。
  - 后端 `GET /api/v1/me`、`GET /api/v1/iam/users`、`GET /api/v1/iam/users/{id}`。
  - `SELF`/`DEPT`/`ORG`/`ALL_AUDIT` 数据范围在 SQL 层过滤，`orgId`/`deptId` 覆盖参数直接拒绝。
  - 前端路由守卫、`/me` 驱动的当前用户展示、`allowedActions` 控制按钮、401 清会话、403 展示 `traceId`。
- SPEC-04（附件与审计）：
  - 附件上传意图、S3/MinIO 短期上传 URL、完成确认与元数据查询。
  - 服务端校验文件大小、Content-Type、文件头和 SHA-256；数据库只保存元数据与对象键。
  - 附件绑定业务对象、短期下载地址、撤销与不可变保护；业务对象授权由后续 Spec 注册，未注册默认拒绝。
  - 审计查询与有界 CSV 导出，按单据/操作人/动作/时间过滤，游标分页，导出留痕。
  - 可复用附件上传与列表组件，以及 `/audit/events` 审计页面；菜单和操作只读取 `/me.allowedActions`。
  - 完整 API 流程、权限负例、真实 PostgreSQL 迁移和真实 MinIO 上传/下载冒烟已有自动化证据。
  - 未配置对象存储时本地可启动，但上传接口返回 503；生产缺少对象存储配置会启动失败。

## 5 分钟启动

前置：Docker Compose、Python 3.12+、[uv](https://docs.astral.sh/uv/)、Node.js 22、pnpm 10.28.2。

```bash
# 1. 启动 PostgreSQL 和 Dex
docker compose up -d postgres dex minio minio-init

# 2. 后端迁移与开发数据
cd backend
cp .env.example .env
uv sync --frozen
uv run alembic upgrade head
uv run python -m caigou.cli.bootstrap_iam
CAIGOU_ENVIRONMENT=local uv run python -m caigou.cli.seed_dev
uv run uvicorn caigou.main:app --reload --port 8000

# 3. 另开终端启动前端
cd frontend
corepack enable
pnpm install --frozen-lockfile
pnpm dev
```

打开 `http://localhost:5173`，点击“登录”，使用开发账号：

```text
admin@example.com / password
```

> `password` 与 Dex 静态用户仅限本地开发，禁止用于共享、预发布或生产环境。生产必须替换为公司 OIDC/SSO。

首次执行 `bootstrap_iam`、`seed_dev` 会写入 8 个角色、5 条角色权限、2 个组织、3 个部门、11 个开发用户和 11 条授权；重复执行不会产生重复数据。

## 验证

```bash
cd backend
uv sync --frozen
uv run ruff check .
uv run mypy src
CAIGOU_TEST_DATABASE_URL=postgresql+asyncpg://caigou:caigou@localhost:5432/caigou_test uv run pytest

cd ../frontend
pnpm lint
pnpm typecheck
pnpm test
pnpm build
```

SPEC-04-01 本地结果：后端收集 261 项，默认全量运行 `260 passed, 1 skipped`，跳过项为显式启用的真实 MinIO 冒烟；该冒烟另以本地 MinIO `RELEASE.2025-04-22T22-12-26Z` 执行并通过。前端 `31 files / 182 tests`，lint、typecheck、test、build 均通过。Alembic 已在专用测试库完成 `20261213_0006 -> 20261213_0005 -> 20261213_0006` 往返。

CI 还包含迁移升级/回退、`bootstrap_iam` 与 `seed_dev` 双跑幂等门禁；2026-12-12 远端首跑已通过（后端 run `48949869416`、前端 run `48949869471`）。

- 后端细节：[`backend/README.md`](backend/README.md)
- 前端细节：[`frontend/README.md`](frontend/README.md)
- SPEC-02 规格与验收证据：[`docs/specs/SPEC-02-iam-and-data-scope/spec.md`](docs/specs/SPEC-02-iam-and-data-scope/spec.md)

## 已知边界

- 生产 OIDC/SSO 参数未接入；Dex 仅用于本地开发。
- IAM 用户/角色写接口未实现，仅预留 `iam_user:manage`、`iam_role:manage` 权限码。
- `CATEGORY`、`ASSIGNED` 数据范围及采购申请、订单等业务模块均未实现。
