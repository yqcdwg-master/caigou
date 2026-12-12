# T02-04：数据范围策略与 IAM 用户查询负例

你是受开发经理管理的员工 agent。本任务实现 `SELF/DEPT/ORG/ALL_AUDIT` 数据范围、IAM 用户列表/详情和负例测试；安全审计表写入留到 T02-05。

## 必读

- `docs/specs/SPEC-02-iam-and-data-scope/spec.md`：§6.4～§6.6、§7、§9.1、AC-04～AC-08
- T02-02 的 IAM 模型/种子
- T02-03 的认证依赖、Principal、repository/service
- `backend/src/caigou/api/errors.py`

## 目标

### 1. 范围策略

新建 `backend/src/caigou/platform/iam/scope.py`：

- `DataScope`/`ScopePredicate` 协议，支持 `SELF`、`DEPT`、`ORG`、`ALL_AUDIT`。
- 提供 SQLAlchemy `EXISTS` 谓词，谓词必须在 SQL 层执行。
- 多范围取并集；`ALL_AUDIT` 短路为无过滤。
- 空范围返回 `false` 谓词。
- `CATEGORY`、`ASSIGNED` 只定义注册接口；本 Spec 不注册，也不伪造业务表。
- 未注册范围被依赖时显式报错，不得静默放行。
- 对象级检查使用目标用户启用授权；`ALL_AUDIT` 只对读生效。

### 2. Repository / Service

扩展 `platform/iam/repository.py`、`service.py`：

- 列表查询：SQL 层范围过滤、`status`、`q`、分页、排序白名单。
- `q` 对 `display_name`/`email` 不区分大小写包含匹配。
- 同一用户多授权去重；角色/组织/部门按启用授权聚合。
- `totalElements` 与过滤后结果一致。
- 详情：返回用户、分配关系；不存在或越范围统一不可感知。

### 3. API

新建 `backend/src/caigou/api/iam_users.py`，接入 `api/router.py`：

- `GET /api/v1/iam/users`
  - 默认 `page=0`、`size=20`，`size` 1～100。
  - `status=ACTIVE|DISABLED`，非法值 422。
  - `sort=field,asc|desc`，白名单 `displayName/email/status/createdAt`，默认 `displayName,asc`。
  - 显式识别 `orgId`、`deptId`；只要出现就 403 `DATA_SCOPE_DENIED`，即使值为空也拒绝。
- `GET /api/v1/iam/users/{id}`
  - 无动作权限 403 `ACCESS_DENIED`。
  - 有动作权限但目标不存在或越范围 404 `RESOURCE_NOT_FOUND`。
  - 响应结构按 Spec §6.5。
- 所有错误 problem+json，保留 `traceId`。

不实现 IAM 写接口；不以角色名推断权限，必须检查 `iam_user:read`。

### 4. 测试

新建/修改：

- `backend/tests/unit/test_scope_policy.py`
- `backend/tests/api/test_iam_users.py`
- 必要时扩展 `backend/tests/api/conftest.py`

覆盖：

- SELF 只返回本人；DEPT 仅同部门；ORG 仅本组织；ALL_AUDIT 全量。
- 多范围并集、空范围空列表。
- `orgId/deptId` 出现即 403 `DATA_SCOPE_DENIED`。
- 详情越权与不存在均 404 `RESOURCE_NOT_FOUND`。
- 无权限 403 `ACCESS_DENIED`。
- 分页、状态、`q`、排序白名单和非法参数。
- 断言列表 SQL 含范围 `EXISTS`，不是应用层过滤。

测试不得依赖真实 Dex；认证可用 T02-03 的依赖覆盖或测试 principal 工厂。

## 禁止

- 不实现安全审计写表；T02-05 负责。
- 不实现业务申请/订单 API，不新增品类/验收表。
- 不改前端、Compose、Dex、CI、迁移字段。
- 不执行 `git commit` 或 `git push`。

## 验证

```bash
cd backend
uv sync --frozen
uv run ruff check .
uv run mypy src
uv run pytest tests/unit/test_scope_policy.py tests/api/test_iam_users.py
uv run pytest
```

## 报告

列出范围谓词、API 契约、负例结果、SQL 层证据、测试结果与遗留风险。
