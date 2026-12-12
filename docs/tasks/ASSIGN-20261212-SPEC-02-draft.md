# 任务：编写 SPEC-02 IAM 与数据范围规格

你是受开发经理管理的员工 agent。本次只做规格设计，不实现代码。

## 背景与已确认决策

- 仓库：`/Users/apple/code/caigou`
- SPEC-00 后端基础、SPEC-01 前端基础已完成并推送，远端 CI 通过。
- 公司 OIDC/SSO 当前不可用。
- 经理已决定采用 **方案 1：开发环境使用 Dex（轻量 OIDC Provider）**，生产后续替换公司 OIDC/SSO。
- 本 Spec 覆盖 E02-01/02/05、AC-007、NFR-001。
- 必须保持认证适配器可替换，业务代码只依赖 `Principal`，不直接依赖 Dex 或 OIDC SDK 类型。

## 必读文件

1. `docs/07-Spec驱动开发任务拆分.md` 的 SPEC-02 行与执行波次
2. `docs/06-采购系统MVP技术设计基线.md` 第 7 节（身份、角色、动作权限、数据范围、职责分离）、第 6 节（API/错误契约）、第 13 节
3. `docs/01-采购系统MVP需求文档.md` 的 NFR-001、REQ-AUTH-001～004、AC-007
4. `docs/05-采购系统MVP业务决策记录.md` 中与职责分离、管理员权限相关的决策
5. `docs/specs/_template/spec.md`、`tasks.md`
6. `docs/specs/SPEC-00-backend-foundation/`、`docs/specs/SPEC-01-frontend-foundation/`
7. `backend/migrations/versions/20261212_0001_foundation.py`
8. `backend/src/caigou/` 现有应用装配、错误契约、会话和配置
9. `frontend/src/` 现有路由、typed API client、allowedActions
10. `compose.yaml`、`.github/workflows/`

## 交付物

只允许新建：

- `docs/specs/SPEC-02-iam-and-data-scope/spec.md`
- `docs/specs/SPEC-02-iam-and-data-scope/tasks.md`

不得修改其他文件，不得开始实现。

## 必须明确的设计

### 1. 身份与令牌

- Dex 作为开发环境 OIDC Provider，加入 Compose；提供静态开发用户和 public SPA client。
- 前端使用 Authorization Code + PKCE，不在浏览器保存 client secret。
- 明确 token 存储位置和过期策略；优先内存或 sessionStorage，禁止 localStorage。
- 后端校验 issuer、audience、签名、exp/nbf，使用 JWKS 缓存。
- 明确 Dex 令牌适配方式：如果 Dex access token 是 opaque、id_token 是 JWT，必须写清开发环境用哪种令牌调用 API，以及生产 OIDC 适配时如何替换；不得把“开发环境用 id_token”当成长期生产方案而不说明。
- 定义 `Principal`：`user_id`、`subject`、`display_name`、`email`、`status`、`org_ids`、`dept_ids`、`roles`、`permissions`。
- 定义 `AuthProvider` 接口和 `local/dex/oidc` 配置模式；生产禁止 Dex 静态密码和开发密钥。

### 2. 数据模型与迁移

- 保留 `20261212_0001_foundation`，新增 `20261212_0002_iam`。
- 新增 `iam.role`、`iam.user_role`、`iam.role_permission`，字段、唯一约束、外键、状态检查、版本和时间戳要与现有风格一致。
- 明确用户与组织/部门范围如何表达（例如 `user_role.org_id/dept_id` 可空组合）。
- 角色基线至少覆盖 `APPLICANT`、`BUYER`、`PURCHASE_MANAGER`、`RECEIVER`、`FINANCE_CLERK`、`AUDITOR`、`ADMIN`。
- 权限编码 `<resource>:<action>`；至少覆盖 docs/06 7.3 表中与 SPEC-02 相关的读取/管理动作，并说明后续业务动作如何注册。
- 开发种子数据通过独立 seed 命令或脚本，不写入 Alembic migration；种子用户必须与 Dex 开发用户对应。

