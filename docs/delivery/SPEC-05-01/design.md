# SPEC-05-01 技术方案

## 总体结构

```text
backend/src/caigou/
  platform/ops/
    idempotency/
      models.py        # 复用 ops.idempotency_key 的 ORM 映射
      repository.py    # 占位、完成、失败、查询、过期清理
      service.py       # 请求哈希、状态机、重放判定
      errors.py        # KeyReused / RequestInProgress
    outbox/
      models.py        # ops.outbox_event ORM
      events.py        # 事件信封与命名校验
      writer.py        # 事务内追加
      registry.py      # event_type -> handler
      worker.py        # 领取、分发、退避、死信、停机
    locking.py         # FOR UPDATE / SKIP LOCKED 辅助
    unitofwork.py      # 统一事务边界与会话复用
  api/
    idempotency.py     # FastAPI 依赖：解析键、绑定 actor、执行/重放
  cli/
    outbox_worker.py   # 独立进程入口
  db/
    models.py          # 注册 ops 模型到 metadata
```

## 幂等处理流程

1. 依赖读取 `Idempotency-Key`，校验格式与长度；缺失或非法返回 `400 VALIDATION_FAILED`。
2. 计算 `operation = f"{method} {normalized_path}"`，`request_hash = sha256(canonical_body)`。
3. 尝试插入 `(actor_id, operation, key)`，`status=IN_PROGRESS`，`expires_at=now+24h`：
   - 插入成功：执行命令，成功后同事务写 `COMPLETED` + 响应状态/JSON；异常写 `FAILED` 或不提交占位，按错误类型处理。
   - 唯一冲突：读取现有记录。
     - 过期：删除后重新占位。
     - `request_hash` 不同：`409 IDEMPOTENCY_KEY_REUSED`。
     - `IN_PROGRESS`：`409 REQUEST_IN_PROGRESS`。
     - `COMPLETED`/`FAILED`：返回保存的响应快照与状态码。
4. 幂等占位与业务写入共用同一会话和事务；业务回滚时占位一并回滚，避免悬挂。

## 事务与并发

- `unitofwork` 提供 `async with unit_of_work() as session:`，统一提交/回滚与异常映射。
- `lock_row(session, model, id, nowait=False)` 生成 `SELECT ... FOR UPDATE`；`lock_skippable(...)` 用于 Worker 批量领取。
- `parse_if_match(request)`、`etag(version)`、`version_conflict(current)` 从 SPEC-03 的
  `api/base_common.py` 提炼为通用实现，SPEC-03 调用方保持不变。

## Outbox

- 事件信封：`event_id`、`event_type`、`event_version`、`aggregate_type`、`aggregate_id`、
  `occurred_at`、`trace_id`、`payload`；写入 `ops.outbox_event` 时映射到现有列。
- 命名校验：`^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*){2}\.v[0-9]+$`，示例 `doc.attachment.clean.v1`。
- `registry.register(event_type, handler)`；重复注册抛错，启动时校验所有已注册处理器。
- Worker 循环：
  1. `SELECT ... FOR UPDATE SKIP LOCKED LIMIT batch` 领取 `PENDING` 且 `next_attempt_at <= now()`。
  2. 置 `PROCESSING` 并提交，分发处理器。
  3. 成功置 `PUBLISHED`、`published_at`；失败 `attempts += 1`，按 `min(base * 2^(n-1), max)` 计算 `next_attempt_at`，超过 `max_attempts` 置 `DEAD_LETTER`。
  4. `SIGTERM`：停止领取，等待当前批次完成再退出。
- 处理器未注册的事件进入重试并记录 `last_error`，不阻塞其他事件。

## 配置

- `outbox_worker_batch_size`（默认 20）、`outbox_worker_poll_interval_seconds`（默认 2）、
  `outbox_worker_max_attempts`（默认 8）、`outbox_worker_base_backoff_seconds`（默认 5）、
  `outbox_worker_max_backoff_seconds`（默认 600）、`idempotency_ttl_hours`（默认 24）。
- 配置从 `core/config.py` 读取，禁止硬编码。

## 兼容性与回滚

- 不新增迁移；`ops` 表此前无业务写入。
- 幂等只在显式标记的关键命令启用，既有 API 行为不变。
- 回滚代码即可；残留 `IN_PROGRESS` 记录按 TTL 清理。

## 测试策略

- 单元：哈希、路径规范化、状态机、退避、信封命名、注册表。
- 集成（真实 PostgreSQL）：唯一约束并发、事务原子性、行锁、过期清理。
- API：在测试应用内挂载一个受控命令路由，验证 400/409/428 与重放。
- Worker：并发领取、失败退避、死信、优雅停机。
- 回归：后端全量、前端四项门禁、迁移往返。
