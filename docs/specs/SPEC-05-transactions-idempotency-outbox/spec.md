# SPEC-05 事务、幂等与 Outbox

| 项目 | 内容 |
| --- | --- |
| Spec 编号 | SPEC-05 |
| 状态 | DRAFT |
| 负责人 | Codex（开发经理） |
| 目标完成日 | 2026-12-24 |
| 预计人日 | 10.0，必须小于等于 10 |
| 上游任务 | E01-03、E01-06 部分 |
| 依赖 Spec | SPEC-00（已完成）、SPEC-04（已完成） |
| 被依赖 Spec | SPEC-06、SPEC-07、SPEC-08、SPEC-09、SPEC-17、SPEC-18 |
| 覆盖 AC/NFR | NFR-002、NFR-003、AC-007 |

## 1. 结果

完成后：

- 关键写命令统一要求 `Idempotency-Key`：同键同请求体重试返回首次响应，不重复执行业务；同键不同请求体返回 `409 IDEMPOTENCY_KEY_REUSED`；处理中重复请求返回 `409 REQUEST_IN_PROGRESS`。
- 幂等记录落库（`ops.idempotency_key`），唯一索引保证并发安全；默认保留 24 小时，过期记录可被清理。
- 修改类命令统一使用 `If-Match` + `ETag` 乐观锁：缺失或格式非法返回 `428`，版本不符返回 `409 VERSION_CONFLICT` 并携带 `currentVersion`。
- 累计数量等竞争场景可使用父聚合行锁（`SELECT ... FOR UPDATE`），Outbox Worker 使用 `SKIP LOCKED` 领取任务。
- 业务命令在单个数据库事务内完成：业务状态、审计、案件事件和 Outbox 事件一起提交或一起回滚；邮件、对象存储、外部系统调用不在事务内同步执行。
- 提供稳定的事件信封和处理器注册表；Outbox Worker 独立进程运行，失败按指数退避重试，超过上限进入 `DEAD_LETTER`，不阻塞业务提交。
- 幂等重放、幂等冲突、Outbox 积压和失败可通过结构化日志观测。

本 Spec 交付平台组件，不交付具体业务命令、业务页面和通知模板；通知与模板由 SPEC-18 接入。

## 2. 范围

- 幂等键解析与鉴权上下文绑定：`actor_id + HTTP method + normalized path + Idempotency-Key`。
- 幂等仓储：占位、完成、失败、请求体 SHA-256、响应状态与响应快照、过期时间。
- 幂等冲突语义与错误码映射。
- 统一事务边界辅助（Unit of Work / 会话管理），供后续业务服务复用。
- `If-Match`/`ETag` 通用解析与校验、`VERSION_CONFLICT` 响应构造。
- 行锁辅助：`FOR UPDATE` 与 `FOR UPDATE SKIP LOCKED`。
- Outbox 写入 API：在同一事务内追加事件。
- 事件信封与事件类型命名规范、处理器注册表。
- Outbox Worker：批量领取、并发安全、指数退避、最大尝试次数、`DEAD_LETTER`、优雅停机。
- Worker 启动入口（独立进程）与运行配置。
- 单元、集成、并发和 Worker 重试测试，真实 PostgreSQL 验证。

## 3. 非目标

- 不实现任何业务写命令（申请、材料、案件、询价、报价、订单等）。
- 不实现通知模板、站内/邮件发送（SPEC-18）。
- 不实现异步导出任务和查询模型（SPEC-17）。
- 不引入消息中间件、Celery 或外部队列；MVP 使用数据库 Outbox。
- 不改动 `ops` 表结构，除非实现中证明现有索引不足并单独批准迁移。

## 4. 业务规则

