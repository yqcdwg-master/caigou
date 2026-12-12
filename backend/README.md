# 采购系统后端

FastAPI + Pydantic v2 + SQLAlchemy 2.0 async + asyncpg + Alembic + PostgreSQL 16。

本目录对应 `docs/specs/SPEC-00-backend-foundation`，只提供工程基础：应用装配、统一错误契约、健康检查、数据库会话和基础迁移。业务 API 在后续 Spec 中增加。

## 前置条件

- Python 3.12 或以上（CI 使用 3.13）
- [uv](https://docs.astral.sh/uv/)
- Docker Desktop 或兼容的 Compose 环境

## 快速开始

在仓库根目录启动 PostgreSQL 16：

```bash
docker compose up -d postgres
docker compose ps
```

`docker compose ps` 中 `caigou-postgres` 应显示 `healthy`。Compose 配置了 `pull_policy: missing`，本机已有 `postgres:16-alpine` 镜像时会直接复用，避免因镜像源不可用而阻塞启动。

安装依赖并执行迁移：

```bash
cd backend
cp .env.example .env
uv sync --frozen
uv run alembic upgrade head
uv run alembic current
```

启动应用：

```bash
uv run uvicorn caigou.main:app --reload --port 8000
```

验证存活和就绪：

```bash
curl -s http://localhost:8000/api/v1/health/live
curl -s http://localhost:8000/api/v1/health/ready
```

预期响应：

```json
{"status":"ok","service":"采购系统 MVP","version":"0.1.0"}
{"status":"ok","revision":"20261212_0001"}
```

接口入口：

- Swagger UI: `http://localhost:8000/api/v1/docs`
- OpenAPI: `http://localhost:8000/api/v1/openapi.json`
- 存活检查: `http://localhost:8000/api/v1/health/live`
- 就绪检查: `http://localhost:8000/api/v1/health/ready`

所有错误响应使用 `application/problem+json`，包含稳定 `code`、`status`、`instance` 和 `traceId`。

## 环境变量

配置通过 `CAIGOU_` 前缀的环境变量或 `backend/.env` 注入。

| 变量 | 默认值 | 说明 |
| --- | --- | --- |
| `CAIGOU_ENVIRONMENT` | `local` | 环境标识：`local`、`test`、`staging`、`prod` |
| `CAIGOU_DEBUG` | `false` | 调试开关，生产必须为 `false` |
| `CAIGOU_LOG_LEVEL` | `INFO` | 结构化 JSON 日志级别 |
| `CAIGOU_DATABASE_URL` | `postgresql+asyncpg://caigou:caigou@localhost:5432/caigou` | 必须使用 `asyncpg` 驱动 |
| `CAIGOU_CORS_ORIGINS` | `["http://localhost:5173"]` | JSON 数组格式的前端来源 |
| `CAIGOU_TEST_DATABASE_URL` | 空 | 仅测试使用；真实数据库迁移测试的独立库 |

Compose 默认把 PostgreSQL 映射到本机 `5432`。如端口冲突，在仓库根目录执行：

```bash
CAIGOU_POSTGRES_PORT=5433 docker compose up -d postgres
```

并同步修改 `backend/.env` 中的 `CAIGOU_DATABASE_URL` 端口。

## 验证

完整质量门禁与 CI 一致：

```bash
cd backend
uv sync --frozen
uv run ruff check .
uv run mypy src
uv run pytest
uv run alembic upgrade head
uv run alembic downgrade base
uv run alembic upgrade head
```

注意：`downgrade base` 会清空本地库的 `iam`、`audit`、`ops` schema，只用于本地或测试环境。

单元测试不需要数据库；真实数据库迁移测试通过 `CAIGOU_TEST_DATABASE_URL` 启用：

```bash
docker compose up -d postgres
cd backend
CAIGOU_TEST_DATABASE_URL=postgresql+asyncpg://caigou:caigou@localhost:5432/caigou_test \
  uv run pytest tests/integration -v
```

该测试会自动创建缺失的 `caigou_test` 库，并执行：

```text
空库 upgrade head → 校验 6 张基础表 → downgrade base → 再 upgrade head
```

未设置 `CAIGOU_TEST_DATABASE_URL` 时，集成测试会跳过，不会导致纯单元测试失败。

## 数据库迁移

数据库变化只能通过 Alembic revision 落地，应用启动时不会自动建表。

```bash
cd backend
uv run alembic upgrade head      # 升级到最新版本
uv run alembic current           # 查看当前版本
uv run alembic history           # 查看迁移链
uv run alembic downgrade -1      # 本地回退一个版本
```

当前基础 revision 为 `20261212_0001`，建立：

- `iam.organization`、`iam.department`、`iam.app_user`
- `audit.audit_event`
- `ops.idempotency_key`、`ops.outbox_event`

新增迁移后必须同时提供 `downgrade()`，并在真实 PostgreSQL 上验证空库升级、降级和重复升级。

## CI

`.github/workflows/backend.yml` 在 Pull Request 和 `main` 推送时执行：

- `uv sync --frozen`
- `ruff check .`
- `mypy src`
- `pytest`（含真实 PostgreSQL 16 集成测试）
- `alembic upgrade head` → `downgrade base` → `upgrade head`

任一步失败都会阻断合并。

## 故障排查

| 现象 | 处理 |
| --- | --- |
| `port is already allocated` | 用 `CAIGOU_POSTGRES_PORT=5433` 启动 Compose，并更新数据库 URL |
| `connection refused` / `password authentication failed` | 确认 `caigou-postgres` 为 `healthy`，并核对 `.env` 中的用户名、密码、端口 |
| 就绪检查返回 `NOT_READY` | 执行 `uv run alembic upgrade head`，再查看 `uv run alembic current` |
| 镜像拉取失败或超时 | 优先使用本机已有镜像并配置 `pull_policy: missing`；必要时配置公司镜像源 |
| 集成测试被跳过 | 设置 `CAIGOU_TEST_DATABASE_URL` 后再执行 `pytest tests/integration` |
| 遗留 `iam` / `audit` / `ops` schema | 执行 `uv run alembic downgrade base`，再重新升级 |
