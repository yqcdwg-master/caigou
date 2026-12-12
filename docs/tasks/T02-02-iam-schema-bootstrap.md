# T02-02：IAM 迁移、角色/权限基线、开发种子

你是受开发经理管理的员工 agent。本任务实现 IAM 持久化层、权限注册表和幂等 CLI，不实现 OIDC/JWT、认证依赖、`/me` 或数据范围 API。

## 必读

- `docs/specs/SPEC-02-iam-and-data-scope/spec.md`：§5、§9.1
- `docs/specs/SPEC-02-iam-and-data-scope/tasks.md`：T02-02
- `backend/migrations/versions/20261212_0001_foundation.py`
- `backend/src/caigou/db/base.py`、`db/session.py`、`core/config.py`
- `backend/tests/integration/test_migrations.py`
- `backend/pyproject.toml`

## 目标

### 1. 迁移

新建 `backend/migrations/versions/20261212_0002_iam.py`：

- `revision = "20261212_0002"`，`down_revision = "20261212_0001"`。
- 按 Spec §5.2～§5.4 创建 `iam.role`、`iam.user_role`、`iam.role_permission`。
- 使用 PostgreSQL UUID、`timestamptz`、`server_default=now()`、现有命名约定。
- `uq_user_role_scope` 必须使用 PostgreSQL 16 的 `NULLS NOT DISTINCT`。
- 提供可逆 `downgrade()`，先删关联表再删 `role`，不得删除 0001 已有表。

### 2. ORM

在 `backend/src/caigou/platform/iam/models.py` 建立本 Spec 所需 ORM：

- 既有表映射：`Organization`、`Department`、`AppUser`。
- 新表：`Role`、`UserRole`、`RolePermission`。
- 继承 `caigou.db.base.Base`，`schema="iam"`，字段与迁移一致。
- 仅实现本任务需要的类型和关系查询辅助；不要提前实现 repository/service/auth。

### 3. 权限注册表

新建 `backend/src/caigou/platform/iam/permissions.py`：

- 不可变 `PermissionDefinition(code, owner_spec, description)`。
- `register_permission()`、读取注册表、校验编码 `^[a-z][a-z0-9_]*:[a-z][a-z0-9_]*$`。
- 重复注册、非法编码必须抛错。
- 基线仅注册：
  - `iam_user:read`
  - `iam_user:manage`
  - `iam_role:read`
  - `iam_role:manage`
- 提供角色到权限的基线映射，严格按 Spec §5.5；不要给 APPLICANT/BUYER 等业务角色加读权限。

### 4. CLI

新建 `backend/src/caigou/cli/__init__.py`、`bootstrap_iam.py`、`seed_dev.py`：

- `uv run python -m caigou.cli.bootstrap_iam` 可执行，幂等写 8 个基线角色及角色权限。
- `uv run python -m caigou.cli.seed_dev` 可执行，幂等写 Spec §5.7 的组织、部门、11 个用户、角色和范围。
- `seed_dev` 在 `CAIGOU_ENVIRONMENT=prod` 时拒绝执行并返回非零退出码。
- 成功输出只包含计数/摘要，不打印密码或令牌。
- 不保存 Dex 密码。
- `department.org_id` 必须与授权记录一致；`DEPT`、`ORG`、`SELF`、`ALL_AUDIT` 的形状符合迁移 CHECK。

### 5. 测试

新增/修改：

- `backend/tests/unit/test_permissions.py`
- `backend/tests/integration/test_bootstrap_iam.py`
- `backend/tests/integration/test_seed_dev.py`
- `backend/tests/integration/test_migrations.py`

覆盖：

- 权限编码合法/非法、重复注册、基线映射。
- 真实测试库空库 `upgrade head → downgrade base → upgrade head`，新 revision 和 9 张表校验。
- `bootstrap_iam`、`seed_dev` 各连续执行两次，角色/权限/用户/授权计数不变。
- `seed_dev` 在 prod 环境拒绝。
- 范围形状和必填组织/部门校验。
- 测试必须遵守现有 `CAIGOU_TEST_DATABASE_URL` 跳过策略，测试库名必须以 `_test` 结尾。

## 禁止

- 不改 `backend/pyproject.toml` 依赖，除非现有依赖无法完成任务；如需新增，先停止并在报告中说明。
- 不实现认证 Provider、Principal、`/me`、IAM 用户 API、数据范围策略。
- 不修改前端、Compose、Dex 配置、CI。
- 不执行 `git commit` 或 `git push`。

## 验证

```bash
cd backend
uv sync --frozen
uv run ruff check .
uv run mypy src
uv run pytest tests/unit/test_permissions.py
CAIGOU_TEST_DATABASE_URL=postgresql+asyncpg://caigou:caigou@localhost:5432/caigou_test \
  uv run pytest tests/integration -v
uv run alembic upgrade head
uv run alembic downgrade base
uv run alembic upgrade head
uv run python -m caigou.cli.bootstrap_iam
uv run python -m caigou.cli.bootstrap_iam
CAIGOU_ENVIRONMENT=local uv run python -m caigou.cli.seed_dev
CAIGOU_ENVIRONMENT=local uv run python -m caigou.cli.seed_dev
```

如本地开发库当前已有数据，先确认不会误删；`downgrade base` 仅用于 `caigou_test` 或明确允许清空的本地库。不得对任何非本地库执行。

## 报告

列出文件、迁移/模型字段、CLI 输出、两次幂等计数、测试结果、遗留风险。不得声称未执行的命令已通过。
