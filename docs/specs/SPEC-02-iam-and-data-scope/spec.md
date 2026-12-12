# SPEC-02 IAM 与数据范围

| 项目 | 内容 |
| --- | --- |
| Spec 编号 | SPEC-02 |
| 状态 | DONE（本地验收与远端 CI 首跑均通过） |
| 负责人 | 后端 + 前端 |
| 目标完成日 | 待排期 |
| 预计人日 | 9.5，必须小于等于 10 |
| 上游任务 | E02-01、E02-02、E02-05 |
| 依赖 Spec | SPEC-00（后端基础，本地验收通过）、SPEC-01（前端基础，本地验收通过） |
| 被依赖 Spec | SPEC-03、SPEC-04、SPEC-06 及后续业务 Spec |
| 覆盖 AC/NFR | AC-007、NFR-001、REQ-AUTH-001～004 |
| 身份方案 | 开发环境 Dex（轻量 OIDC Provider）；生产替换公司 OIDC/SSO |

## 1. 结果

完成后：

- 开发人员可以在本地 Compose 启动 Dex，用预置开发用户通过 Authorization Code + PKCE 登录前端。
- 前端拿到 OIDC 令牌后调用后端受保护 API；后端校验 issuer、audience、签名、`exp/nbf`，把外部身份映射为系统内 `Principal`。
- `GET /api/v1/me` 返回当前用户、组织、部门、角色和 `allowedActions`。
- 管理员和审计用户可以在 IAM 用户查询面看到按 `SELF/DEPT/ORG/ALL_AUDIT` 范围过滤后的用户，无法通过 URL 参数扩大范围。
- 缺失、过期、错误 audience 令牌返回 401 problem+json；无动作权限返回 403；越权详情返回 404，不泄露对象存在性；禁用用户被拒绝。
- 越权、令牌拒绝和禁用用户访问写入安全审计或结构化安全日志，携带 `traceId`。
- 业务代码只依赖 `Principal` 和权限/范围接口，不依赖 Dex 或任何 OIDC SDK 类型；生产切换公司 OIDC/SSO 时替换适配器即可。
- 前端未登录跳转登录、登录成功进入应用、401 清理会话、403 展示 problem 错误和 `traceId`。

本 Spec 只交付 IAM 数据面，不交付业务申请、订单等业务数据。

## 2. 范围

- Dex 加入根 `compose.yaml`；提供 public SPA client、静态开发用户和开发配置说明。
- 前端 OIDC Authorization Code + PKCE 登录、callback、退出、会话存储和续期策略。
- 后端认证适配器：
  - `AuthProvider` 接口；
  - `local`（仅测试/本地，禁止生产）、`dex`（开发环境，校验 `id_token`）、`oidc`（生产，默认校验 JWT access token）三种配置模式。
- 后端 `Principal` 构建：`user_id`、`subject`、`display_name`、`email`、`status`、`org_ids`、`dept_ids`、`roles`、`permissions`、`scope_types`。
- 新增迁移 `20261212_0002_iam`：`iam.role`、`iam.user_role`、`iam.role_permission`。
- 权限注册表：编码 `<resource>:<action>`，集中注册、启动校验，后续业务 Spec 通过注册函数扩展。
- 角色、权限基线通过独立 `bootstrap_iam` 命令幂等写入；开发组织、部门、用户通过独立 `seed_dev` 命令写入，二者都不写入 Alembic migration。
- `GET /api/v1/me`。
- 最小 IAM 受控查询面：`GET /api/v1/iam/users`、`GET /api/v1/iam/users/{id}`。
- 数据范围策略 `SELF`、`DEPT`、`ORG`、`ALL_AUDIT` 的 SQL 过滤和对象级检查；`CATEGORY`、`ASSIGNED` 只定义接口和接入点。
- 401/403/404 错误映射、禁用用户检查、安全审计和结构化安全日志。
- 前端路由守卫、`/me` 查询、`allowedActions` 接入现有 `ActionButton`。
- 后端和前端 CI 门禁、README、验收证据。

## 3. 非目标

- 不实现真实公司 OIDC/SSO 接入参数；公司参数未确认，Dex 仅用于开发和测试。
- 不实现业务申请、材料审核、案件、询价、报价、授标、订单、验收、财务、关闭和导出 API。
- 不实现用户、角色、权限的管理写接口（创建、停用、改角色、改范围）。本 Spec 只给 ADMIN 预留 `iam_user:manage`、`iam_role:manage` 权限码，写接口进入后续 IAM 管理 Spec。
- 不实现 `CATEGORY`、`ASSIGNED` 数据范围，因为本 Spec 没有品类表和分配表；不伪造 `base.category`、`case`、`acceptance` 等业务表。
- 不实现附件、审计查询、通知、Outbox Worker。
- 不引入服务端会话、Cookie 会话或 BFF；前端直接使用 OIDC public client。
- 不实现多因素认证、密码找回、账号注册、供应商登录。
- 不引入移动端或小于 1280px 的适配。
- 不修改 `docs/05` 业务决策；发现冲突记录在本 Spec 第 16 节。

## 4. 业务规则

| 编号 | 规则 | 来源 |
| --- | --- | --- |
| BR-01 | 生产优先使用公司 OIDC/SSO；系统只保存 `subject`、显示名、邮箱、状态和组织映射。 | docs/06 7.1 |
| BR-02 | 用户停用后，高风险请求每次检查用户状态，不能只看令牌签发时状态。 | docs/06 7.1 |
| BR-03 | 一个用户可拥有多个角色；职责分离优先于角色叠加。管理员默认不能访问业务数据。 | docs/06 7.2 |
| BR-04 | 权限编码格式为 `<resource>:<action>`，服务端集中注册并通过 `/me` 返回页面可用动作；页面隐藏按钮不是安全控制。 | docs/06 7.3 |
| BR-05 | 数据范围由服务端根据角色、组织/部门成员关系计算，不接受客户端传入范围覆盖。 | docs/06 7.4、NFR-001 |
| BR-06 | 列表查询在 SQL 层拼接授权谓词；详情、写操作和导出执行对象级检查。禁止先查出再在页面判断。 | docs/06 7.4 |
| BR-07 | 材料审核不允许本人审核自己的材料，且无自审例外。 | docs/05 D-006、docs/06 7.5 |
| BR-08 | 所有拒绝访问、越权尝试和高风险配置变更写入安全审计。 | docs/06 7.6、13.6 |
| BR-09 | 日志不记录完整令牌、密码、身份证号、银行账号和附件正文。 | docs/06 13.6 |
| BR-10 | 生产禁止默认管理员密码、默认加密密钥和调试端点；本 Spec 的生产模式禁止 Dex 静态密码和本地测试密钥。 | docs/06 13.3 |

本 Spec 不新增业务规则。

## 5. 数据变化

### 5.1 迁移

| 项 | 内容 |
| --- | --- |
| 保留迁移 | `20261212_0001_foundation`，不修改其内容 |
| 新增迁移 | `20261212_0002_iam`，`down_revision = "20261212_0001"` |
| 新增表 | `iam.role`、`iam.user_role`、`iam.role_permission` |
| 历史数据 | 当前无生产数据；基线角色/权限由 `bootstrap_iam` 写入，开发用户由 `seed_dev` 写入 |
| 回滚 | `downgrade()` 按外键逆序删除新表；`20261212_0001` 保持不变 |

不新增 `iam.permission` 和 `iam.data_scope` 表：

- 权限编码由代码注册表作为唯一事实来源，`role_permission.permission_code` 只保存授权关系；避免代码注册表和数据库权限表双写漂移。
- 数据范围绑定在 `user_role.scope_type` 和 `user_role.org_id/dept_id` 上，不单独建 `data_scope` 表。
- 该选择与 docs/06 4.4 的表清单存在差异，记录为待确认项 Q-01。

### 5.2 `iam.role`

| 字段 | 类型 | 约束 |
| --- | --- | --- |
| `id` | UUID | PK `pk_role` |
| `code` | varchar(64) | NOT NULL，UNIQUE `uq_role_code` |
| `name` | varchar(200) | NOT NULL |
| `role_type` | varchar(32) | NOT NULL，CHECK `role_type IN ('BUSINESS','PLATFORM','INTEGRATION')` |
| `default_scope` | varchar(32) | NOT NULL，CHECK `default_scope IN ('SELF','DEPT','ORG','CATEGORY','ASSIGNED','ALL_AUDIT','NONE')` |
| `status` | varchar(32) | NOT NULL，默认 `ACTIVE`，CHECK `status IN ('ACTIVE','INACTIVE')` |
| `version` | integer | NOT NULL，默认 1 |
| `created_at` / `updated_at` | timestamptz | NOT NULL，默认 `now()` |
| `created_by` / `updated_by` | UUID | 可空 |

索引：`ix_role_status(status)`。

`default_scope` 只用于创建 `user_role` 时的默认值和文档展示；实际授权以 `user_role.scope_type` 为准。

### 5.3 `iam.user_role`

