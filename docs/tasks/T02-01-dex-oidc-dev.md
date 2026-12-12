# T02-01：Dex Compose、开发用户与 OIDC 配置

你是受开发经理管理的员工 agent。本任务只完成开发环境 Dex/OIDC 基础设施，不实现后端认证代码或前端登录代码。

## 必读

- `docs/specs/SPEC-02-iam-and-data-scope/spec.md`：§5.7、§9.4、§9.5、AC-01
- `docs/specs/SPEC-02-iam-and-data-scope/tasks.md`：T02-01
- 当前 `compose.yaml`
- `backend/.env.example`、`frontend/.env.example`
- `backend/README.md`、`frontend/README.md`

## 目标

1. 根 `compose.yaml` 增加固定版本 `dexidp/dex:v2.41.1` 服务，端口默认 `5556`，sqlite3 数据持久化到命名卷。
2. 新建 `infra/dex/config.yaml`，包含：
   - issuer `http://localhost:5556/dex`
   - public client `caigou-web`
   - redirect URI `http://localhost:5173/auth/callback`
   - `allowedOrigins: [http://localhost:5173]`
   - 启用 password DB，`skipApprovalScreen: true`
   - 11 个开发用户，`userID` 必须与 SPEC-02 §5.7 的 subject 完全一致；
   - 所有开发用户密码统一为 `password`，配置中只保存 bcrypt hash。
3. 使用本机可用的 `htpasswd -bnBC 10 "" password | tr -d ':\n'` 生成 bcrypt hash；不要自造 hash。
4. 更新 `backend/.env.example` 和 `frontend/.env.example`，至少加入 SPEC-02 §9.4 中本阶段需要的 OIDC 变量；值只使用开发默认，不加入密钥。
5. 更新 `backend/README.md` 和/或 `frontend/README.md` 的本地开发说明：
   - 如何启动 `dex`；
   - 开发登录地址；
   - 11 个开发账号邮箱；
   - 密码 `password` 仅限本地，禁止共享或生产使用；
   - 如何检查 discovery。
6. 如有必要可新增根 `README.md`，但不要复制大段 Spec。

## 开发身份映射约定（必须遵守）

Dex 2.41.1 实测 `id_token.sub` 是 opaque 编码（`dev-admin` 为 `CglkZXYtYWRtaW4SBWxvY2Fs`），**不等于** `staticPasswords.userID`，不能作为 `iam.app_user.subject`。

- 前端默认 scope 必须为 `openid profile email offline_access federated:id`；`frontend/.env.example` 和前后端 README 都要写明。
- Dex 收到 `federated:id` 后，会在 `id_token` 写入 `federated_claims: {connector_id: "local", user_id: "<userID>"}`。
- 后续 T02-03 的 `dex` 适配器使用 `federated_claims.user_id` 映射 `iam.app_user.subject`，并校验 `connector_id == "local"`；不使用 `sub`，不按邮箱绑定。
- 该映射仅用于开发 Dex；生产 `oidc` 模式仍使用标准 `sub`，README 必须保留“生产不使用该开发适配”的说明。
- 本任务不实现后端适配器，只负责 Dex 配置、scope 文档和验证证据。

## 禁止

- 不修改 `backend/src`、`backend/tests`、`frontend/src`、`frontend/package.json`、锁文件。
- 不修改 Alembic 迁移。
- 不实现登录页、callback、Principal、JWT 校验或 IAM 表。
- 不执行 `git commit` 或 `git push`。
- 不在仓库写入任何非开发密钥、公司 SSO 参数或真实密码。

## 验证

依次执行并记录结果：

```bash
docker compose config
docker compose up -d dex
docker compose ps dex
curl -fsS http://localhost:5556/dex/.well-known/openid-configuration
```

使用 discovery 返回的 `authorization_endpoint` 手工打开一次登录页，确认至少 `admin@example.com / password` 可以完成密码登录并跳转到 callback（callback 页面可能尚未实现，出现 404 属预期，但 URL 必须带 `code` 与 `state`）。请求 scope 必须包含 `federated:id`；如能取得 `id_token`，解码确认 `federated_claims.connector_id == "local"` 且 `federated_claims.user_id == "dev-admin"`，并记录该证据。若无法进行浏览器操作，至少用 Dex 的 discovery 和容器日志验证服务正常，并在报告中如实说明未完成的手工浏览器步骤。

Compose 命令必须是 `["dex", "serve", "/etc/dex/config.yaml"]`。该镜像 entrypoint 为 `/usr/local/bin/docker-entrypoint`，默认 Cmd 含 `dex` 可执行文件名；写成 `["serve", ...]` 会因找不到 `serve` 而反复退出。

最终保持 `dex` 容器运行，便于后续任务联调。

## 报告

列出修改文件、Dex 用户清单、最终开发 scope、Dex 身份映射规则（`federated_claims.user_id`，`connector_id=local`）、实际验证结果、commit 由经理执行、遗留风险。报告不得声称未执行的浏览器步骤已通过。
