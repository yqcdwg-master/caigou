# SPEC-02 执行任务

规则：

- 每个任务不超过 2 人日。
- 每个任务必须有修改范围和验证方式。
- 任务完成后勾选并记录证据。
- 发现范围外问题，新增任务或新开 Spec，不直接夹带。
- 规格阶段所有任务为 `TODO`；实现开始后按实际完成情况更新状态，标记 `DONE` 必须附执行记录证据。

| ID | 任务 | 修改范围 | 验证方式 | 人日 | 状态 |
| --- | --- | --- | --- | --- | --- |
| T02-01 | Dex Compose、开发用户与 OIDC 配置 | 根 `compose.yaml`、`infra/dex/config.yaml`、根/后端/前端 `.env.example`、`README` | `docker compose config`；`docker compose up -d dex`；访问 `http://localhost:5556/dex/.well-known/openid-configuration`；用开发用户手工完成登录；确认前端 scope 含 `federated:id` 且 `id_token.federated_claims.user_id` 为 `dev-*` | 1.0 | DONE |
| T02-02 | IAM 迁移、角色/权限基线、开发种子 | `backend/migrations/versions/20261212_0002_iam.py`、`backend/src/caigou/platform/iam/models.py`、`permissions.py`、`backend/src/caigou/cli/bootstrap_iam.py`、`seed_dev.py`、`backend/tests/integration/`、`backend/tests/unit/test_permissions.py`、`backend/tests/integration/test_migrations.py` | `alembic upgrade head → downgrade base → upgrade head`；`bootstrap_iam`、`seed_dev` 各执行两次无重复；`pytest tests/integration tests/unit/test_permissions.py`；`ruff check .`、`mypy src` | 1.5 | DONE |
| T02-03 | 后端 OIDC 校验、Principal、`/me`、认证依赖 | `backend/pyproject.toml`、`backend/uv.lock`、`backend/src/caigou/core/config.py`、`platform/iam/principal.py`、`auth.py`、`providers/*.py`、`repository.py`、`service.py`、`api/me.py`、`api/router.py`、`backend/tests/unit/test_auth_providers.py`、`backend/tests/api/` | 单元测试覆盖 RS256 合法/签名错误/过期/`nbf`/错误 issuer/错误 audience/非法算法；`dex` provider 用 `federated_claims.user_id` 映射且校验 `connector_id=="local"`，缺失/不匹配返回 `TOKEN_INVALID`；API 测试 `/me` 200 与 401 三类、`USER_DISABLED`、`USER_NOT_PROVISIONED`；`ruff check .`、`mypy src`、`pytest` | 2.0 | DONE |
| T02-04 | 数据范围策略与 IAM 用户查询负例 | `platform/iam/scope.py`、`repository.py`、`service.py`、`api/iam_users.py`、`api/router.py`、`backend/tests/unit/test_scope_policy.py`、`backend/tests/api/test_iam_users.py` | SELF/DEPT/ORG/ALL_AUDIT 列表断言；`orgId`/`deptId` 返回 403 `DATA_SCOPE_DENIED`；详情越权与不存在均 404；分页、`status`、`q`、排序白名单；SQL 过滤断言；`mypy src` | 1.5 | DONE |
| T02-05 | 安全审计、禁用用户与令牌异常 | `platform/iam/security_audit.py`、`service.py`、认证依赖、`audit` 写入测试、`backend/tests/api/`、`backend/tests/unit/test_auth_providers.py` | 断言 `AUTHZ_ACTION_DENIED`、`AUTHZ_SCOPE_DENIED`、`AUTH_USER_DISABLED` 审计行；JWKS 不可达 503 `AUTH_PROVIDER_UNAVAILABLE`；日志不含令牌/密码/完整 claims；停用用户立即拒绝 | 0.5 | DONE |
| T02-06 | 前端 OIDC PKCE 登录、callback 与会话 | `frontend/package.json`、`frontend/pnpm-lock.yaml`、`src/app/auth/AuthProvider.tsx`、`authConfig.ts`、`src/app/pages/LoginPage.tsx`、`AuthCallbackPage.tsx`、`src/shared/auth/tokenProvider.ts`、`session.ts`、`src/shared/api/client.ts`、`frontend/.env.example`、`src/test/mocks/oidc.ts` | `pnpm lint`、`pnpm typecheck`、`pnpm test`；mock OIDC 完成登录/回调测试；手工登录后检查 sessionStorage 有会话、localStorage 为空；401 后会话清理 | 1.5 | DONE |
| T02-07 | 前端路由守卫、`/me`、allowedActions 与退出 | `src/app/router.tsx`、`src/app/auth/RequireAuth.tsx`、`src/app/layout/AppLayout.tsx`、`src/shared/api/me.ts`、`iamUsers.ts`、`src/test/mocks/handlers.ts`、页面与组件测试 | 未登录跳转 `/login` 并保留 `returnTo`；`/me` 成功展示用户；`allowedActions` 驱动 `ActionButton`；401 清理会话；403 展示 `ProblemAlert` 和 `traceId`；不根据角色推断；`pnpm test` | 1.0 | DONE |
| T02-08 | CI、README 与验收证据 | `.github/workflows/backend.yml`、`.github/workflows/frontend.yml`、`backend/README.md`、`frontend/README.md`、根 `README`（如存在）、本 `spec.md`/`tasks.md` 证据章节 | CI 等价命令全部通过；迁移序列、bootstrap/seed、pytest、lint、typecheck、test、build；记录脱敏响应样例和审计样例；远端 CI 首跑记录待留档 | 0.5 | TODO |

## 执行记录