| 字段 | 类型 | 约束 |
| --- | --- | --- |
| `id` | UUID | PK `pk_user_role` |
| `user_id` | UUID | NOT NULL，FK → `iam.app_user.id` `ON DELETE RESTRICT` |
| `role_id` | UUID | NOT NULL，FK → `iam.role.id` `ON DELETE RESTRICT` |
| `org_id` | UUID | 可空，FK → `iam.organization.id` `ON DELETE RESTRICT` |
| `dept_id` | UUID | 可空，FK → `iam.department.id` `ON DELETE RESTRICT` |
| `scope_type` | varchar(32) | NOT NULL，CHECK `scope_type IN ('SELF','DEPT','ORG','ALL_AUDIT')` |
| `status` | varchar(32) | NOT NULL，默认 `ACTIVE`，CHECK `status IN ('ACTIVE','INACTIVE')` |
| `version` | integer | NOT NULL，默认 1 |
| `created_at` / `updated_at` | timestamptz | NOT NULL，默认 `now()` |
| `created_by` / `updated_by` | UUID | 可空 |

唯一约束：`uq_user_role_scope (user_id, role_id, org_id, dept_id)`，使用 PostgreSQL 16 的 `NULLS NOT DISTINCT`，避免同一用户同一角色的空范围重复授权。

范围组合 CHECK `ck_user_role_scope_shape`：

```sql
(scope_type = 'SELF')
OR (scope_type = 'DEPT' AND org_id IS NOT NULL AND dept_id IS NOT NULL)
OR (scope_type = 'ORG' AND org_id IS NOT NULL AND dept_id IS NULL)
OR (scope_type = 'ALL_AUDIT' AND org_id IS NULL AND dept_id IS NULL)
```

语义：

- `SELF`：`org_id/dept_id` 可空，也可记录用户归属；不因此获得组织/部门数据范围。
- `DEPT`：必须同时记录 `org_id` 和 `dept_id`，便于按组织查询和校验。
- `ORG`：只记录 `org_id`。
- `ALL_AUDIT`：不绑定组织，只读全量。
- `department.org_id` 必须等于 `user_role.org_id`，由应用层在写入/种子时校验；本 Spec 不新增跨表数据库约束。

索引：`ix_user_role_user(user_id)`、`ix_user_role_role(role_id)`、`ix_user_role_org_dept(org_id, dept_id)`、`ix_user_role_status(status)`。

停用授权使用 `status='INACTIVE'`，不物理删除，保留审计线索。

### 5.4 `iam.role_permission`

| 字段 | 类型 | 约束 |
| --- | --- | --- |
| `role_id` | UUID | NOT NULL，FK → `iam.role.id` `ON DELETE RESTRICT`，PK 组成列 |
| `permission_code` | varchar(120) | NOT NULL，PK 组成列 |
| `created_at` / `updated_at` | timestamptz | NOT NULL，默认 `now()` |

约束：

- PK `pk_role_permission (role_id, permission_code)`。
- CHECK `permission_code ~ '^[a-z][a-z0-9_]*:[a-z][a-z0-9_]*$'`。
- 索引 `ix_role_permission_code(permission_code)`。
- 关联表不单独设置 `version`；角色版本变化时由应用服务整体处理授权。

### 5.5 角色基线

由 `bootstrap_iam` 幂等写入，所有环境共用：

| 角色编码 | 名称 | 类型 | 默认范围 | SPEC-02 授予的权限 |
| --- | --- | --- | --- | --- |
| `APPLICANT` | 申请人 | BUSINESS | `SELF` | 无（业务权限后续 Spec 注册） |
| `BUYER` | 采购员 | BUSINESS | `ORG` | 无（业务权限后续 Spec 注册） |
| `PURCHASE_MANAGER` | 采购负责人 | BUSINESS | `ORG` | 无（业务权限后续 Spec 注册） |
| `RECEIVER` | 验收人 | BUSINESS | `ASSIGNED` | 无（验收权限进入 SPEC-15） |
| `FINANCE_CLERK` | 财务状态登记人 | BUSINESS | `ORG` | 无（财务权限进入 SPEC-16） |
| `AUDITOR` | 审计用户 | PLATFORM | `ALL_AUDIT` | `iam_user:read` |
| `ADMIN` | 管理员 | PLATFORM | `ORG` | `iam_user:read`、`iam_user:manage`、`iam_role:read`、`iam_role:manage` |
| `INTEGRATION` | 集成账号 | INTEGRATION | `NONE` | 无；禁止页面登录 |

说明：

- `RECEIVER` 的 `ASSIGNED` 在 SPEC-02 没有分配表，开发种子以 `SELF` 授权记录其归属；`ASSIGNED` 在 SPEC-15 接入。
- 管理员只管理 IAM 数据，不获得任何业务权限；如需业务数据必须额外授予业务角色。
- `iam_user:manage`、`iam_role:manage` 在本 Spec 无写接口，仅为后续 IAM 管理功能预留并出现在 `/me` 的 `allowedActions` 中。

### 5.6 权限注册表

代码位置建议 `backend/src/caigou/platform/iam/permissions.py`，至少注册：

| 权限编码 | 说明 | 拥有 Spec |
| --- | --- | --- |
| `iam_user:read` | 读取 IAM 用户目录 | SPEC-02 |
| `iam_user:manage` | 管理 IAM 用户（预留） | SPEC-02 |
| `iam_role:read` | 读取角色与授权关系 | SPEC-02 |
| `iam_role:manage` | 管理角色与授权（预留） | SPEC-02 |

规则：

- 编码格式固定为 `<resource>:<action>`，小写字母、数字和下划线；使用正则 `^[a-z][a-z0-9_]*:[a-z][a-z0-9_]*$`。
- 注册表在进程启动时构建；`bootstrap_iam` 校验所有 `role_permission.permission_code` 均已在注册表存在，否则拒绝写入并报错。
- 后续业务 Spec 在自身模块导入时调用 `register_permission(code, owner_spec, description)`；重复编码或格式非法直接启动失败。
- 业务权限（如 `pr:create`、`case:read`）由所属 Spec 注册和授权，本 Spec 不提前声明、不提前授予。
- docs/06 7.3 的 `config:manage` 是管理员对配置、模板、方式和扩展的粗粒度权限，本 Spec 不把它用于 IAM 查询；IAM 使用更细的 `iam_user:*`、`iam_role:*`。`audit:read`、`export:create` 等由所属 Spec 注册。
- `/me.allowedActions` 只返回当前用户权限集合，排序稳定，作为前端展示依据，不是安全边界。

### 5.7 开发种子数据

`seed_dev` 与 Dex 静态用户一一对应。建议固定 `subject`，与 Dex `staticPasswords.userID` 完全一致：

| subject | 邮箱 | 显示名 | 角色 | 范围 |
| --- | --- | --- | --- | --- |
| `dev-applicant` | `applicant@example.com` | 张申请 | `APPLICANT` | `SELF`，归属 `HQ/IT` |
| `dev-applicant-2` | `applicant2@example.com` | 李申请 | `APPLICANT` | `SELF`，归属 `ORG2/IT2` |
| `dev-buyer` | `buyer@example.com` | 王采购 | `BUYER` | `ORG`，`HQ` |
| `dev-dept-buyer` | `deptbuyer@example.com` | 赵采购 | `BUYER` | `DEPT`，`HQ/IT` |
| `dev-manager` | `manager@example.com` | 孙负责 | `PURCHASE_MANAGER` | `ORG`，`HQ` |
| `dev-manager-2` | `manager2@example.com` | 周负责 | `PURCHASE_MANAGER` | `ORG`，`HQ` |
| `dev-receiver` | `receiver@example.com` | 吴验收 | `RECEIVER` | `SELF`，归属 `HQ/IT`（真正的 `ASSIGNED` 在 SPEC-15） |
| `dev-finance` | `finance@example.com` | 郑财务 | `FINANCE_CLERK` | `ORG`，`HQ` |
| `dev-auditor` | `auditor@example.com` | 钱审计 | `AUDITOR` | `ALL_AUDIT` |
| `dev-admin` | `admin@example.com` | 管理员 | `ADMIN` | `ORG`，`HQ` |
| `dev-disabled` | `disabled@example.com` | 停用用户 | `APPLICANT` | `SELF`，`HQ/IT`，`app_user.status=DISABLED` |

组织与部门：

- `ORG-HQ` / 总部；部门 `HQ-IT`、`HQ-FIN`。
- `ORG2` / 第二公司；部门 `ORG2-IT`。

要求：

- `seed_dev` 必须幂等，重复执行不产生重复记录。
- `seed_dev` 在 `CAIGOU_ENVIRONMENT=prod` 时拒绝执行。
- `bootstrap_iam` 可在任意环境执行，只写角色和角色权限，不写用户。
- 种子不写入 Alembic migration。
- 开发密码由 Dex 配置决定，种子命令不保存密码。
- `dev-disabled` 的 `app_user.status` 为 `DISABLED`，但 Dex 仍可签发令牌，用于验证 `USER_DISABLED`。

## 6. API 变化

### 6.1 认证协议