| 编号 | 规则 | 来源 |
| --- | --- | --- |
| BR-01 | 幂等范围 `actor_id + HTTP method + normalized path + Idempotency-Key`，唯一索引并发安全 | docs/06 §6.2 |
| BR-02 | 同键同请求体重试返回首次响应与原状态码；同键不同体返回 `409 IDEMPOTENCY_KEY_REUSED` | docs/06 §6.2 |
| BR-03 | 处理中重复请求返回 `409 REQUEST_IN_PROGRESS`，客户端稍后重试 | docs/06 §6.2 |
| BR-04 | 幂等记录默认保留 24 小时 | docs/06 §6.2 |
| BR-05 | 修改类请求必须携带 `If-Match`；版本不符返回 `409 VERSION_CONFLICT` 和 `currentVersion`，不接受强制覆盖 | docs/06 §6.2 |
| BR-06 | 累计数量竞争使用父聚合行锁，不能只依赖乐观锁 | docs/06 §6.2 |
| BR-07 | 命令事务顺序固定：授权 → 幂等占位 → 加载聚合与版本校验 → 行锁 → 领域规则 → 写状态/审计/事件 → 写 Outbox → 保存幂等响应 → 提交 | docs/06 §6.7 |
| BR-08 | 对象存储、邮件、外部财务和 PDF 不在事务内同步调用 | docs/06 §6.7 |
| BR-09 | Outbox Worker 使用 `SELECT ... FOR UPDATE SKIP LOCKED` 批量领取，指数退避并记录最后错误 | docs/06 §6.7 |
| BR-10 | 业务事件载荷只含 ID、版本、状态和最小必要字段 | docs/06 §6.7 |

## 5. 数据变化

| 项 | 内容 |
| --- | --- |
| 新增/修改表 | 无新增表；复用 `ops.idempotency_key`、`ops.outbox_event`（迁移 `20261212_0001`） |
| 字段和约束 | `idempotency_key`：`uq_idempotency_scope`、状态 CHECK、`ix_idempotency_expires_at`；`outbox_event`：状态 CHECK、`ix_outbox_status_next_attempt`、`ix_outbox_aggregate` |
| Alembic revision | 默认不新增；如压测证明需补索引，单独评审并新增 revision |
| 历史数据 | 无；两张表此前未被业务写入 |

## 6. API 变化

| 方法 | 路径 | 说明 | 幂等 | 并发 |
| --- | --- | --- | --- | --- |
| — | 所有标记为“关键命令”的写接口 | 由平台依赖注入统一处理，不新增公开业务路径 | `Idempotency-Key` 必填 | `If-Match` / 行锁 |

错误码：

- `428 PRECONDITION_REQUIRED`：缺少 `If-Match`。
- `409 VERSION_CONFLICT`：版本不匹配，带 `currentVersion`。
- `409 IDEMPOTENCY_KEY_REUSED`：同键不同请求体。
- `409 REQUEST_IN_PROGRESS`：同键请求正在处理。
- `400 VALIDATION_FAILED`：缺少或非法 `Idempotency-Key`。

## 7. 权限与数据范围

| 动作 | 角色 | 数据范围 | 额外限制 |
| --- | --- | --- | --- |
| 关键写命令 | 后续业务 Spec 定义的授权动作 | 沿用命令自身的数据范围 | 幂等键绑定当前 `actor_id`；不同用户同键互不影响 |
| Outbox Worker | 系统进程 | 全部待处理事件 | 不对外暴露端点，不依赖用户令牌 |

本 Spec 不新增权限动作。

## 8. 审计、事件与通知

- 审计动作：本 Spec 不新增审计动作；幂等重放不重复写业务审计。首次命令的审计由调用方在同一事务写入。
- 事件信封：`event_id`、`event_type`、`event_version`、`aggregate_type`、`aggregate_id`、`occurred_at`、`trace_id`、`payload`。
- 事件命名：`<domain>.<entity>.<action>` + `v<版本>`，例如 `doc.attachment.clean.v1`；事件类型一旦发布不得改语义，只能升级版本。
- Outbox 事件：由调用方在业务事务内写入；Worker 只负责领取和分发。
- 通知：本 Spec 不发送通知；SPEC-18 注册通知处理器。

## 9. 文件与模块

- 后端：`platform/ops/idempotency/`（模型复用、仓储、依赖）、`platform/ops/outbox/`（写入、信封、处理器注册表、Worker）、`platform/ops/locking.py`、`api/idempotency.py`、`cli/outbox_worker.py`。
- 前端：无。
- 数据库：复用 `ops` schema；无新迁移。
- 测试：`backend/tests/unit/`、`backend/tests/integration/`（真实 PostgreSQL）、`backend/tests/api/`（测试应用内验证幂等中间件）。
- 文档：本 `spec.md`、`tasks.md`、README 运行说明和交付证据。

## 10. 验收场景

### AC-01 同键同体重放

