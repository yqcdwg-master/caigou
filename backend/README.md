# 采购系统后端

FastAPI + Pydantic v2 + SQLAlchemy 2.0 async + asyncpg + Alembic + PostgreSQL 16。

本目录对应 `docs/specs/SPEC-00-backend-foundation`，只提供工程基础：应用装配、统一错误契约、健康检查、数据库会话和基础迁移。业务 API 在后续 Spec 中增加。

## 前置条件

- Python 3.12 或以上（CI 使用 3.13）
- [uv](https://docs.astral.sh/uv/)
- Docker Desktop 或兼容的 Compose 环境

## 快速开始

在仓库根目录启动 PostgreSQL 16 和开发身份服务 Dex：

```bash
docker compose up -d postgres dex
docker compose ps
```

`docker compose ps` 中 `caigou-postgres` 应显示 `healthy`，`caigou-dex` 应处于运行状态。Compose 配置了 `pull_policy: missing`，本机已有对应镜像时会直接复用，避免因镜像源不可用而阻塞启动。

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
| `CAIGOU_AUTH_PROVIDER` | `dex`（开发示例） | `local`、`dex`、`oidc`；生产必须为 `oidc` |
| `CAIGOU_AUTH_TOKEN_KIND` | `id_token`（开发 Dex） | 开发发送 Dex `id_token`；生产按 IdP 约定切换 |
| `CAIGOU_OIDC_ISSUER` | `http://localhost:5556/dex` | 必须与令牌 `iss` 完全一致 |
| `CAIGOU_OIDC_AUDIENCE` | `caigou-web` | 开发为 SPA client ID；生产为 API audience |
| `CAIGOU_OIDC_JWKS_URL` | `http://localhost:5556/dex/keys` | 可显式配置；与 discovery 二选一 |
| `CAIGOU_OIDC_DISCOVERY_URL` | 空 | 与 `JWKS_URL` 二选一 |
| `CAIGOU_OIDC_ALGORITHMS` | `["RS256"]` | JSON 数组；禁止 `none`/HS* |
| `CAIGOU_JWKS_CACHE_TTL_SECONDS` | `300` | JWKS 缓存 TTL |
| `CAIGOU_AUTH_CLOCK_SKEW_SECONDS` | `60` | 令牌时间校验允许的时钟偏移 |

Compose 默认把 PostgreSQL 映射到本机 `5432`。如端口冲突，在仓库根目录执行：

```bash
CAIGOU_POSTGRES_PORT=5433 docker compose up -d postgres
```

并同步修改 `backend/.env` 中的 `CAIGOU_DATABASE_URL` 端口。

## 开发身份（Dex）

本阶段只提供 Dex 开发基础设施；后端认证适配器和 `/me` 在 T02-03 接入，当前健康检查不依赖 Dex。

启动并检查 discovery：

```bash
docker compose up -d dex
curl -fsS http://localhost:5556/dex/.well-known/openid-configuration
```

开发参数：

| 项 | 值 |
| --- | --- |
| issuer | `http://localhost:5556/dex` |
| client id | `caigou-web`（public client，无 secret） |
| redirect URI | `http://localhost:5173/auth/callback` |
| Dex 登录入口 | `http://localhost:5556/dex` |
| JWKS | `http://localhost:5556/dex/keys` |
| scope | `openid profile email offline_access federated:id` |

开发账号（密码统一为 `password`）：

| 邮箱 | Dex userID（SPEC-02 种子 subject） | 角色 |
| --- | --- | --- |
| `applicant@example.com` | `dev-applicant` | `APPLICANT` |
| `applicant2@example.com` | `dev-applicant-2` | `APPLICANT` |
| `buyer@example.com` | `dev-buyer` | `BUYER` |
| `deptbuyer@example.com` | `dev-dept-buyer` | `BUYER` |
| `manager@example.com` | `dev-manager` | `PURCHASE_MANAGER` |
| `manager2@example.com` | `dev-manager-2` | `PURCHASE_MANAGER` |
| `receiver@example.com` | `dev-receiver` | `RECEIVER` |
| `finance@example.com` | `dev-finance` | `FINANCE_CLERK` |
| `auditor@example.com` | `dev-auditor` | `AUDITOR` |
| `admin@example.com` | `dev-admin` | `ADMIN` |
| `disabled@example.com` | `dev-disabled` | `APPLICANT`（后端种子中停用） |

开发身份映射：Dex 2.41.1 的 `sub` 是 opaque 编码（例如 `dev-admin` 为 `CglkZXYtYWRtaW4SBWxvY2Fs`），不等于上表的 `userID`。前端请求 scope 必须包含 `federated:id`，T02-03 的 `dex` 适配器会校验 `id_token.federated_claims.connector_id == "local"`，并使用 `federated_claims.user_id` 映射到 `iam.app_user.subject`；因此 AC-01 的 `user.subject` 为 `dev-admin`。缺少 `federated_claims` 或取值不匹配返回 401 `TOKEN_INVALID`，不得回退到 opaque `sub` 或按邮箱绑定。

生产 `oidc` 模式仍使用标准 `sub` 作为身份键，不使用本开发适配。该映射只用于 Dex 开发环境，不得带入生产。

完整登录流程、手工 PKCE authorization URL 和前端说明见 `../frontend/README.md` 的“开发登录（Dex）”。

> `password` 仅限本地开发，禁止共享、预发布或生产使用。生产必须替换为公司 OIDC/SSO，并禁止 Dex 静态密码和开发密钥。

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
| `5556` 端口被占用或 discovery 失败 | 默认 issuer 固定为 `http://localhost:5556/dex`；如改端口，必须同步修改 `infra/dex/config.yaml`、后端和前端 OIDC 配置，不能只改 Compose 端口映射 |
| 登录后 callback 出现 404 | 前端 callback 页面在 T02-06 实现，当前 404 属预期；确认跳转 URL 带 `code` 和 `state` |
