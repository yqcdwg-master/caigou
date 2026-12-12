# T02-03：后端 OIDC 校验、Principal、`/me`、认证依赖

你是受开发经理管理的员工 agent。本任务实现可替换认证适配器、系统内 Principal 映射和 `/me`，不实现 IAM 用户列表、数据范围查询或安全审计表写入。

## 必读

- `docs/specs/SPEC-02-iam-and-data-scope/spec.md`：§5.5～§5.7、§6.1～§6.3、§7.1～§7.2、§8.2、§9.1、AC-01～AC-03
- `backend/src/caigou/core/config.py`
- `backend/src/caigou/api/errors.py`、`api/router.py`、`main.py`
- `backend/src/caigou/platform/iam/models.py`（T02-02 产物）
- `backend/src/caigou/platform/iam/permissions.py`（T02-02 产物）
- `backend/tests/test_health.py`
- `backend/pyproject.toml`

## 目标

### 1. 依赖

- 在 `backend/pyproject.toml` 增加 PyJWT 与密码学依赖，并更新 `uv.lock`。
- 仅使用 PyJWT + `PyJWKClient`，不引入完整 OIDC 框架。
- 如果 JWKS/discovery 需要 HTTP 客户端，优先复用已锁定依赖；运行时依赖要显式声明，不得只放 dev。

### 2. 配置与启动守卫

扩展 `core/config.py`，加入 Spec §9.4 的后端认证变量：

- provider、token kind、issuer、audience、JWKS/discovery、algorithms、TTL、clock skew、local secret。
- `environment=prod` 只允许 `oidc`；拒绝 `dex`、`local`，拒绝 `debug=true`、空/示例 issuer、示例密钥。
- `local` 只允许 `local/test`，secret 为空或示例值拒绝。
- `dex` 只允许非生产，启动时 warning 一次。
- `oidc` 必须完整配置 issuer/audience/JWKS 或 discovery。
- 校验错误必须让应用启动失败，不得降级跳过。

### 3. Principal 与 Provider

新建：

- `platform/iam/principal.py`
- `platform/iam/auth.py`
- `platform/iam/providers/{__init__,local,dex,oidc}.py`

要求：

- `VerifiedIdentity`、`Principal` 按 Spec §7.1～§7.2。
- `AuthProvider` 协议和 `create_auth_provider(settings)` 工厂。
- `local` 仅 HS256；`dex` 校验 `id_token`；`oidc` 校验 JWT access token。
- RS256 白名单，拒绝 `none`/HS*。
- 校验 iss、aud、签名、exp、nbf/iat（存在时）。
- 过期/未生效映射 `TOKEN_EXPIRED`；格式/签名/issuer/audience/算法错误映射 `TOKEN_INVALID`。
- JWKS 不可达映射 503 `AUTH_PROVIDER_UNAVAILABLE`。
- 不在日志记录令牌、密码、完整 claims。
- 业务层不得接触 JWT/claims；仅依赖 `Principal`。

开发 `dex` provider 身份映射（必须）：

- Dex 2.41.1 的 `id_token.sub` 是 opaque 编码（`dev-admin` 为 `CglkZXYtYWRtaW4SBWxvY2Fs`），不等于 `staticPasswords.userID`，**禁止**用 `sub` 作为 `iam.app_user.subject`。
- 必须校验 `federated_claims.connector_id == "local"`，并把非空字符串 `federated_claims.user_id` 作为 `VerifiedIdentity.subject`；例如 `dev-admin` 对应 `iam.app_user.subject='dev-admin'`。
- `federated_claims` 缺失、`connector_id` 缺失/不等于 `local`、`user_id` 缺失/为空/类型错误，返回 401 `TOKEN_INVALID`，不得回退到 `sub`、邮箱或其他 claim。
- 前端 scope 必须包含 `federated:id`（见 `frontend/.env.example`）；scope 缺失导致无 `federated_claims` 时同样返回 `TOKEN_INVALID`。
- 该规则只用于 `dex` provider；`oidc` 生产 provider 仍要求 `sub` 必填并作为身份键，`local` 测试 provider 不使用 `federated_claims`。

### 4. Repository / Service / API

新建/修改：

- `platform/iam/repository.py`：按 subject 查询 app_user、启用角色/权限、授权范围、组织/部门归属。
- `platform/iam/service.py`：身份映射、禁用/未开通判定、Principal 构建、`/me` 装配。
- `api/me.py`、`api/router.py`：`GET /api/v1/me`。
- 认证依赖：解析 Bearer，调用 provider，映射 401/403/503 problem+json。

`/me` 响应严格按 Spec §6.3：

- `user`、`organizations`、`departments`、`roles`、`scopes`、排序稳定的 `allowedActions`。
- 只返回启用角色/授权。
- `org_ids/dept_ids` 仅包含 ORG/DEPT 授权；SELF 不得扩权。
- 禁用用户返回 403 `USER_DISABLED`；无 app_user 返回 403 `USER_NOT_PROVISIONED`。
- 不实现 last_login_at 强制验收，可选。

### 5. 测试

新建：

- `backend/tests/unit/test_auth_providers.py`
- `backend/tests/api/conftest.py`
- `backend/tests/api/test_me.py`

覆盖 Spec §11 的后端认证项：

- RS256 合法/签名错误/过期/nbf 未生效/错误 issuer/错误 audience/非法算法。
- `dex` 映射：`federated_claims.user_id=dev-admin` 得到 `subject=dev-admin`；`federated_claims` 缺失、`connector_id="github"`、`user_id=""` 均返回 `TOKEN_INVALID`，且不使用 opaque `sub`。
- JWKS 不可达 503。
- `/me` 200；缺失/格式错误/过期令牌 401 三类；`USER_DISABLED`、`USER_NOT_PROVISIONED`。
- 测试不得访问真实 Dex/JWKS。
- 断言错误均为 `application/problem+json` 且有 `traceId`。

## 禁止

- 不实现 `GET /iam/users`、数据范围 SQL 谓词、安全审计表写入；这些属于 T02-04/T02-05。
- 不修改前端、Compose、Dex 配置、CI、README（除非依赖启动命令必须补一行，不得大改）。
- 不执行 `git commit` 或 `git push`。

## 验证

```bash
cd backend
uv sync --frozen
uv run ruff check .
uv run mypy src
uv run pytest tests/unit/test_auth_providers.py tests/api/test_me.py
uv run pytest
```

如 T02-02 的迁移和种子尚未提交，不得修改或重写它们；发现阻塞时停止并报告。

## 报告

列出新增/修改文件、配置安全守卫、令牌错误映射、`dex` 身份映射实现（`federated_claims.user_id`、`connector_id=="local"`、失败返回 `TOKEN_INVALID`）、`/me` 响应样例、测试结果与遗留风险。
