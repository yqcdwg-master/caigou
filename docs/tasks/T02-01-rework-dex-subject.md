# 返工：修正 Dex subject 映射并完成 T02-01

你是受开发经理管理的员工 agent。T02-01 已完成 Dex 基础设施，但实测发现 Dex 的 `sub` 不等于 `staticPasswords.userID`。经理已通过实测确认可用 `federated:id` scope 取得稳定开发身份。

## 实测证据

请求 scope：

```text
openid profile email offline_access federated:id
```

Dex 2.41.1 `id_token` 包含：

```json
{
  "sub": "CglkZXYtYWRtaW4SBWxvY2Fs",
  "federated_claims": {
    "connector_id": "local",
    "user_id": "dev-admin"
  }
}
```

因此开发模式 `dex` 适配器必须使用 `federated_claims.user_id` 作为系统映射键，继续与 `iam.app_user.subject` 的 `dev-*` 值对齐；生产 `oidc` 模式仍使用标准 `sub`。业务代码依旧只依赖 `Principal`。

## 允许修改

- `docs/specs/SPEC-02-iam-and-data-scope/spec.md`
- `docs/specs/SPEC-02-iam-and-data-scope/tasks.md`
- `docs/tasks/T02-01-dex-oidc-dev.md`
- `docs/tasks/T02-03-oidc-principal-me.md`
- `frontend/.env.example`
- `backend/.env.example`
- `backend/README.md`
- `frontend/README.md`
- `infra/dex/config.yaml`（仅必要注释）
- `compose.yaml`（仅若命令仍有误）

不得修改其他实现代码。

## 必做修改

1. SPEC-02：
   - §6.1 写明 Dex `sub` 是 opaque，开发模式使用 `federated:id` 返回的 `federated_claims.user_id` 做系统内映射；生产仍用 `sub`。
   - §7.2/身份映射写明 `dex` provider 必须校验 `federated_claims.connector_id == "local"` 且 `user_id` 非空；缺失或不匹配返回 `TOKEN_INVALID`。
   - §9.4 前端默认 scope 增加 `federated:id`。
   - §9.5 修正 Compose 命令为 `["dex", "serve", "/etc/dex/config.yaml"]`，并说明本机/镜像 entrypoint 实测。
   - AC-01 可继续要求 `user.subject=dev-admin`，因为由适配器映射；补充开发门禁。
2. `frontend/.env.example` 的 `VITE_OIDC_SCOPE` 增加 `federated:id`。
3. 更新两个 README：删除“sub 是 opaque、T02-03 需按邮箱首次绑定”的错误建议，改为 `federated:id` 映射方案，并保留“生产不使用该开发适配”。
4. 更新 T02-01/T02-03 任务包，使后续员工明确使用 `federated_claims.user_id`。
5. 检查 `infra/dex/config.yaml` 和 `compose.yaml` 当前实际配置，只在必要时修正。

## 验证

```bash
docker compose config
curl -fsS http://localhost:5556/dex/.well-known/openid-configuration
rg -n "federated:id|federated_claims|CglkZXYtYWRtaW4|serve.*config.yaml" \
  docs/specs/SPEC-02-iam-and-data-scope \
  docs/tasks/T02-01-dex-oidc-dev.md docs/tasks/T02-03-oidc-principal-me.md \
  backend frontend infra compose.yaml
git diff --check
```

不得执行 `git commit` 或 `git push`。

## 报告

列出修正位置、最终开发 scope、Dex 身份映射规则和验证结果。