- 前端使用 OIDC Authorization Code + PKCE（`S256`），public client，不在浏览器保存 client secret。
- 请求头：`Authorization: Bearer <token>`。
- 响应头始终返回 `X-Trace-Id`；错误统一 `application/problem+json`。
- JSON 字段 `camelCase`；ID 为 UUID 字符串；时间 ISO 8601；分页使用 `page`（从 0 开始）和 `size`（默认 20，最大 100）。

开发环境令牌选择：

- Dex 的 `access_token` 在默认配置下是 opaque token，不能直接按 JWT 校验；`id_token` 是 JWT。
- 因此 `dex` 模式使用 **`id_token` 作为开发环境 API Bearer token**，校验 `issuer` 和 `audience = client_id`。
- 这是**开发环境适配**，不是长期生产方案。`id_token` 设计给客户端使用，包含身份声明，不适合作为长期 API 凭证。
- 生产 `oidc` 模式默认校验 **JWT access token**，并要求公司 IdP 为 API 注册独立 audience。若公司只签发 opaque access token，生产接入任务必须实现 `userinfo`/introspection 适配器（本 Spec 预留接口，不实现具体公司参数）。
- 不允许把“开发环境用 `id_token`”静默带入生产；启动守卫在 `environment=prod` 时拒绝 `dex` 模式。

开发环境身份键（Dex）：

- Dex 2.41.1 的 `sub` 是 opaque 编码（实测 `dev-admin` 为 `CglkZXYtYWRtaW4SBWxvY2Fs`），不等于 `staticPasswords.userID`，**不能**直接作为 `iam.app_user.subject`。
- 前端请求 scope 必须包含 `federated:id`，即 `openid profile email offline_access federated:id`；Dex 会把连接器身份写入 `id_token.federated_claims`（`connector_id=local`、`user_id=<staticPasswords.userID>`）。
- 开发 `dex` 适配器使用 `federated_claims.user_id` 作为系统映射键，与 `iam.app_user.subject` 的 `dev-*` 值对齐；不使用 opaque `sub`，也不按邮箱首次绑定。
- 生产 `oidc` 模式仍使用标准 `sub` 作为身份键；`federated:id` 与 `federated_claims` 仅用于 Dex 开发适配，不得带入生产。
- Dex discovery 的 `scopes_supported` 不广告 `federated:id`，但该 scope 在 Dex 2.41.1 中可用；以实测 `id_token` 是否含 `federated_claims` 为验收依据。

### 6.2 端点

| 方法 | 路径 | 说明 | 幂等 | 并发 |
| --- | --- | --- | --- | --- |
| `GET` | `/api/v1/me` | 当前用户、组织、部门、角色、范围、`allowedActions` | 是 | 无 |
| `GET` | `/api/v1/iam/users` | IAM 用户列表，按服务端数据范围过滤 | 是 | 无 |
| `GET` | `/api/v1/iam/users/{id}` | IAM 用户详情和授权关系，对象级范围检查 | 是 | 无 |

本 Spec 不新增写接口。

### 6.3 `GET /api/v1/me`

认证：需要有效且未禁用用户，无额外动作权限。

响应 `200`：

```json
{
  "user": {
    "id": "0b8e0f2a-6e37-5b7f-9a3a-0f4f4f4f4f4f",
    "subject": "dev-admin",
    "displayName": "管理员",
    "email": "admin@example.com",
    "status": "ACTIVE"
  },
  "organizations": [
    { "id": "…", "code": "ORG-HQ", "name": "总部" }
  ],
  "departments": [],
  "roles": [
    { "code": "ADMIN", "name": "管理员" }
  ],
  "scopes": [
    { "type": "ORG", "orgId": "…", "deptId": null }
  ],
  "allowedActions": [
    "iam_role:manage",
    "iam_role:read",
    "iam_user:manage",
    "iam_user:read"
  ]
}
```

规则：

- `organizations`、`departments` 只返回当前用户被授权或归属的启用记录，按 `code` 排序。
- `roles` 只返回启用的角色。
- `scopes` 返回当前生效的授权范围，便于前端展示；前端仍不得据此自行推断业务权限。
- `allowedActions` 为全局动作集合，不从对象状态推断；对象级动作在后续业务详情接口返回。
- `lastLoginAt` 在认证成功后可更新 `app_user.last_login_at`（同一事务提交失败不影响认证结果时可仅记录日志，不作为本 Spec 验收项）。

### 6.4 `GET /api/v1/iam/users`

认证：`Authorization` + `iam_user:read`。

查询参数：

| 参数 | 类型 | 规则 |
| --- | --- | --- |
| `page` | integer | 默认 0，最小 0 |
| `size` | integer | 默认 20，1～100 |
| `status` | string | 可选，`ACTIVE` 或 `DISABLED` |
| `q` | string | 可选，1～100 字符，按 `display_name` 或 `email` 不区分大小写包含匹配 |
| `sort` | string | 可选，白名单 `displayName`、`email`、`status`、`createdAt`，格式 `field,asc|desc`，默认 `displayName,asc` |
| `orgId` | UUID | **不接受**；出现即返回 403 `DATA_SCOPE_DENIED` |
| `deptId` | UUID | **不接受**；出现即返回 403 `DATA_SCOPE_DENIED` |

`orgId`、`deptId` 不是可用的筛选参数。服务端必须识别它们并拒绝，防止客户端尝试覆盖范围；响应不返回任何数据。

响应 `200`：

```json
{
  "data": [
    {
      "id": "…",
      "displayName": "王采购",
      "email": "buyer@example.com",
      "status": "ACTIVE",
      "roles": ["BUYER"],
      "orgIds": ["…"],
      "deptIds": ["…"]
    }
  ],
  "page": {
    "number": 0,
    "size": 20,
    "totalElements": 1,
    "totalPages": 1
  }
}
```

规则：

- 列表只返回摘要字段；`roles`、`orgIds`、`deptIds` 基于启用授权聚合。
- 未提供 `status` 时返回 `ACTIVE` 和 `DISABLED`，便于管理员发现停用账号；提供时精确过滤。
- SQL 层追加数据范围谓词，禁止全量读取后在应用层过滤。
- `totalElements` 必须与过滤后的结果一致。
- 无匹配结果返回空 `data` 和 `totalElements=0`，不返回 403。
- 同一用户多次授权只出现一次。
- 默认排除 `INTEGRATION` 账号吗？不排除；它们没有页面登录，但作为 IAM 用户可被管理员查看。本 Spec 种子不创建集成账号。

### 6.5 `GET /api/v1/iam/users/{id}`

认证：`Authorization` + `iam_user:read`。

响应 `200`：

```json
{
  "id": "…",
  "subject": "dev-buyer",
  "displayName": "王采购",
  "email": "buyer@example.com",
  "status": "ACTIVE",
  "createdAt": "2026-12-12T10:30:00+08:00",
  "updatedAt": "2026-12-12T10:30:00+08:00",
  "assignments": [
    {
      "roleCode": "BUYER",
      "roleName": "采购员",
      "scopeType": "ORG",
      "orgId": "…",
      "orgCode": "ORG-HQ",
      "deptId": null,
      "deptCode": null,
      "status": "ACTIVE"
    }
  ]
}
```

对象级规则：

- 调用者缺少 `iam_user:read` → 403 `ACCESS_DENIED`。
- 调用者有 `iam_user:read`，但目标不存在或不在数据范围 → 404 `RESOURCE_NOT_FOUND`。两者使用相同的响应结构和耗时特征，避免泄露对象存在性。
- 目标在范围内 → 200。
- 越权尝试写入安全审计，但响应仍为 404。

### 6.6 错误契约

所有错误使用 `application/problem+json`，包含 `type`、`title`、`status`、`code`、`instance`、`traceId`；可选 `detail`、`fieldErrors`、`details`。

| HTTP | code | 场景 | 是否写安全审计 |
| --- | --- | --- | --- |
| 401 | `UNAUTHENTICATED` | 缺少 `Authorization` 或不是 Bearer | 否；结构化安全日志 |
| 401 | `TOKEN_INVALID` | 令牌格式错误、签名失败、issuer/audience 不匹配、算法不允许；`dex` 模式 `federated_claims` 缺失或 `connector_id/user_id` 无效 | 否；结构化安全日志 |
| 401 | `TOKEN_EXPIRED` | `exp` 已过期或 `nbf` 晚于当前时间（含允许时钟偏移） | 否；结构化安全日志 |
| 403 | `USER_DISABLED` | 令牌有效，但 `app_user.status=DISABLED` | 是 |
| 403 | `USER_NOT_PROVISIONED` | 令牌有效，但系统无对应 `app_user` | 是（aggregate 使用 nil UUID，`details.subject` 仅记录不可逆摘要或不记录） |
| 403 | `ACCESS_DENIED` | 缺少动作权限 | 是 |
| 403 | `DATA_SCOPE_DENIED` | 客户端尝试传 `orgId/deptId` 覆盖范围；后续写操作的对象级范围拒绝 | 是 |
| 404 | `RESOURCE_NOT_FOUND` | 对象不存在，或存在但超出数据范围 | 是（仅越权场景，响应不区分） |
| 422 | `VALIDATION_FAILED` | 分页、排序、`q`、状态值非法 | 否 |
| 503 | `AUTH_PROVIDER_UNAVAILABLE` | JWKS/IdP 暂时不可达 | 否；结构化日志和告警 |