### 3. API 与错误契约

- `GET /api/v1/me`：返回当前用户、组织/部门、角色、allowedActions。
- 为证明数据范围，提供一个最小 IAM 受控查询面，例如：
  - `GET /api/v1/iam/users`
  - `GET /api/v1/iam/users/{id}`
  明确动作权限和范围规则；不要提前实现业务申请/订单 API。
- 统一 `application/problem+json`，至少覆盖：
  - 401 `UNAUTHENTICATED` / `TOKEN_INVALID` / `TOKEN_EXPIRED`
  - 403 `FORBIDDEN` / `DATA_SCOPE_DENIED`
  - 禁用用户 `USER_DISABLED`
- 明确哪些场景返回 404 而不是 403，避免泄露对象存在性。

### 4. 数据范围

- 实现并测试 `SELF`、`DEPT`、`ORG`、`ALL_AUDIT`。
- 明确列表在 SQL 层过滤，详情/写操作做对象级检查。
- 不接受客户端传入组织/部门参数覆盖服务端范围。
- `CATEGORY`、`ASSIGNED` 在本 Spec 没有业务对象时如何定义接口、何时接入后续 Spec，不得伪造业务表。

### 5. 安全与审计

- 禁用用户每次高风险请求检查状态，不只看 token 签发时状态。
- 登录失败、越权、禁用用户访问写安全审计；明确是写 `audit.audit_event` 还是先结构化日志，以及 SPEC-04 如何接审计查询。
- 不在日志记录令牌、密码、完整身份声明。
- 管理员默认不能访问业务数据；本 Spec 只覆盖 IAM 数据面。

### 6. 前端

- 登录页/退出、OIDC callback、token 续期或重新登录策略。
- 路由守卫：未登录跳转登录；401 清理会话；403 显示 problem 错误。
- `/me` 接入 TanStack Query，`allowedActions` 注入现有 `ActionButton` 使用方式。
- 不在前端根据角色自行推断权限。
- 测试使用 MSW/mock OIDC，不要求浏览器真实跳转 Dex 才能跑单元测试。

### 7. 任务拆分

- 5～8 个任务，每个 ≤2 人日。
- 推荐顺序：
  1. Dex Compose + 开发用户 + OIDC 配置/README
  2. IAM 迁移 + 角色/权限种子 + 权限注册表
  3. 后端 OIDC 验证 + Principal + `/me` + 认证依赖
  4. 数据范围策略 + IAM 用户查询 + 401/403/AC-007 负例
  5. 安全审计/禁用用户/令牌异常
  6. 前端 OIDC PKCE 登录、callback、会话存储
  7. 前端路由守卫、`/me`、allowedActions、退出
  8. CI、README、验收证据
- 每个任务写修改范围、验证方式、人日、TODO 状态。

### 8. 验收场景

至少覆盖：

- 开发用户通过 Dex 登录，`/me` 返回正确组织/角色/动作。
- 缺失/过期/错误 audience token 返回 401 problem+json。
- 禁用用户被拒绝。
- 无动作权限返回 403。
- ORG/DEPT/SELF 列表范围正确，URL 参数不能越权。
- 详情越权被拒绝且不泄露对象存在性。
- 前端未登录跳转、登录成功进入应用、401 清理会话、403 展示 traceId。
- CI 上后端迁移、Ruff、mypy、pytest 和前端 lint/typecheck/test/build 通过。

## 质量要求

- 使用中文，遵循模板全部章节。
- 明确技术选型：后端 JWT/JWKS 库、Dex 镜像/配置、前端 OIDC 库或手写 PKCE 方案，并说明理由。
- 不新增业务规则；发现冲突写入待确认项。
- 不虚构公司 SSO 参数；Dex 是开发环境方案，生产切换点写清楚。
- 规格应能让另一个开发者不读全部上游文档即可实现。

## 最终回复

列出创建文件、关键设计决策、任务数与人日、待确认项、实际检查命令。