```text
Given 用户已完成一次带 Idempotency-Key 的关键命令
When 携带相同键和相同请求体重试
Then 返回首次响应和原状态码
And 业务副作用只发生一次
```

### AC-02 同键不同体

```text
Given 已有同键的幂等记录
When 携带不同请求体重试
Then 返回 409 IDEMPOTENCY_KEY_REUSED
And 不执行第二次业务写入
```

### AC-03 处理中重复

```text
Given 同键请求仍处于 IN_PROGRESS
When 再次提交
Then 返回 409 REQUEST_IN_PROGRESS
```

### AC-04 并发同键

```text
Given 两个请求同键同时到达
When 并发执行
Then 恰好一个执行业务，另一个重放或返回处理中
And 数据库只保留一条幂等记录
```

### AC-05 过期清理

```text
Given 幂等记录已超过 24 小时
When 运行清理任务或用同键发起新请求
Then 过期记录被清理或视为不存在
```

### AC-06 If-Match / ETag

```text
Given 资源版本为 3
When 携带 If-Match "2" 更新
Then 返回 409 VERSION_CONFLICT，带 currentVersion=3
And 携带 If-Match "3" 更新成功并返回新 ETag
```

### AC-07 行锁防丢失更新

```text
Given 两个事务并发更新同一父聚合的累计值
When 同时提交
Then 行锁保证串行执行，最终值等于两次增量之和
```

### AC-08 Outbox 事务原子性

```text
Given 业务事务写状态和 Outbox 事件
When 业务校验失败回滚
Then 不产生 Outbox 事件
And 业务成功时事件与状态同事务提交
```

### AC-09 Worker 重试与死信

```text
Given 处理器第一次抛错
When Worker 处理
Then attempts 递增、next_attempt_at 按指数退避推进、last_error 记录
And 达到上限后状态变为 DEAD_LETTER，不阻塞其他事件
```

### AC-10 Worker 并发领取

```text
Given 两个 Worker 同时运行
When 批量领取
Then 同一事件只会被一个 Worker 领取（SKIP LOCKED）
```

### AC-11 可观测

```text
Given 发生幂等重放、幂等冲突和 Outbox 失败
When 查看结构化日志
Then 可区分 replay、conflict、dead_letter 和积压数量
```

### AC-12 无迁移回归

```text
Given 现有数据库处于 head
When 升级到包含本 Spec 代码的版本
Then 不需要新迁移，`alembic upgrade head` 与 `downgrade` 行为不变
```

## 11. 测试计划

- 单元测试：请求体哈希、路径规范化、状态机、退避计算、事件信封、处理器注册。
- 集成测试：真实 PostgreSQL 下幂等占位/完成/失败、唯一索引并发、过期清理、行锁。
- API 测试：测试应用内验证幂等中间件与 `If-Match` 错误码。
- Worker 测试：领取、并发、重试、死信、优雅停机。
- 前端测试：无。
- E2E：本 Spec 不依赖业务页面；后续 Spec 复用组件验证。
- 权限负例：不同 `actor_id` 同键不互相重放；未认证请求不创建幂等记录。
- 并发/幂等：AC-01～AC-05、AC-09、AC-10。

## 12. 迁移、回滚和兼容

- 升级步骤：无新迁移；部署后端与 Worker 同一镜像不同启动命令。
- 回滚或前滚方案：回滚代码即可；`ops` 表保留，旧代码不读取本 Spec 写入的记录不影响业务。
- 历史数据兼容：两张表此前未被业务写入；如已有测试数据，按 `expires_at` 清理。
- 兼容性：不改变既有 API 路径和响应结构；幂等仅在显式标记的关键命令上启用。

## 13. 验证命令

```bash
cd backend
uv run ruff check .
uv run mypy src
CAIGOU_TEST_DATABASE_URL=postgresql+asyncpg://caigou:caigou@localhost:5432/caigou_test uv run pytest
uv run alembic upgrade head
uv run alembic downgrade -1
uv run alembic upgrade head

cd ../frontend
pnpm lint
pnpm typecheck
pnpm test
pnpm build
```

## 14. 完成证据

待实现后填写：后端全量与真实 PostgreSQL 结果、幂等并发用例、Worker 重试/死信用例、日志样例、迁移往返结果和遗留事项。不得用开发前基线代替最终证据。
