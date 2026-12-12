# SPEC-00 后端工程基础

| 项目 | 内容 |
| --- | --- |
| Spec 编号 | SPEC-00 |
| 状态 | VERIFYING |
| 负责人 | 后端 |
| 目标完成日 | 待排期 |
| 预计人日 | 4 |
| 上游任务 | E01-01、E01-02、E01-09 部分 |
| 依赖 Spec | E00 技术基线 |
| 被依赖 Spec | SPEC-01～SPEC-20 |

## 1. 结果

新成员可以在本地启动 FastAPI 后端、PostgreSQL 和测试环境，执行 Alembic 迁移，运行单元/集成测试，并通过 CI 得到可重复结果。

本 Spec 完成后，后续业务 Spec 不再修改工程基础设施，直接在此基线上增加领域能力。

## 2. 范围

- 锁定 Python 依赖并验证可重复安装。
- 提供本地 PostgreSQL 16 Compose 环境。
- 保留并验证 FastAPI 应用装配、错误契约和健康检查。
- 在真实 PostgreSQL 上验证 Alembic 空库升级和降级。
- 建立 Ruff、mypy、pytest 和迁移检查的 CI。
- 补充后端运行的 README、环境变量说明和验证命令。
- 保留现有 IAM、审计、幂等键和 Outbox 基础表迁移。

## 3. 非目标

- 不实现业务 API。
- 不实现 OIDC 登录、角色权限和业务数据范围。
- 不实现 S3/MinIO 附件上传。
- 不实现 Outbox Worker 业务处理。
- 不实现前端工程。
- 不新增采购申请、材料、询价、订单等业务表。

## 4. 业务规则

| 编号 | 规则 | 来源 |
| --- | --- | --- |
| BR-01 | 所有业务动作必须可审计，工程基础必须提供统一追踪 ID | docs/06 第 13 节 |
| BR-02 | 数据库变化必须通过 Alembic revision，不允许启动时自动建表 | docs/06 第 11 节 |
| BR-03 | 健康检查分为存活和就绪，就绪必须验证迁移版本 | docs/06 第 13.4 节 |

## 5. 数据变化

| 项 | 内容 |
| --- | --- |
| 新增/修改表 | 保留 `20261212_0001_foundation`：IAM 最小表、审计、幂等键、Outbox |
| 字段和约束 | UUID 主键、版本号、时间戳、状态检查、Outbox 索引 |
| Alembic revision | `20261212_0001` |
| 历史数据 | 新库从空库建立；当前无生产数据 |

## 6. API 变化

| 方法 | 路径 | 说明 | 幂等 | 并发 |
| --- | --- | --- | --- | --- |
| `GET` | `/api/v1/health/live` | 进程存活检查 | 是 | 无 |
| `GET` | `/api/v1/health/ready` | 数据库和迁移版本检查 | 是 | 无 |
| `GET` | `/api/v1/openapi.json` | FastAPI OpenAPI 文档 | 是 | 无 |

错误码：

- `VALIDATION_FAILED`
- `RESOURCE_NOT_FOUND`
- `NOT_READY`
- `INTERNAL_ERROR`

所有错误使用 `application/problem+json`，包含 `traceId`。

## 7. 权限与数据范围

| 动作 | 角色 | 数据范围 | 额外限制 |
| --- | --- | --- | --- |
| 存活检查 | 部署平台/运维 | 无业务数据 | 不暴露内部配置 |
| 就绪检查 | 部署平台/运维 | 无业务数据 | 不返回数据库连接串 |

业务身份和权限在 SPEC-02 实现，本 Spec 不提供登录。

## 8. 审计、事件与通知

- 审计：本次只预留 `audit.audit_event` 表，不实现业务审计查询。
- 案件事件：不涉及。
- Outbox：本次只建立表和执行基础测试，不启动 Worker。
- 通知：不涉及。

## 9. 文件与模块

