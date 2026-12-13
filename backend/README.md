# 采购系统后端

FastAPI + Pydantic v2 + SQLAlchemy 2.0 async + asyncpg + Alembic + PostgreSQL 16。

覆盖 SPEC-00/01 工程基础、SPEC-02 IAM 数据面、SPEC-03 基础数据以及 SPEC-04 附件与审计平台（上传、绑定、下载、撤销、审计查询/导出）：OIDC 令牌校验、`Principal`、`GET /api/v1/me`、IAM 用户只读查询、数据范围与安全审计、附件上传意图与对象存储。业务申请、订单等 API 在后续 Spec 中增加。

## 前置条件

- Python 3.12 或以上（CI 使用 3.13）
- [uv](https://docs.astral.sh/uv/)
- Docker Desktop 或兼容的 Compose 环境

## 快速开始

在仓库根目录启动 PostgreSQL 16 和开发身份服务 Dex：

```bash
docker compose up -d postgres dex minio minio-init
docker compose ps
```

`docker compose ps` 中 `caigou-postgres` 应显示 `healthy`，`caigou-dex` 应处于运行状态，`caigou-minio-init` 应为正常退出并创建 `caigou-attachments` 桶。Compose 配置了 `pull_policy: missing`，本机已有对应镜像时会直接复用。

安装依赖、迁移并写入基线数据：

```bash
cd backend
cp .env.example .env
uv sync --frozen
uv run alembic upgrade head
uv run alembic current
uv run python -m caigou.cli.bootstrap_iam
CAIGOU_ENVIRONMENT=local uv run python -m caigou.cli.seed_dev
```

- `bootstrap_iam` 幂等写入 8 个基线角色和 5 条角色权限，所有环境共用。
- `seed_dev` 幂等写入 2 个组织、3 个部门、11 个开发用户和 11 条授权；生产环境拒绝执行。
- 两者均可重复执行，第二次输出中 `*_created=0`；`seed_dev` 依赖 `bootstrap_iam` 先写入角色。

启动应用：

```bash
uv run uvicorn caigou.main:app --reload --port 8000
```

验证健康检查：

```bash
curl -s http://localhost:8000/api/v1/health/live
curl -s http://localhost:8000/api/v1/health/ready
```

预期响应（就绪 revision 为当前 head `20261213_0004`）：

```json
{"status":"ok","service":"采购系统 MVP","version":"0.1.0"}
{"status":"ok","revision":"20261213_0004"}
```

接口入口：

- Swagger UI: `http://localhost:8000/api/v1/docs`
- OpenAPI: `http://localhost:8000/api/v1/openapi.json`
- 存活检查: `http://localhost:8000/api/v1/health/live`
- 就绪检查: `http://localhost:8000/api/v1/health/ready`

## 已实现 API

| 方法 | 路径 | 认证 | 说明 |
| --- | --- | --- | --- |
| `GET` | `/api/v1/me` | Bearer，有效且未禁用用户 | 当前用户、组织、部门、角色、范围、`allowedActions` |
| `GET` | `/api/v1/iam/users` | Bearer + `iam_user:read` | IAM 用户列表，服务端按 `SELF/DEPT/ORG/ALL_AUDIT` 过滤 |
| `GET` | `/api/v1/iam/users/{id}` | Bearer + `iam_user:read` | 用户详情和授权关系；越权与不存在均 404 |
| `POST` | `/api/v1/attachments/upload-intents` | Bearer + `attachment:create` | 创建上传意图和短期上传 URL |
| `POST` | `/api/v1/attachments/{id}/complete` | Bearer + `attachment:create` | 确认上传完成，校验大小/类型/文件头/SHA-256 |
| `GET` | `/api/v1/attachments/{id}` | Bearer + `attachment:read` | 附件元数据；未绑定附件仅创建人可见 |
| `POST` | `/api/v1/attachments/{id}/links` | Bearer + `attachment:link` | 绑定附件到业务对象，幂等且同角色冲突拒绝 |
| `GET` | `/api/v1/attachments/{id}/links` | Bearer + `attachment:read` | 查询附件关联 |
| `POST` | `/api/v1/attachments/{id}/download-url` | Bearer + `attachment:download` | 授权后签发短期下载地址 |
| `POST` | `/api/v1/attachments/{id}/revoke` | Bearer + `attachment:revoke` | 撤销附件并保留元数据 |
| `GET` | `/api/v1/audit-events` | Bearer + `audit:read` | 按单据/操作人/动作/时间查询审计，游标分页 |
| `GET` | `/api/v1/audit-events/export` | Bearer + `audit:export` | 有界 CSV 导出并写导出审计 |

认证请求头：

```http
Authorization: Bearer <token>
```

开发环境使用 Dex `id_token`（`VITE_OIDC_TOKEN_KIND=id_token`），生产 `oidc` 模式使用公司 IdP 签发的 JWT access token。所有错误响应使用 `application/problem+json`，包含稳定 `code`、`status`、`instance` 和 `traceId`；响应头同时返回 `X-Trace-Id`。

## 环境变量

配置通过 `CAIGOU_` 前缀的环境变量或 `backend/.env` 注入。

| 变量 | 默认值 | 说明 |
| --- | --- | --- |
| `CAIGOU_ENVIRONMENT` | `local` | `local`、`test`、`staging`、`prod` |
| `CAIGOU_DEBUG` | `false` | 调试开关，生产必须为 `false` |
| `CAIGOU_LOG_LEVEL` | `INFO` | 结构化 JSON 日志级别 |
| `CAIGOU_DATABASE_URL` | `postgresql+asyncpg://caigou:caigou@localhost:5432/caigou` | 必须使用 `asyncpg` 驱动 |
| `CAIGOU_CORS_ORIGINS` | `["http://localhost:5173"]` | JSON 数组格式的前端来源 |
| `CAIGOU_TEST_DATABASE_URL` | 空 | 仅测试使用；真实数据库迁移测试的独立库，名称必须以 `_test` 结尾 |
| `CAIGOU_AUTH_PROVIDER` | `local`（Settings 默认） | `local`、`dex`、`oidc`；`.env.example` 为开发配置 `dex`；生产必须为 `oidc` |
| `CAIGOU_AUTH_TOKEN_KIND` | `dex` 为 `id_token`，其他为 `access_token_jwt` | 开发发送 Dex `id_token`；生产按 IdP 约定切换 |
| `CAIGOU_OIDC_ISSUER` | 空 | 必须与令牌 `iss` 完全一致；开发为 `http://localhost:5556/dex` |
| `CAIGOU_OIDC_AUDIENCE` | 空 | 开发为 `caigou-web`；生产为 API audience |
| `CAIGOU_OIDC_JWKS_URL` | 空 | 可显式配置；与 discovery 二选一 |
| `CAIGOU_OIDC_DISCOVERY_URL` | 空 | 与 `JWKS_URL` 二选一 |
| `CAIGOU_OIDC_ALGORITHMS` | `["RS256"]` | JSON 数组；禁止 `none`/HS* |
| `CAIGOU_JWKS_CACHE_TTL_SECONDS` | `300` | JWKS 缓存 TTL |
| `CAIGOU_AUTH_CLOCK_SKEW_SECONDS` | `60` | 令牌时间校验允许的时钟偏移 |
| `CAIGOU_LOCAL_JWT_SECRET` | 空 | 仅 `local` provider 使用；生产禁止默认或示例值 |
| `CAIGOU_S3_ENDPOINT_URL` | `http://localhost:9000` | S3 兼容对象存储地址；生产使用内网地址 |
| `CAIGOU_S3_BUCKET` | `caigou-attachments` | 附件存储桶；禁止公共读 |
| `CAIGOU_S3_ACCESS_KEY_ID` / `CAIGOU_S3_SECRET_ACCESS_KEY` | 空 | 开发用 MinIO 凭据；生产使用 KMS/最小权限角色 |
| `CAIGOU_ATTACHMENT_UPLOAD_URL_TTL_SECONDS` | `900` | 上传签名 URL 有效期 |
| `CAIGOU_ATTACHMENT_DOWNLOAD_URL_TTL_SECONDS` | `300` | 下载签名 URL 有效期 |
| `CAIGOU_ATTACHMENT_MAX_UPLOAD_BYTES` | `52428800` | 单文件大小上限（50 MB） |
| `CAIGOU_FILE_SCANNER` | `structural` | `structural` 结构校验或 `external` 外部扫描引擎 |
| `CAIGOU_AUDIT_QUERY_DEFAULT_LIMIT` | `50` | 审计查询默认页大小 |
| `CAIGOU_AUDIT_QUERY_MAX_LIMIT` | `200` | 审计查询最大页大小 |
| `CAIGOU_AUDIT_EXPORT_MAX_ROWS` | `10000` | 单次同步导出行数上限 |

Compose 默认把 PostgreSQL 映射到本机 `5432`。如端口冲突，在仓库根目录执行：

```bash
CAIGOU_POSTGRES_PORT=5433 docker compose up -d postgres
```

并同步修改 `backend/.env` 中的 `CAIGOU_DATABASE_URL` 端口。

## 开发身份（Dex）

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

| 邮箱 | Dex userID（后端 `subject`） | 角色 |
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
| `disabled@example.com` | `dev-disabled` | `APPLICANT`（种子中停用） |

开发身份映射：Dex 2.41.1 的 `sub` 是 opaque 编码，不等于上表 `userID`。`dex` provider 校验 `id_token.federated_claims.connector_id == "local"`，并使用 `federated_claims.user_id` 映射到 `iam.app_user.subject`；缺少或不匹配返回 401 `TOKEN_INVALID`，不回退到 `sub` 或邮箱。

生产 `oidc` provider 仍使用标准 `sub` 作为身份键，不使用该开发适配。

> `password` 仅限本地开发，禁止共享、预发布或生产使用。生产必须替换为公司 OIDC/SSO，并禁止 Dex 静态密码和开发密钥。

登录流程和前端说明见 `../frontend/README.md`。

## 验证与测试

完整质量门禁：

```bash
cd backend
uv sync --frozen
uv run ruff check .
uv run mypy src
uv run pytest
```

本地真实数据库测试结果：`138 passed`（含单元、集成和 API 测试）。

单元测试不需要数据库；真实数据库迁移与种子测试通过 `CAIGOU_TEST_DATABASE_URL` 启用：

```bash
docker compose up -d postgres
cd backend
CAIGOU_TEST_DATABASE_URL=postgresql+asyncpg://caigou:caigou@localhost:5432/caigou_test \
  uv run pytest
```

测试会自动创建缺失的 `caigou_test` 库，执行升级/回退，并验证 `bootstrap_iam`、`seed_dev` 幂等。未设置该变量时，真实数据库测试跳过。

## 数据库迁移

数据库变化只能通过 Alembic revision 落地，应用启动时不会自动建表。

```bash
cd backend
uv run alembic upgrade head      # 升级到最新版本
uv run alembic current           # 查看当前版本
uv run alembic history           # 查看迁移链
uv run alembic downgrade -1      # 本地回退一个版本
```

当前迁移链：

- `20261212_0001`：`iam.organization`、`iam.department`、`iam.app_user`、`audit.audit_event`、`ops.idempotency_key`、`ops.outbox_event`。
- `20261212_0002`：`iam.role`、`iam.user_role`、`iam.role_permission`（角色、授权关系与角色权限）。

新增迁移必须同时提供 `downgrade()`，并在真实 PostgreSQL 上验证空库升级、降级和重复升级。`downgrade base` 会清空 `iam`、`audit`、`ops` schema，只用于本地或测试环境；回退后需重新执行 `bootstrap_iam` 和 `seed_dev` 才能登录。

## CI

`.github/workflows/backend.yml` 在 Pull Request 和 `main` 推送时执行：

- `uv sync --frozen`
- `ruff check .`
- `mypy src`
- `pytest`（含真实 PostgreSQL 16 集成测试）
- 迁移与种子幂等门禁：
  - `alembic upgrade head`
  - `bootstrap_iam` 连续两次，断言第二次 `roles_created=0 roles_updated=0`、`role_permissions_created=0`
  - `seed_dev` 连续两次（`CAIGOU_ENVIRONMENT=local`），断言第二次各类 `*_created=0`
  - `alembic downgrade base` → `alembic upgrade head`
  - 恢复 `bootstrap_iam` + `seed_dev`，并检查 `alembic current`

CI 使用 `local` 测试认证 provider 和 CI 专用密钥（见 workflow 注释），仅用于自动化测试，不得用于生产或共享环境。任一步失败都会阻断合并。

## 错误响应与审计样例

未认证（真实响应，`traceId` 每次不同）：

```http
HTTP/1.1 401 Unauthorized
Content-Type: application/problem+json
```

```json
{
  "type": "https://purchase.example/problems/unauthenticated",
  "title": "未提供认证信息",
  "status": 401,
  "code": "UNAUTHENTICATED",
  "instance": "/api/v1/me",
  "traceId": "c374f4b7-7c8b-4662-b664-f0edd90992f8",
  "detail": "请先登录。"
}
```

无效令牌（真实响应）：

```json
{
  "type": "https://purchase.example/problems/token-invalid",
  "title": "令牌无效",
  "status": 401,
  "code": "TOKEN_INVALID",
  "instance": "/api/v1/me",
  "traceId": "10a29319-025d-437d-be6a-99835faf51d6",
  "detail": "请重新登录。"
}
```

缺少动作权限与资源不存在（结构与上面一致，以下为脱敏示例）：

```json
{
  "type": "https://purchase.example/problems/access-denied",
  "title": "缺少访问权限",
  "status": 403,
  "code": "ACCESS_DENIED",
  "instance": "/api/v1/iam/users",
  "traceId": "00000000-0000-4000-8000-000000000001",
  "detail": "当前账号无权访问 IAM 用户目录。"
}
```

```json
{
  "type": "https://purchase.example/problems/resource-not-found",
  "title": "资源不存在",
  "status": 404,
  "code": "RESOURCE_NOT_FOUND",
  "instance": "/api/v1/iam/users/00000000-0000-4000-8000-000000000002",
  "traceId": "00000000-0000-4000-8000-000000000003",
  "detail": "未找到指定资源。"
}
```

安全审计写入 `audit.audit_event`，字段样例（脱敏，不含令牌、密码或完整 claims）：

```json
{
  "trace_id": "00000000-0000-4000-8000-000000000004",
  "actor_id": "00000000-0000-4000-8000-000000000005",
  "action": "AUTHZ_ACTION_DENIED",
  "aggregate_type": "IAM_USER",
  "aggregate_id": "00000000-0000-4000-8000-000000000005",
  "before_json": null,
  "after_json": null,
  "reason": "MISSING_PERMISSION",
  "ip_address": "127.0.0.1"
}
```

其他审计动作：`AUTHZ_SCOPE_DENIED`、`AUTH_USER_DISABLED`、`AUTH_USER_NOT_PROVISIONED`。

## 故障排查

| 现象 | 处理 |
| --- | --- |
| `port is already allocated` | 用 `CAIGOU_POSTGRES_PORT=5433` 启动 Compose，并更新数据库 URL |
| `connection refused` / `password authentication failed` | 确认 `caigou-postgres` 为 `healthy`，并核对 `.env` 中的用户名、密码、端口 |
| 就绪检查返回 `NOT_READY` | 执行 `uv run alembic upgrade head`，再查看 `uv run alembic current` |
| 登录返回 403 `USER_NOT_PROVISIONED` | 确认 `seed_dev` 已执行，且 `federated_claims.user_id` 与 `iam.app_user.subject` 一致 |
| 登录返回 401 `TOKEN_INVALID` | 确认前端 scope 含 `federated:id`；开发环境 `id_token` 必须包含 `federated_claims` |
| 镜像拉取失败或超时 | 优先使用本机已有镜像并配置 `pull_policy: missing`；必要时配置公司镜像源 |
| 集成测试被跳过 | 设置 `CAIGOU_TEST_DATABASE_URL` 后再执行 `pytest` |
| 重置后无法登录 | 依次执行 `uv run alembic upgrade head`、`bootstrap_iam`、`seed_dev` |
| `5556` 端口被占用或 discovery 失败 | issuer 固定为 `http://localhost:5556/dex`；改端口需同步修改 `infra/dex/config.yaml`、后端和前端 OIDC 配置 |