错误码命名说明：

- 动作权限拒绝统一采用 docs/06 6.4 定义的 `ACCESS_DENIED`；范围拒绝使用 `DATA_SCOPE_DENIED`，两者不得混用。
- 不在响应中返回令牌内容、完整 claims、堆栈或内部地址。

404 与 403 的边界：

- 动作级拒绝（无 `iam_user:read`）返回 403 `ACCESS_DENIED`。
- 通过动作权限后，对象级范围失败统一返回 404 `RESOURCE_NOT_FOUND`，避免通过状态码枚举对象。
- 客户端显式传入 `orgId/deptId` 视为范围覆盖攻击，返回 403 `DATA_SCOPE_DENIED`。
- 后续写接口的对象级范围失败按 docs/06 使用 403 `DATA_SCOPE_DENIED`；若对象本身不可感知，使用 404。

## 7. 权限与数据范围

### 7.1 `Principal`

业务代码只依赖以下不可变对象，不直接依赖 `id_token`、JWT claims 或 OIDC SDK 类型：

```python
from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True, slots=True)
class Principal:
    user_id: UUID
    subject: str
    display_name: str
    email: str
    status: str                 # ACTIVE | DISABLED
    org_ids: frozenset[UUID]    # 仅 ORG 授权带来的组织范围
    dept_ids: frozenset[UUID]   # 仅 DEPT 授权带来的部门范围
    roles: frozenset[str]
    permissions: frozenset[str]
    scope_types: frozenset[str] # SELF | DEPT | ORG | ALL_AUDIT
```

说明：

- `org_ids` / `dept_ids` 是**授权范围**，不是用户归属列表。`SELF` 授权即使记录 `org_id/dept_id`，也不加入 `org_ids/dept_ids`。
- `scope_types` 是任务要求字段之外的最小补充，用于范围策略分支；业务代码仍不需要知道具体 IdP。
- 禁用用户不构建可用 `Principal`；认证依赖直接返回 403 `USER_DISABLED`。
- `permissions` 来自 `user_role -> role_permission`，只包含启用授权和启用角色。

### 7.2 `AuthProvider`

```python
from dataclasses import dataclass
from typing import Mapping, Protocol


@dataclass(frozen=True, slots=True)
class VerifiedIdentity:
    subject: str
    issuer: str
    audience: str
    email: str | None
    display_name: str | None
    # 仅用于适配器内部审计摘要；不得写入日志或响应
    claims: Mapping[str, object]


class AuthProvider(Protocol):
    name: str

    async def verify(self, token: str) -> VerifiedIdentity: ...
```

配置模式：

| `CAIGOU_AUTH_PROVIDER` | 用途 | 令牌 | 生产是否允许 |
| --- | --- | --- | --- |
| `local` | 单元测试、无 IdP 的本地联调 | HS256 测试 JWT，密钥由 `CAIGOU_LOCAL_JWT_SECRET` 提供 | 否 |
| `dex` | 开发环境 Dex | `id_token` JWT | 否 |
| `oidc` | 生产公司 OIDC/SSO | 默认 JWT access token；opaque token 需 `userinfo` 适配 | 是 |

启动守卫：

- `environment=prod` 时只允许 `oidc`；`dex`、`local` 直接启动失败。
- `local` 只允许 `environment in {local,test}`，且密钥不得为空或等于示例值。
- `dex` 只允许非生产环境，启动时输出一次明确警告。
- `oidc` 必须配置 issuer、audience、JWKS URL（或 discovery URL）和允许算法。
- 生产环境 `debug=true`、默认密钥、示例 issuer 均拒绝启动。

`oidc` 适配器要求：

- 校验 `iss` 与配置完全一致（字符串比较，去除末尾斜杠需显式规范化）。
- 校验 `aud` 包含配置的 API audience。
- 校验签名；只允许配置白名单算法，默认 `RS256`；禁止 `none` 和 HS*。
- 校验 `exp`、`nbf`（如存在）、`iat`（如存在）、`sub` 必填；允许时钟偏移默认 60 秒。
- 使用 JWKS 缓存：默认 TTL 300 秒，未知 `kid` 时刷新一次并限流；HTTP 超时 5 秒。
- JWKS 不可达返回 503 `AUTH_PROVIDER_UNAVAILABLE`，不得降级为“跳过校验”。

身份映射要求（通用）：

- `email` 缺失时不得创建 `app_user`，返回 403 `USER_NOT_PROVISIONED` 并记录原因。
- `display_name` 缺失时回退为邮箱 `@` 前部分，仅用于展示。
- `app_user.email` 仍受唯一约束；同一邮箱映射到不同 `subject` 时按冲突处理并告警。

生产 `oidc` 适配器：

- `sub` 必填，并作为 `iam.app_user.subject` 的唯一身份键；邮箱变化不改变身份。
- 不使用 `federated_claims`；生产 IdP 不应依赖 Dex 专有 claim。

开发 `dex` 适配器：

- 必须校验 `federated_claims.connector_id == "local"` 且 `federated_claims.user_id` 为非空字符串。
- 使用 `federated_claims.user_id` 作为 `iam.app_user.subject` 的映射键，例如 `dev-admin` 映射到 `iam.app_user.subject='dev-admin'`。
- **不得**使用 `id_token.sub` 作为系统身份键，也不得用邮箱做首次绑定；`sub` 仅保留在适配器内部，不进入 `Principal`。
- `federated_claims` 缺失、`connector_id` 缺失或不等于 `local`、`user_id` 缺失/为空/类型错误时，返回 401 `TOKEN_INVALID`（结构化安全日志 `reason=FEDERATED_CLAIMS_INVALID`），不得回退到 `sub`、邮箱或其他 claim。
- 该规则仅适用于 `dex` provider；`local` 测试 provider 和 `oidc` 生产 provider 不使用 `federated_claims`。

生产 OIDC 切换步骤（不假设公司参数）：

1. 配置 `CAIGOU_AUTH_PROVIDER=oidc`、issuer、audience、JWKS/discovery URL。
2. 确认 IdP 为 API 签发的 access token 是 JWT；若为 opaque，实施 `userinfo` 适配器并用 `sub/email/name` 映射 `VerifiedIdentity`。
3. 在 IdP 注册 SPA public client 和精确 redirect URI，不配置 client secret。
4. 将公司用户/组的 `sub` 与 `iam.app_user.subject` 对齐；首次登录可自动创建用户或由管理员预置，策略记录在待确认项 Q-04。
5. 关闭 Dex 和开发静态密码。

### 7.3 数据范围

| 范围 | IAM 用户目录谓词 | 适用角色 | 本 Spec 状态 |
| --- | --- | --- | --- |
| `SELF` | `app_user.id = :principal_user_id` | 申请人 | 已实现 |
| `DEPT` | 目标用户存在启用 `user_role`，且 `dept_id IN :principal_dept_ids` | 部门采购角色 | 已实现 |
| `ORG` | 目标用户存在启用 `user_role`，且 `org_id IN :principal_org_ids` | 公司级采购员、负责人、管理员 | 已实现 |
| `ALL_AUDIT` | 无条件，只读 | 审计用户 | 已实现 |
| `CATEGORY` | 依赖品类表和品类授权表 | 跨部门品类采购员 | 未实现；见 7.4 |
| `ASSIGNED` | 依赖材料/验收分配表 | 采购负责人、验收人 | 未实现；见 7.4 |

实现规则：

- 多个范围取并集：`OR` 组合各范围谓词；`ALL_AUDIT` 直接短路为无过滤。
- 列表查询在 SQL 层构造 `EXISTS` 子查询，不使用应用层循环过滤。
- 详情和未来写操作调用对象级检查；对象级检查重新查询最小字段，不复用列表结果。
- 不接受 URL、请求体或请求头中的组织/部门范围覆盖。
- `ALL_AUDIT` 只用于读；未来写范围判断必须显式排除 `ALL_AUDIT`，不能因为“全量可读”推导为“全量可写”。
- 空范围（没有 `SELF/DEPT/ORG/ALL_AUDIT` 授权）的用户即使拥有 `iam_user:read` 也返回空列表；详情返回 404。

### 7.4 `CATEGORY` 与 `ASSIGNED` 接入点

本 Spec 没有品类和分配业务对象，禁止伪造表或字段。定义：

```python
class ScopePredicate(Protocol):
    scope_type: str

    def sql_filter(self, principal: Principal) -> ColumnElement[bool]: ...
    def can_access(self, principal: Principal, resource: object) -> bool: ...
```

- 范围注册表按 `scope_type` 注册谓词提供者。
- `CATEGORY` 在基础数据 Spec（SPEC-03）提供 `base.category` 后，由需要品类范围的 Spec 注册谓词；`user_role` 届时新增品类授权表或列。
- `ASSIGNED` 在材料审核（SPEC-08）或验收（SPEC-15）提供分配表后注册谓词。
- 未注册的范围如果被某个启用角色的权限依赖，`bootstrap_iam` 或启动检查必须失败，不能静默放行或静默返回空。
- 本 Spec 的 `user_role.scope_type` CHECK 只允许 `SELF/DEPT/ORG/ALL_AUDIT`；后续 Spec 通过新迁移扩展 CHECK。
- `RECEIVER` 角色存在但开发种子使用 `SELF` 记录归属；在 `ASSIGNED` 注册前，验收人不会获得任何业务或 IAM 全量范围。

