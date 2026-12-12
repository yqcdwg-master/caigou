# T02-05：安全审计、禁用用户与令牌异常

你是受开发经理管理的员工 agent。本任务补齐授权拒绝、范围和禁用用户的安全审计，以及安全日志/JWKS 异常边界。不得扩大 IAM API 功能。

## 必读

- `docs/specs/SPEC-02-iam-and-data-scope/spec.md`：§8、AC-02、AC-03、AC-04、AC-06、AC-07
- T02-02 的 `audit.audit_event` 迁移
- T02-03 的认证依赖
- T02-04 的 IAM API 与范围策略
- `backend/src/caigou/api/middleware.py`、`core/logging.py`

## 目标

### 1. 安全审计服务

新建 `backend/src/caigou/platform/iam/security_audit.py`：

- 写现有 `audit.audit_event`，字段与 Spec §8.1 一致。
- 覆盖：
  - 缺少动作权限：`AUTHZ_ACTION_DENIED`
  - 客户端范围覆盖：`AUTHZ_SCOPE_DENIED`，reason `CLIENT_SCOPE_OVERRIDE`
  - 详情越权：`AUTHZ_SCOPE_DENIED`，reason `OUT_OF_SCOPE`
  - 禁用用户：`AUTH_USER_DISABLED`
  - 未开通用户：`AUTH_USER_NOT_PROVISIONED`
- 使用 `traceId`；IP 使用请求直连地址或可信代理配置。
- `before_json/after_json` 不得含令牌、密码、完整 claims；只记录必要字段。
- 审计独立短事务；审计失败只写 `SECURITY_AUDIT_WRITE_FAILED` 结构化错误日志，不改变原拒绝响应，不放行。
- 未认证令牌错误写结构化安全日志，不写 `audit_event`。

### 2. 接入

- 认证依赖：禁用/未开通用户写审计。
- IAM 列表/详情：动作拒绝、客户端范围覆盖、详情越权写审计。
- 不缓存用户状态，保持停用立即生效。
- 保持错误契约：`ACCESS_DENIED`、`DATA_SCOPE_DENIED`、`RESOURCE_NOT_FOUND`、`USER_DISABLED`、`USER_NOT_PROVISIONED`。

### 3. 安全日志

- 令牌缺失/格式错误/签名失败/过期/issuer/audience/算法错误、JWKS 不可达均写结构化安全日志。
- 日志字段可含 `event/traceId/requestId/reason/path/ip/provider`。
- 严禁令牌原文、密码、Authorization header、完整 claims。
- JWKS 不可达保持 503 `AUTH_PROVIDER_UNAVAILABLE`，不得降级。

### 4. 测试

新增/修改：

- `backend/tests/unit/test_security_audit.py`
- `backend/tests/api/test_iam_audit.py`
- `backend/tests/unit/test_auth_providers.py`
- 必要时扩展 `backend/tests/api/conftest.py`

覆盖：

- 真实测试库中 `audit_event` 行：action、actor_id、aggregate_type、aggregate_id、reason、trace_id 正确。
- 审计写失败时原错误响应不变，并记录 `SECURITY_AUDIT_WRITE_FAILED`。
- 禁用用户停用后立即 403；不需要重新签发令牌。
- JWKS 不可达 503。
- 对日志捕获断言不含测试令牌、密码和完整 claims。

## 禁止

- 不新增审计查询 API 或导出。
- 不修改前端、Dex、Compose、CI。
- 不修改迁移 0001/0002，除非发现不可实现缺陷；如发现先停止并报告。
- 不执行 `git commit` 或 `git push`。

## 验证

```bash
cd backend
uv sync --frozen
uv run ruff check .
uv run mypy src
uv run pytest tests/unit/test_security_audit.py tests/unit/test_auth_providers.py tests/api/test_iam_audit.py
uv run pytest
```

## 报告

列出审计事件映射、独立事务策略、日志脱敏证据、测试结果与遗留风险。
