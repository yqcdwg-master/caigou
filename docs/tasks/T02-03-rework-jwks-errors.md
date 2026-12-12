# 返工：修正 JWKS 异常映射并补 discovery 测试

你是受开发经理管理的员工 agent。T02-03 主体已完成，经理复核发现以下问题，需要做小范围返工。

## 问题

1. `JwtVerifier._get_signing_key()` 中 `except PyJWTError` 位于 `except PyJWKClientError` 之前。实测 `PyJWKClientError` 继承 `PyJWTError`，导致普通 JWKS 故障被误映射为 401 `TOKEN_INVALID`，而规格要求 JWKS/IdP 不可达为 503 `AUTH_PROVIDER_UNAVAILABLE`。
2. `_federated_subject()` 校验 `user_id.strip()` 非空，却返回未 trim 的原值；应返回 strip 后的值，防止前后空格导致映射失败。
3. discovery URL 路径目前没有单测；需用 mock HTTP 覆盖成功和失败，不得访问真实网络。

## 允许修改

- `backend/src/caigou/platform/iam/auth.py`
- `backend/src/caigou/platform/iam/providers/dex.py`
- `backend/tests/unit/test_auth_providers.py`
- `docs/specs/SPEC-02-iam-and-data-scope/tasks.md`

## 要求

1. 调整异常捕获顺序，确保：
   - `PyJWKClientConnectionError` / 普通 `PyJWKClientError`（除未知 kid 外）→ `AuthProviderUnavailableError`，API 503。
   - 未知 kid（`Unable to find a signing key...`）→ `TokenInvalidError`，API 401。
   - 其他 PyJWT 解码错误保持现有映射。
2. `federated_claims.user_id` 返回前 trim；非空校验不变。
3. 增加测试：
   - 普通 `PyJWKClientError("JWKS endpoint returned 500")` → `AuthProviderUnavailableError`。
   - 现有未知 kid 测试继续通过。
   - discovery 成功：mock response `{"jwks_uri": "https://issuer.test/keys"}`，随后 fake JWK client 验证 token。
   - discovery HTTP 非 200 / 非法 JSON / 缺 `jwks_uri` → `AuthProviderUnavailableError`。
   - `user_id=" dev-admin "` 映射为 `dev-admin`。
4. 不改变公开 API、配置字段、其他 provider 行为。
5. 运行：

```bash
cd backend
uv sync --frozen
uv run ruff check .
uv run mypy src
uv run pytest tests/unit/test_auth_providers.py tests/api/test_me.py
uv run pytest
```

6. 更新 `tasks.md` T02-03 执行记录为完成，但不要填伪 commit。
7. 不执行 `git commit` / `git push`。

## 报告

说明修复点、discovery 测试结果、全量测试结果与剩余风险。