### 7.5 职责分离

- 本 Spec 没有材料审核动作，不实现 `material:review` 的运行时判断；但保留 `SOD_VIOLATION` 错误码和审计动作类型，供 SPEC-08 使用。
- `ADMIN` 默认不能访问业务数据；只获得 IAM 权限。
- 角色叠加不扩大范围：每个动作必须同时满足动作权限和范围；管理员额外获得业务角色时才可能访问业务数据。
- 本 Spec 不提供任何“自审例外”配置。

### 7.6 禁用用户

- 每个携带 Bearer token 的请求都按 `subject` 查询 `iam.app_user.status`。
- 为降低数据库压力可使用不超过 5 秒的进程内缓存；本 Spec 默认**不缓存**，优先保证停用立即生效。
- `status=DISABLED` 返回 403 `USER_DISABLED`，并写安全审计。
- 有效令牌但无 `app_user` 记录返回 403 `USER_NOT_PROVISIONED`，并写安全审计。
- 禁用用户不能通过刷新令牌恢复；前端收到 `USER_DISABLED` 时清理会话并展示不可用提示。

## 8. 审计、事件与通知

### 8.1 审计写入

安全审计写入现有 `audit.audit_event`：

| 场景 | action | actor_id | aggregate_type | aggregate_id |
| --- | --- | --- | --- | --- |
| 缺少动作权限 | `AUTHZ_ACTION_DENIED` | 当前用户 | `IAM_USER` | 当前用户或目标用户 |
| 客户端范围覆盖 | `AUTHZ_SCOPE_DENIED` | 当前用户 | `IAM_USER` | 当前用户 |
| 详情越权 | `AUTHZ_SCOPE_DENIED` | 当前用户 | `IAM_USER` | 目标用户 |
| 禁用用户访问 | `AUTH_USER_DISABLED` | 禁用用户 | `IAM_USER` | 当前用户 |
| 未开通用户访问 | `AUTH_USER_NOT_PROVISIONED` | nil UUID | `IAM_USER` | nil UUID |

规则：

- `before_json`/`after_json` 不记录令牌、密码、完整 claims；可记录动作、路径、目标 ID、范围类型。
- `reason` 使用固定短文本，例如 `MISSING_PERMISSION`、`CLIENT_SCOPE_OVERRIDE`、`OUT_OF_SCOPE`、`USER_DISABLED`。
- `trace_id` 使用请求 `traceId`；`ip_address` 使用可信代理配置下的客户端地址，否则使用直连地址。
- 审计写入使用独立短事务；授权判断失败即拒绝，不因审计写入失败而放行。
- 审计写入失败时记录 `SECURITY_AUDIT_WRITE_FAILED` 结构化错误日志并触发告警指标；响应仍按原错误返回。该风险记录为 Q-05。
- 本 Spec 不实现 `/audit-events` 查询；SPEC-04 接入审计查询和导出。

### 8.2 结构化安全日志

以下场景写结构化 JSON 日志，不写 `audit_event`，因为 actor 未经认证或不可信：

- 缺少令牌、格式错误、签名失败、issuer/audience 不匹配、算法不允许、过期或未生效。
- `dex` 模式 `federated_claims` 缺失、`connector_id != "local"` 或 `user_id` 为空/类型错误（`reason=FEDERATED_CLAIMS_INVALID`）。
- JWKS/IdP 不可达。
- Dex 自身的用户名/密码登录失败。后端看不到 Dex 凭证校验过程，只能依赖 Dex 日志；本 Spec 不虚构后端审计。
- 审计写入失败。

日志字段：`event`、`traceId`、`requestId`、`reason`、`path`、`ip`、`provider`；不得记录令牌原文、密码或完整 claims。`subject` 如确需记录，只记录不可逆摘要。

### 8.3 事件与通知

- 案件事件：不涉及。
- Outbox：不涉及。
- 通知：不涉及。
- 成功登录和成功 IAM 查询只记录访问日志，不写业务审计。

## 9. 文件与模块

### 9.1 后端新增结构

```text
backend/
  src/caigou/
    platform/
      __init__.py
      iam/
        __init__.py
        principal.py          # Principal、VerifiedIdentity
        permissions.py        # 权限注册表与基线编码
        auth.py               # AuthProvider 协议、工厂、启动守卫
        providers/
          __init__.py
          dex.py              # Dex id_token 校验
          oidc.py             # 生产 OIDC JWT access token 校验
          local.py            # 测试/本地 HS256
        repository.py         # app_user、user_role、role、permission 查询
        service.py            # 认证、Principal 构建、/me 装配
        scope.py              # DataScope、谓词构建、对象级检查
        security_audit.py     # 安全审计写入
        models.py             # iam.role、user_role、role_permission ORM
    cli/
      __init__.py
      bootstrap_iam.py        # 幂等写角色/权限
      seed_dev.py             # 幂等写开发组织/部门/用户
    api/
      me.py
      iam_users.py
  migrations/versions/
    20261212_0002_iam.py
  tests/
    unit/
      test_permissions.py
      test_auth_providers.py
      test_scope_policy.py
    integration/
      test_iam_migration.py
      test_bootstrap_iam.py
      test_seed_dev.py
    api/
      conftest.py
      test_me.py
      test_iam_users.py
```

说明：

- ORM 模型继承现有 `caigou.db.base.Base`，使用 `schema="iam"`。
- `platform/iam` 不依赖 FastAPI；`api/*` 负责 FastAPI 依赖、DTO 和异常映射。
- `AuthProvider` 返回 `VerifiedIdentity`；`service.py` 再映射为 `Principal`，业务模块不接触 claims。

### 9.2 前端新增结构

```text
frontend/src/
  app/
    auth/
      AuthProvider.tsx         # OIDC Provider + 用户上下文
      RequireAuth.tsx          # 路由守卫
      authConfig.ts            # authority/clientId/redirect/scope/token kind
    pages/
      LoginPage.tsx
      LoginPage.test.tsx
      AuthCallbackPage.tsx
      AuthCallbackPage.test.tsx
    layout/
      AppLayout.tsx            # 增加当前用户/退出入口
  shared/
    api/
      client.ts                # 增加 token 注入和 401 回调
      me.ts                    # GET /me typed API
      iamUsers.ts              # IAM 用户列表/详情 typed API
    auth/
      tokenProvider.ts         # 不依赖 React 的令牌提供者注册
      session.ts               # 清理会话、returnTo
    permissions/
      allowedActions.ts        # 保持不变
  test/
    fixtures/
      me.ts
      iamUsers.ts
    mocks/
      handlers.ts              # 增加 /me、/iam/users
      oidc.ts                  # OIDC Provider/UserManager mock
```

### 9.3 模块边界

- `shared/api/*` 不依赖 React 和页面；令牌通过 `tokenProvider.ts` 注入。
- `app/auth/*` 依赖 OIDC 库和 React，不把 OIDC 类型泄漏给业务组件。
- 业务组件只消费 `useAuth()` 暴露的 `principal`、`allowedActions`、`isAuthenticated`、`login`、`logout`。
- `ActionButton` 契约不变：前端只根据 `allowedActions` 隐藏/禁用，不根据角色推断。
- 页面只调用 typed client；不在组件内直接 `fetch`。
- `/me` 使用 TanStack Query：`queryKey: ["me"]`、`retry: false`、`staleTime: 60_000`，仅在已认证时启用；`allowedActions` 从该查询结果读取并传入现有 `ActionButton`。
- 401 由统一错误处理清理会话并跳转登录；403 交给页面 `ProblemAlert` 展示，不触发退出。
- 不在 `localStorage` 写入任何令牌、用户信息或 OIDC state。

### 9.4 环境变量

后端新增：

| 变量 | 默认值 | 说明 |
| --- | --- | --- |
| `CAIGOU_AUTH_PROVIDER` | `local`（local/test）/ 生产必须 `oidc` | `local`、`dex`、`oidc` |
| `CAIGOU_AUTH_TOKEN_KIND` | `dex` 模式为 `id_token`，`oidc` 模式为 `access_token_jwt` | 允许 `id_token`、`access_token_jwt`；`userinfo` 预留给生产接入 |
| `CAIGOU_OIDC_ISSUER` | 空 | 必须与令牌 `iss` 完全一致 |
| `CAIGOU_OIDC_AUDIENCE` | 空 | 开发为 `caigou-web`；生产为 API audience |
| `CAIGOU_OIDC_JWKS_URL` | 空 | 可显式配置；缺省从 discovery 获取 |
| `CAIGOU_OIDC_DISCOVERY_URL` | 空 | 与 `JWKS_URL` 二选一 |
| `CAIGOU_OIDC_ALGORITHMS` | `["RS256"]` | JSON 数组；禁止 `none`/HS* |
| `CAIGOU_JWKS_CACHE_TTL_SECONDS` | `300` | JWKS 缓存 TTL |
| `CAIGOU_AUTH_CLOCK_SKEW_SECONDS` | `60` | 时钟偏移 |
| `CAIGOU_LOCAL_JWT_SECRET` | 空 | 仅 local/test；生产禁止 |