| 日期 | 任务 | 结果 | 证据 | 备注 |
| --- | --- | --- | --- | --- |
| 2026-12-12 | 规格设计 | 已完成 | 本 `spec.md`、`tasks.md` | 仅规格，不实现代码；所有任务 TODO |
| 2026-12-12 | T02-01 Dex 基础设施 | 已完成 | `infra/dex/config.yaml`、根 `compose.yaml`、`.env.example`、README；discovery 可访问；Dex 2.41.1 `id_token` 实测含 `federated_claims` | 修正 `sub` 为 opaque 的错误假设，开发身份改用 `federated:id` 的 `federated_claims.user_id` 映射 |
| 2026-12-12 | T02-01 返工（subject 映射） | 已完成 | 本 `spec.md` §6.1/§7.2/§9.4/§9.5/AC-01、`frontend/.env.example`、README、任务包 | 开发 scope 增加 `federated:id`；Compose 命令修正为 `["dex","serve","/etc/dex/config.yaml"]` |
| 2026-12-12 | T02-02 IAM 迁移与种子 | 已完成 | `20261212_0002` 迁移、IAM models/permissions、`bootstrap_iam`、`seed_dev`、迁移/幂等测试 | 本地验证：36 passed；角色 8、权限 5、组织 2、部门 3、用户 11、授权 11；二次执行创建数均为 0；prod 拒绝退出码 2 |
| 2026-12-12 | T02-03 认证适配器、Principal、`/me` | 已完成 | `platform/iam/{principal,auth,repository,service}.py`、`providers/{local,dex,oidc}.py`、`api/{auth,me}.py`、`tests/unit/test_auth_providers.py`、`tests/api/`；`uv sync --frozen`、`ruff check .`、`mypy src`、定向测试 52 passed、全量 80 passed/8 skipped | 返工修正 `PyJWKClientError`（继承 `PyJWTError`）捕获顺序，JWKS 普通故障映射 503；`federated_claims.user_id` trim；discovery mock 覆盖成功、非 200、非法 JSON、缺 `jwks_uri`；未执行 commit/push |
| 2026-12-12 | T02-04 数据范围与 IAM 查询 | 已完成 | `platform/iam/scope.py`、`api/iam_users.py`、repository/service 查询装配、`tests/unit/test_scope_policy.py`、`tests/api/test_iam_users.py`；`ruff check .`、`mypy src`、真实测试库全量 `124 passed` | bridge 任务主体 `TASK-20261212-143309-d36d5b`、摘要返工 `TASK-20261212-144516-a21d8d`；真实种子库验收 ORG-HQ=9、HQ-IT=4、ALL_AUDIT=11，越权/不存在详情均 404；返工补齐 SELF/DEPT 授权归属的 `orgIds/deptIds` 聚合；审计写入留待 T02-05 |
| 2026-12-12 | T02-05 安全审计与令牌异常 | 已完成 | `platform/iam/security_audit.py`、`api/auth.py`、`api/iam_users.py`、`api/me.py`、`tests/unit/test_security_audit.py`、`tests/api/test_iam_audit.py`；`ruff check .`、`mypy src`、真实测试库全量 `138 passed` | bridge 任务 `TASK-20261212-144833-4e3ff4`；真实库写入 `AUTHZ_ACTION_DENIED/MISSING_PERMISSION` 行并校验 actor/aggregate/trace/JSONB；审计失败不改变原 403；JWKS 不可达 503；日志断言不含令牌、密码、完整 claims；`CAIGOU_TRUSTED_PROXY_COUNT` 默认 0，负值启动失败 |
| 2026-12-12 | T02-06 前端 OIDC PKCE 登录 | 已完成 | `oidc-client-ts@3.5.0`、`react-oidc-context@3.3.1`、`app/auth/{authConfig,AuthProvider,session}.ts(x)`、登录/callback 页、`shared/auth/tokenProvider.ts`、`shared/api/client.ts`、OIDC mock 与测试；`pnpm install --frozen-lockfile`、`pnpm lint`、`pnpm typecheck`、`pnpm test`（11 文件/80 tests）、`pnpm build` 全部通过 | bridge 任务 `TASK-20261212-150310-973fe7`；Authorization Code + PKCE（code + S256，无 client secret）、user/state 均 sessionStorage、localStorage 为空、无 silent_redirect_uri/monitorSession、refresh token 续期；401 同步清理内存令牌、sessionStorage 和 UserManager 会话；真实 Dex 浏览器登录留待 T02-07 完成后验收 |
| 2026-12-12 | T02-07 路由守卫、`/me` 与 IAM 页面 | 已完成 | `RequireAuth`、`/me` 与 IAM API 类型客户端、IAM 用户列表页、`AppLayout` 用户/退出、TanStack Query 会话缓存清理、页面/守卫/API/缓存回归测试；`pnpm install --frozen-lockfile`、`pnpm lint`、`pnpm typecheck`、`pnpm test`（17 文件/104 tests）、`pnpm build` 全部通过 | bridge 任务 `TASK-20261212-151909-44278a`、返工 `TASK-20261212-153311-764879`；未登录访问 `/` 和 `/iam/users` 分别保留 `returnTo=%2F`、`%2Fiam%2Fusers`；真实 Dex 登录后 `/me` 展示管理员、IAM 列表可见、allowedActions 显示管理按钮；sessionStorage 有 OIDC user、localStorage 为空；退出后两类存储为空；篡改令牌触发真实 401 后回到登录页并清空 sessionStorage；返工修复换账号时 `/me`/IAM 查询缓存残留，认证下降沿与退出均 `queryClient.clear()` |