- 后端：`backend/src/caigou/`
- 数据库：`backend/migrations/`
- 测试：`backend/tests/`
- 部署：根目录 `compose.yaml`、`infra/`
- CI：`.github/workflows/backend.yml` 或公司等价流水线
- 文档：`backend/README.md`、本 Spec

## 10. 验收场景

### AC-01 新成员可启动

```text
Given 新成员已安装 Python、uv 和 Docker
When 按 README 执行环境启动和迁移命令
Then 应用健康检查返回 200，就绪检查返回当前 Alembic revision
```

### AC-02 空库迁移

```text
Given 空的 PostgreSQL 16 数据库
When 执行 alembic upgrade head
Then IAM、audit、ops 基础表创建成功
And alembic_version 为 20261212_0001
When 执行 alembic downgrade base
Then 本次创建的表和 schema 被清除
When 再次 upgrade head
Then 迁移可重复成功
```

### AC-03 错误契约

```text
Given 未登录或未授权请求
When 请求不存在的路径或无效输入
Then 返回 application/problem+json
And 包含稳定 code、status、traceId 和 instance
```

### AC-04 CI 门禁

```text
Given 提交一个 Pull Request
When CI 运行
Then 依赖安装、Ruff、mypy、pytest 和迁移检查全部通过
And 任何步骤失败会阻断合并
```

### AC-05 依赖可重复

```text
Given 干净构建环境
When 执行 uv sync --frozen
Then 安装结果与 uv.lock 一致
And 不依赖开发机全局 Python 包
```

## 11. 测试计划

- 单元测试：健康检查、错误契约、追踪 ID。
- 集成测试：真实 PostgreSQL 上执行 Alembic upgrade/downgrade/upgrade。
- API 测试：存活、就绪、404、OpenAPI。
- 前端测试：本 Spec 不涉及。
- E2E：暂不涉及。
- 权限负例：未实现身份前只验证公共健康检查不泄露信息。
- 并发/幂等：本 Spec 只验证基础表结构和重复迁移。

## 12. 迁移、回滚和兼容

- 升级步骤：启动 PostgreSQL → `uv sync --frozen` → `uv run alembic upgrade head` → 启动应用。
- 回滚：应用镜像回退；数据库在非生产环境可 `alembic downgrade base`，生产使用前向修复。
- 历史数据：当前无生产数据；后续迁移必须保持 expand/migrate/contract 兼容。

## 13. 验证命令

```bash
cd backend
uv sync --frozen
uv run ruff check .
uv run mypy src
uv run pytest
uv run alembic upgrade head
uv run alembic downgrade base
uv run alembic upgrade head
```

容器方式：

```bash
docker compose up -d postgres
cd backend
uv run alembic upgrade head
uv run uvicorn caigou.main:app --reload --port 8000
```

## 14. 完成证据

- 依赖锁文件 `backend/uv.lock`。
- CI 运行记录。
- 数据库迁移升级/降级日志。
- `pytest` 结果。
- 健康检查响应样例。
- 遗留事项：前端基础、OIDC、S3、Outbox Worker 分别进入后续 Spec。

### 2026-12-12 本地验收记录

- `uv sync --frozen`：成功，安装 44 个包到 `backend/.venv`。
- `uv run ruff check .`：`All checks passed!`
- `uv run mypy src`：`Success: no issues found in 13 source files`。
- `uv run pytest`：`6 passed`，包含真实 PostgreSQL 16 上的迁移集成测试和健康检查负例。
- 迁移日志：`upgrade  -> 20261212_0001`、`downgrade 20261212_0001 ->`、再次 `upgrade  -> 20261212_0001` 均成功。
- `GET /api/v1/health/live`：`{"status":"ok","service":"采购系统 MVP","version":"0.1.0"}`。
- `GET /api/v1/health/ready`：`{"status":"ok","revision":"20261212_0001"}`。
- CI 工作流已建立并通过本地 YAML 解析和等价命令验证；远端首次运行记录待仓库建立后补充。