前端新增：

| 变量 | 默认值 | 说明 |
| --- | --- | --- |
| `VITE_OIDC_AUTHORITY` | `http://localhost:5556/dex` | Dex issuer / OIDC authority |
| `VITE_OIDC_CLIENT_ID` | `caigou-web` | public client ID |
| `VITE_OIDC_REDIRECT_URI` | `http://localhost:5173/auth/callback` | 必须与 Dex 注册完全一致 |
| `VITE_OIDC_SCOPE` | `openid profile email offline_access federated:id` | 需要刷新令牌时保留 `offline_access`；`federated:id` 让 Dex `id_token` 返回 `federated_claims`，开发适配器据此映射 `dev-*` 身份 |
| `VITE_OIDC_TOKEN_KIND` | `id_token` | 开发发送 `id_token`；生产按 IdP 约定改为 access token |
| `VITE_OIDC_POST_LOGOUT_REDIRECT_URI` | 空 | 生产支持 RP-initiated logout 时配置 |

安全约束：

- 所有 `VITE_` 变量都会进入浏览器构建产物；禁止放 client secret、API 密钥或生产密码。
- redirect URI 必须精确匹配，不支持通配符。

### 9.5 Dex 开发环境

根 `compose.yaml` 增加 `dex` 服务，示例配置 `infra/dex/config.yaml`：

```yaml
issuer: http://localhost:5556/dex

storage:
  type: sqlite3
  config:
    file: /var/dex/dex.db

web:
  http: 0.0.0.0:5556
  allowedOrigins:
    - http://localhost:5173

staticClients:
  - id: caigou-web
    name: 采购系统 Web
    public: true
    redirectURIs:
      - http://localhost:5173/auth/callback

enablePasswordDB: true
staticPasswords:
  - email: admin@example.com
    hash: "<bcrypt-hash>"
    username: admin
    userID: dev-admin
  - email: applicant@example.com
    hash: "<bcrypt-hash>"
    username: applicant
    userID: dev-applicant
  # 其余开发用户同样使用 userID 与 seed_dev 的 subject 对齐

oauth2:
  skipApprovalScreen: true
```

Compose 片段：

```yaml
services:
  dex:
    image: dexidp/dex:v2.41.1
    pull_policy: missing
    container_name: caigou-dex
    command: ["dex", "serve", "/etc/dex/config.yaml"]
    volumes:
      - ./infra/dex/config.yaml:/etc/dex/config.yaml:ro
      - dex-data:/var/dex
    ports:
      - "${CAIGOU_DEX_PORT:-5556}:5556"
    restart: unless-stopped

volumes:
  dex-data:
```

实现要求：

- 镜像版本写入 Compose 并固定；升级需单独变更记录。
- `dexidp/dex:v2.41.1` 镜像的 entrypoint 为 `/usr/local/bin/docker-entrypoint`，默认 Cmd 为 `["dex", "serve", "/etc/dex/config.docker.yaml"]`。Compose 覆盖 `command` 时必须保留可执行文件名 `dex`；本机与镜像实测 `["dex", "serve", "/etc/dex/config.yaml"]` 可正常启动，写成 `["serve", ...]` 会因找不到 `serve` 可执行文件反复退出。
- 开发前端 scope 固定包含 `federated:id`（见 §9.4）；Dex password DB 的 `connector_id` 为 `local`，`id_token` 返回 `federated_claims.user_id`。Dex 侧无需额外配置。discovery 的 `scopes_supported` 不列出 `federated:id` 属正常，以实际 `id_token` claims 为准。
- 开发密码不写入仓库明文；README 提供生成 bcrypt hash 的命令，例如：
  ```bash
  docker run --rm httpd:2.4-alpine htpasswd -bnBC 10 "" password | tr -d ':\n'
  ```
- 开发密码建议统一为 `password`，仅用于本地；README 明确“禁止用于任何共享或生产环境”。
- Dex 使用 sqlite3 持久化签名密钥，避免容器重启后 JWKS 变化；`dex-data` 为本地卷。
- 浏览器访问 `http://localhost:5556/dex`；后端运行在宿主机时同样访问该地址。后端容器化后如网络名不同，使用 `CAIGOU_OIDC_JWKS_URL` 覆盖 JWKS 地址，但 `iss` 必须保持 `http://localhost:5556/dex`。
- Dex 默认不支持 RP-initiated logout；开发环境退出采用前端本地清理 + 跳转 `/login`，生产接入时再配置 `end_session_endpoint`。
- Dex 镜像没有可靠的 HTTP 健康检查工具，本 Spec 不强制 healthcheck；以端口可访问和登录成功为验收。

## 10. 验收场景

### AC-01 开发用户通过 Dex 登录并获取 `/me`

```text
Given 本地 Compose 已启动 postgres 和 dex，迁移到 20261212_0002，bootstrap_iam 和 seed_dev 已执行
And 前端 VITE_OIDC_AUTHORITY 指向 http://localhost:5556/dex
And 前端 VITE_OIDC_SCOPE 包含 federated:id
When 打开 /login，点击登录，使用 admin@example.com / password 完成 Authorization Code + PKCE
Then 浏览器跳回 /auth/callback，进入受保护应用
And GET /api/v1/me 返回 200
And user.subject 为 dev-admin（由 dex 适配器从 federated_claims.user_id 映射，不是 opaque sub）
And roles 包含 ADMIN
And organizations 包含 ORG-HQ
And allowedActions 包含 iam_user:read、iam_user:manage、iam_role:read、iam_role:manage
And 浏览器 localStorage 中没有令牌、用户信息或 OIDC state
```

开发门禁：

- `dex` 适配器只有在 `federated_claims.connector_id == "local"` 且 `federated_claims.user_id` 非空时才映射身份。
- scope 缺少 `federated:id` 导致 `federated_claims` 缺失时，`GET /me` 返回 401 `TOKEN_INVALID`，禁止回退到 opaque `sub` 或邮箱绑定。
- `federated_claims.user_id` 必须与 `seed_dev` 的 `app_user.subject` 完全一致；不一致按无用户处理，返回 403 `USER_NOT_PROVISIONED`。
- `local` 与 `oidc` provider 不使用该开发映射；生产 `oidc` 仍使用标准 `sub`。

### AC-02 缺失、过期和错误 audience 令牌

```text
Given 受保护端点 GET /api/v1/me
When 不携带 Authorization 请求
Then 返回 401 application/problem+json，code=UNAUTHENTICATED，包含 traceId
When 携带格式错误或签名错误的 token
Then 返回 401，code=TOKEN_INVALID
When 携带已过期 token
Then 返回 401，code=TOKEN_EXPIRED
When 携带 issuer 正确但 audience 不是 caigou-web 的 token
Then 返回 401，code=TOKEN_INVALID
And 响应不包含令牌原文或 claims
And 结构化安全日志包含对应 reason 和 traceId
```

### AC-03 禁用用户被拒绝

```text
Given dev-disabled 用户的 app_user.status=DISABLED
When 该用户通过 Dex 获得有效令牌并请求 GET /api/v1/me
Then 返回 403 application/problem+json，code=USER_DISABLED
And audit.audit_event 新增 AUTH_USER_DISABLED
And 前端清理会话并展示不可用提示
```

### AC-04 无动作权限返回 403

```text
Given 测试夹具授予 dev-applicant APPLICANT 角色但不授予 iam_user:read
When 使用 dev-applicant 令牌请求 GET /api/v1/iam/users
Then 返回 403，code=ACCESS_DENIED
And audit.audit_event 新增 AUTHZ_ACTION_DENIED
And 响应不返回用户列表
```

### AC-05 ORG/DEPT/SELF 列表范围正确

```text
Given 开发种子包含 ORG-HQ、ORG2、HQ-IT、HQ-FIN 和多个用户
And 测试夹具分别为 SELF、DEPT、ORG 用户授予 iam_user:read
When ORG 用户（dev-admin，HQ ORG 范围）请求 GET /api/v1/iam/users
Then 只返回在 ORG-HQ 有启用授权的用户
And 不返回 dev-applicant-2（ORG2）
And 不返回 dev-auditor（ALL_AUDIT，无组织归属）
When DEPT 用户（dev-dept-buyer，HQ/IT DEPT 范围）请求列表
Then 只返回在 HQ-IT 有启用授权的用户
When SELF 用户请求列表
Then 只返回本人一条记录
And totalElements 与过滤后记录数一致
```

### AC-06 URL 参数不能越权

```text
Given 调用者拥有 iam_user:read，但只被授权 ORG-HQ
When 请求 GET /api/v1/iam/users?orgId=<ORG2-id>
Then 返回 403，code=DATA_SCOPE_DENIED
And 不返回任何用户数据
And audit.audit_event 新增 AUTHZ_SCOPE_DENIED，reason=CLIENT_SCOPE_OVERRIDE
When 请求 GET /api/v1/iam/users?deptId=<other-dept-id>
Then 同样返回 403 DATA_SCOPE_DENIED
```

### AC-07 详情越权不泄露存在性

```text
Given dev-admin 只有 ORG-HQ 范围
And dev-applicant-2 存在于 ORG2
When 请求 GET /api/v1/iam/users/<dev-applicant-2-id>
Then 返回 404，code=RESOURCE_NOT_FOUND
When 请求 GET /api/v1/iam/users/<不存在的 UUID>
Then 返回 404，code=RESOURCE_NOT_FOUND
And 两次响应结构和耗时特征一致
And 越权场景写 AUTHZ_SCOPE_DENIED 审计
```

### AC-08 ALL_AUDIT 只读全量

```text
Given dev-auditor 具有 AUDITOR 角色和 ALL_AUDIT 范围
When 请求 GET /api/v1/iam/users
Then 返回所有 IAM 用户，包括 ORG2 用户，分页正确
When 后续引入写接口后，审计用户尝试写操作
Then 不因 ALL_AUDIT 获得写权限（本 Spec 无写接口，规则由范围策略单测覆盖）
```

### AC-09 前端路由与会话

```text
Given 用户未登录
When 访问 /
Then 跳转 /login，并记录原始路径用于登录后返回
When 登录成功
Then 跳回原始路径，/me 查询成功，页面展示当前用户名
When 任意受保护请求返回 401
Then 前端清理会话并跳转 /login，不进入无限重定向
When 任意请求返回 403
Then 页面使用 ProblemAlert 展示 code、detail 和 traceId，不清理会话
And 前端不根据角色自行推断权限，ActionButton 只消费 allowedActions
```

### AC-10 令牌续期或重新登录

```text
Given 用户已登录且令牌即将过期
When 存在 refresh token 且刷新成功
Then 前端无感刷新，后续请求携带新 token
When 刷新失败或没有 refresh token
Then 清理会话并跳转 /login，携带 returnTo
And 不使用隐藏 iframe 轮询
```

### AC-11 单元测试不依赖真实 Dex

```text
Given CI 未启动 Dex
When 执行前端单元测试和后端测试
Then 前端通过 mock OIDC Provider 或测试 AuthContext 完成登录/守卫测试
And 后端通过测试 AuthProvider 和 mock JWKS 完成令牌校验测试
And 全部测试通过，不需要浏览器真实跳转 Dex
```

### AC-12 CI 与迁移

```text
Given 提交 Pull Request
When 后端 CI 运行
Then uv sync --frozen、ruff check、mypy src、pytest 全部通过
And alembic upgrade head 到 20261212_0002，downgrade base，再 upgrade head 均成功
When 前端 CI 运行
Then pnpm lint、pnpm typecheck、pnpm test、pnpm build 全部通过
And 任一步失败阻断合并
```

## 11. 测试计划

- 单元测试（后端）：
  - 权限编码格式、重复注册、未注册授权被拒绝。
  - `Principal` 构建：只把 `ORG/DEPT` 授权加入 `org_ids/dept_ids`；`SELF` 归属不扩权。
  - 令牌校验：合法 RS256、错误签名、过期、`nbf` 未生效、错误 issuer、错误 audience、算法 `none`/HS256 被拒绝。
  - `dex` 身份映射：`federated_claims.user_id` 作为 `subject`；`federated_claims` 缺失、`connector_id != "local"`、`user_id` 为空/类型错误均返回 `TOKEN_INVALID`，不得回退到 `sub` 或邮箱。
  - JWKS 未知 `kid` 刷新一次；JWKS 不可达返回 503 且不降级。
  - 启动守卫：prod + `dex`/`local` 失败；prod 默认密钥失败。
  - 范围谓词：SELF/DEPT/ORG/ALL_AUDIT 并集；空范围；`CATEGORY/ASSIGNED` 未注册时启动/引导失败。
- 集成测试（真实 PostgreSQL 16）：
  - `20261212_0001 → 0002 → downgrade base → upgrade head`。
  - `bootstrap_iam` 幂等；`seed_dev` 幂等；`seed_dev` 在 prod 拒绝。
  - 禁用用户 DB 查询、授权状态过滤、唯一约束和 CHECK 约束。
- API 测试：
  - `/me` 成功、401 三类、`USER_DISABLED`、`USER_NOT_PROVISIONED`。
  - IAM 列表：SELF/DEPT/ORG/ALL_AUDIT、分页、`status`、`q`、排序白名单。
  - `orgId/deptId` 返回 403 `DATA_SCOPE_DENIED`。
  - 详情越权和不存在均 404。
  - `ACCESS_DENIED` 审计、范围越权审计、禁用用户审计。
  - 所有错误包含 `traceId`，响应头 `X-Trace-Id` 与之一致。
- 前端测试：
  - 未登录守卫跳转 `/login`，保留 `returnTo`。
  - callback 成功写入会话、失败展示错误。
  - `/me` 成功注入 `allowedActions`，`ActionButton` 隐藏/禁用行为不变。
  - 401 清理会话并跳转；403 展示 ProblemAlert 和 traceId，不跳转。
  - localStorage 无令牌/用户信息。
  - 使用 mock OIDC，不依赖真实 Dex。
- 权限负例：AC-02～AC-08。
- 并发/幂等：本 Spec 无写业务；验证 `bootstrap_iam`、`seed_dev` 重复执行幂等，迁移可重复升级。

## 12. 迁移、回滚和兼容

- 升级步骤：
  1. `docker compose up -d postgres dex`
  2. `cd backend && uv sync --frozen`
  3. `uv run alembic upgrade head`（到 `20261212_0002`）
  4. `uv run python -m caigou.cli.bootstrap_iam`
  5. 非生产环境执行 `uv run python -m caigou.cli.seed_dev`
  6. 启动后端和前端，按 AC-01 登录
- 回滚：
  - 应用回滚到上一版镜像或静态产物。
  - 非生产可 `alembic downgrade 20261212_0001`；生产使用前向修复，不依赖破坏性回退。
  - 回滚应用后，0002 表仍可保留；旧版本不读取这些表，兼容。
- 历史数据：当前无生产数据。未来 `app_user.subject` 必须与生产 IdP `sub` 稳定对应；不按邮箱作为唯一身份键。开发 Dex 通过 `federated_claims.user_id` 映射到 `dev-*`，该映射不进入生产。
- 生产切换：
  - 关闭 Dex 服务和开发种子。
  - 配置 `oidc`、issuer、audience、JWKS/discovery。
  - 预置或首次登录创建 `app_user`；`subject` 使用 IdP `sub`。
- 兼容性：
  - `audit.audit_event` 表结构不变，SPEC-04 可直接查询。
  - `20261212_0001` 不变；迁移链单向、可重复。

## 13. 验证命令

以下命令在实现完成后执行；任一步失败即视为本 Spec 未通过。

```bash
# 1. 启动依赖
docker compose up -d postgres dex
docker compose ps

# 2. 后端依赖、静态检查、测试
cd backend
uv sync --frozen
uv run ruff check .
uv run mypy src
uv run pytest

# 3. 迁移与基线
uv run alembic upgrade head
uv run alembic current
uv run python -m caigou.cli.bootstrap_iam
CAIGOU_ENVIRONMENT=local uv run python -m caigou.cli.seed_dev

# 4. 迁移回退与重复升级（会清空基线数据）
uv run alembic downgrade base
uv run alembic upgrade head
uv run python -m caigou.cli.bootstrap_iam
CAIGOU_ENVIRONMENT=local uv run python -m caigou.cli.seed_dev

# 5. 启动后端
uv run uvicorn caigou.main:app --reload --port 8000
```

```bash
# 6. 前端
cd frontend
corepack enable
pnpm install --frozen-lockfile
pnpm lint
pnpm typecheck
pnpm test
pnpm build
pnpm dev
```

手工验证：

```bash
# 未认证
curl -si http://localhost:8000/api/v1/me
# 预期 401 UNAUTHENTICATED + application/problem+json + traceId

# 登录后从浏览器取得 Bearer token（开发环境为 id_token），再验证
curl -si -H "Authorization: Bearer <token>" http://localhost:8000/api/v1/me
curl -si -H "Authorization: Bearer <token>" "http://localhost:8000/api/v1/iam/users"
curl -si -H "Authorization: Bearer <token>" "http://localhost:8000/api/v1/iam/users?orgId=<other-org-id>"
# 预期分别 200、200、403 DATA_SCOPE_DENIED
```

API 测试可覆盖以上场景，手工命令只用于最终证据留档；不得把真实令牌写入仓库或日志。

## 14. 完成证据

以下为 2026-12-12 本地实际执行结果；不包含 JWT、cookie、密码哈希或完整个人数据。

### 14.1 后端测试与静态检查

| 命令 | 结果 |
| --- | --- |
| `uv sync --frozen` | 通过 |
| `uv run ruff check .` | 通过（0 问题） |
| `uv run mypy src` | 通过（33 个源文件） |
| `CAIGOU_TEST_DATABASE_URL=...caigou_test uv run pytest` | `138 passed, 1 warning`（Starlette httpx 弃用警告） |

### 14.2 迁移与 bootstrap/seed 幂等（真实 PostgreSQL 16）

空库 `upgrade head` 后：

```text
bootstrap_iam #1: roles=8 roles_created=8 roles_updated=0 role_permissions=5 role_permissions_created=5
bootstrap_iam #2: roles=8 roles_created=0 roles_updated=0 role_permissions=5 role_permissions_created=0
seed_dev #1: organizations=2 organizations_created=2 departments=3 departments_created=3 users=11 users_created=11 user_roles=11 user_roles_created=11
seed_dev #2: organizations=2 organizations_created=0 departments=3 departments_created=0 users=11 users_created=0 user_roles=11 user_roles_created=0
```

迁移回退与恢复：

- `alembic downgrade base` → `alembic upgrade head` 成功。
- 恢复 `bootstrap_iam` + `seed_dev` 后 `alembic current` 为 `20261212_0002 (head)`。
- 最终 `iam.role=8`、`iam.role_permission=5`、`iam.organization=2`、`iam.department=3`、`iam.app_user=11`、`iam.user_role=11`，开发库可登录。

`/me` 未认证与无效令牌脱敏样例（真实响应，`traceId` 每次不同）：

```json
{"type":"https://purchase.example/problems/unauthenticated","title":"未提供认证信息","status":401,"code":"UNAUTHENTICATED","instance":"/api/v1/me","traceId":"<uuid>","detail":"请先登录。"}
{"type":"https://purchase.example/problems/token-invalid","title":"令牌无效","status":401,"code":"TOKEN_INVALID","instance":"/api/v1/me","traceId":"<uuid>","detail":"请重新登录。"}
```

审计事件样例（字段来自 `audit.audit_event` 实现，脱敏）：

```json
{"trace_id":"<uuid>","actor_id":"<uuid>","action":"AUTHZ_ACTION_DENIED","aggregate_type":"IAM_USER","aggregate_id":"<uuid>","before_json":null,"after_json":null,"reason":"MISSING_PERMISSION","ip_address":"127.0.0.1"}
```

其余审计动作 `AUTHZ_SCOPE_DENIED`、`AUTH_USER_DISABLED`、`AUTH_USER_NOT_PROVISIONED` 由 API/审计测试覆盖。

### 14.3 前端测试与构建

| 命令 | 结果 |
| --- | --- |
| `pnpm install --frozen-lockfile` | 通过 |
| `pnpm lint` | 通过 |
| `pnpm typecheck` | 通过 |
| `pnpm test` | `17 files / 104 tests passed` |
| `pnpm build` | 通过（既有 chunk >500 kB 警告，不阻塞） |

### 14.4 真实 Dex 浏览器验收（本地 Chrome + Playwright）

| 场景 | 实际结果 |
| --- | --- |
| 未登录访问 `/` | 跳转 `http://localhost:5173/login?returnTo=%2F`，登录按钮可见 |
| 未登录访问 `/iam/users` | 跳转 `/login?returnTo=%2Fiam%2Fusers` |
| `admin@example.com / password` 登录 | 回到原路径 `/iam/users` |
| `/me` 展示 | 顶部显示“管理员” |
| IAM 用户页 | 显示“王采购”，“新建用户”按钮因 `iam_user:manage` 可见 |
| 登录后存储 | `sessionStorage` 存在 `oidc.user:`；`localStorage` 为空 |
| 退出 | 跳转 `/login`；`sessionStorage` 与 `localStorage` 均为空 |
| 篡改 `id_token` 后重载 | `/api/v1/me` 返回真实 `401`；跳转 `/login?returnTo=%2F`；`sessionStorage` 已清空，`localStorage` 为空 |

### 14.5 CI 与遗留

- `.github/workflows/backend.yml` 已加入 CI 专用 `local` 认证配置和迁移/种子双跑幂等门禁；前端 workflow 保持 lint/typecheck/test/build。
- 远端 GitHub Actions 首跑已通过：
  - commit `e157b47`；后端 `backend / quality-and-migrations` run [48949869416](https://github.com/yqcdwg-master/caigou/actions/runs/48949869416)，`50s`，成功。
  - 同一 commit 前端 `frontend / lint-typecheck-test-build` run [48949869471](https://github.com/yqcdwg-master/caigou/actions/runs/48949869471)，`38s`，成功。
  - 两条运行均包含 Node.js 20 action 弃用提示，不阻塞本 Spec；后续升级 action 版本时处理。
- 遗留事项：生产 OIDC 参数与 opaque access token 适配、IAM 管理写接口、`CATEGORY`/`ASSIGNED` 范围、审计查询（SPEC-04）。

## 15. 技术选型与理由

| 项目 | 选择 | 理由 |
| --- | --- | --- |
| 开发 IdP | Dex，`dexidp/dex` 固定镜像版本，sqlite3 存储，public SPA client | 轻量、支持 OIDC Discovery、Authorization Code、PKCE 和静态用户；不依赖公司 SSO 可用性；生产可整体替换。 |
| 后端 JWT/JWKS | PyJWT + `PyJWKClient` + httpx（JWKS 获取） | 依赖少、校验语义显式、支持 JWKS 缓存和未知 `kid` 刷新；避免引入完整 OIDC 客户端框架。具体版本以 `uv.lock` 为准。 |
| 后端令牌模式 | 开发 Dex 校验 `id_token` 并用 `federated_claims.user_id` 映射身份；生产默认校验 JWT access token 并使用 `sub` | Dex access token 为 opaque，`sub` 也是 opaque；`id_token` + `federated:id` 仅作开发适配，生产要求 API audience 和稳定 `sub`。 |
| 前端 OIDC | `oidc-client-ts` + `react-oidc-context` | 成熟实现 Authorization Code + PKCE、state、nonce、令牌校验和刷新；避免手写 PKCE/状态机；可配置 sessionStorage 并禁用隐藏 iframe。具体版本以 `pnpm-lock.yaml` 为准。 |
| 前端会话存储 | 令牌和用户信息放 `sessionStorage`；禁止 `localStorage` | 满足任务约束；跨 redirect 的 state/PKCE verifier 需要持久到回调；关闭标签页即清理。 |
| 前端刷新策略 | 有 refresh token 时静默刷新；失败或无 refresh token 时重新登录 | 避免隐藏 iframe 和轮询；行为可预测。 |
| 权限模型 | 代码注册表 + `role_permission` 授权关系 | 权限编码需要随业务 Spec 演进，代码注册表便于类型检查、启动校验和测试；数据库只存授权。 |
| 范围模型 | `user_role.scope_type + org_id/dept_id` | 一次授权同时表达角色和范围；避免引入独立 `data_scope` 表的复杂关联；满足 `SELF/DEPT/ORG/ALL_AUDIT`。 |

## 16. 待确认项与已决记录

### 16.1 已决事项

| 编号 | 事项 | 决定 | 状态 |
| --- | --- | --- | --- |
| Q-02 | 403 动作权限拒绝码 | 统一采用 docs/06 6.4 的 `ACCESS_DENIED`；初稿的旧错误码作废，不再作为待确认项 | 开发经理已决 |

### 16.2 待确认项

| 编号 | 事项 | 当前处理 | 需要谁确认 |
| --- | --- | --- | --- |
| Q-01 | docs/06 4.4 列出 `iam.permission`、`iam.data_scope`，本 Spec 用代码权限注册表和 `user_role.scope_type` 替代 | 本 Spec 不建这两张表；记录差异，后续可补文档或迁移 | 架构/开发经理 |
| Q-03 | 生产 OIDC 的 issuer、audience、JWKS URL、access token 是否为 JWT、scope 和用户开通方式 | 不虚构公司参数；本 Spec 只定义 `oidc` 适配契约和切换步骤 | 运维/公司 SSO 管理员 |
| Q-04 | 公司用户首次登录是否自动创建 `app_user`，还是管理员预置 | 本 Spec 要求 `subject` 稳定映射，默认按预置/引导处理；自动开通策略待定 | 产品/运维 |
| Q-05 | 安全审计写入失败时是否阻断请求 | 本 Spec 采用授权失败即拒绝、审计写失败记录错误日志和告警，不改变原响应 | 安全/架构 |
| Q-06 | `seed_dev` 中 APPLICANT/BUYER 是否在生产保留 `iam_user:read` | 基线不授予；SELF/DEPT 范围测试由测试夹具临时授权 | 产品/开发经理 |
| Q-07 | IAM 用户管理写接口（创建、停用、改角色/范围）归属哪个 Spec | 本 Spec 只预留 `iam_user:manage`、`iam_role:manage` 权限码 | 开发经理 |
| Q-08 | Dex 版本和镜像来源是否有公司镜像仓库 | 暂定 `dexidp/dex:v2.41.1`，实现时按可用镜像固定版本 | 运维 |
| Q-09 | 生产入口是否需要 RP-initiated logout、CSP 和同域部署细节 | 开发环境本地退出；生产部署 Spec 确认 | 运维/安全 |
| Q-10 | 本 Spec 不实现 `userinfo`/introspection 适配器，若公司只签发 opaque access token 则生产接入需追加任务 | 记录为生产接入前置条件 | 运维/架构 |
