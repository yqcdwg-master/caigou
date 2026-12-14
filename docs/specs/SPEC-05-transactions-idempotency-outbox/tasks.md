# SPEC-05 执行任务

规则：

- 每个任务不超过 2 人日。
- 每个任务必须有修改范围和验证方式。
- 任务完成后勾选并记录证据。
- 发现范围外问题，新增任务或新开 Spec，不直接夹带。
- 规格阶段所有任务为 `TODO`；实现开始后按实际完成情况更新状态，标记 `DONE` 必须附执行记录证据。

| ID | 任务 | 修改范围 | 验证方式 | 人日 | 状态 |
| --- | --- | --- | --- | --- | --- |
| T05-01 | 幂等键解析、仓储与依赖注入 | `platform/ops/idempotency/` 模型复用/仓储、`api/idempotency.py`、actor 与路径规范化、请求体 SHA-256、`400` 校验 | 单元测试：规范化、哈希、缺失/非法键；集成测试：占位与读取；API 测试：未认证不建记录 | 1.5 | DONE |
| T05-02 | 幂等状态机、响应快照与过期清理 | 完成/失败写入、响应状态与 JSON 快照、重放、`409 IDEMPOTENCY_KEY_REUSED`/`REQUEST_IN_PROGRESS`、24h 过期清理 | 同键同体重放、同键不同体、处理中重复、并发同键仅一条记录、过期清理；真实 PostgreSQL | 1.5 | TODO |
| T05-03 | 事务边界、If-Match/ETag 与行锁辅助 | 统一会话/事务辅助、通用 `If-Match` 解析、`ETag` 输出、`VERSION_CONFLICT` 构造、`FOR UPDATE`/`SKIP LOCKED` 辅助 | 单元测试：解析与错误码；集成测试：并发累计行锁无丢失更新；API 测试：428/409 响应体 | 1.5 | TODO |
| T05-04 | Outbox 写入、事件信封与处理器注册表 | `platform/ops/outbox/` 写入 API、事件信封与命名校验、同事务追加、处理器注册表 | 单元测试：信封与命名；集成测试：事务回滚不产生事件、提交后事件可见；重复注册拒绝 | 1.5 | TODO |
| T05-05 | Outbox Worker、CLI、退避与优雅停机 | 批量领取（SKIP LOCKED）、处理器分发、指数退避、最大尝试与 `DEAD_LETTER`、`cli/outbox_worker.py`、信号处理 | 集成测试：并发 Worker 不重复领取、失败退避与死信、停机完成当前批次；真实 PostgreSQL | 2.0 | TODO |
| T05-06 | 集成回归、可观测性与验收证据 | README Worker 运行说明、结构化日志（replay/conflict/dead_letter/积压）、全量门禁、本 Spec 与 tasks 证据 | 后端全量、真实 PostgreSQL 迁移往返、Worker 冒烟、AC-01～AC-12 追踪、`ruff`、`mypy` | 2.0 | TODO |

## 拆分依据

- 命中触发条件：包含数据库并发、平台中间件、后台 Worker 和跨 Spec 复用接口，且任一部分可独立验证。
- 分为 6 个 `T05-xx` 子任务，单个不超过 2 人日；共用一次交付 `SPEC-05-01`、一个分支、一个 Draft PR 和一组三个审批点。
- 本 Spec 无前端页面；前端门禁仅作为回归基线。

## 前置状态同步

本次交付同时把已合并的 `SPEC-03`、`SPEC-04` 状态从 `IN_PROGRESS`/`VERIFYING` 更正为 `DONE`，并补齐完成证据；属于文档收尾，不改变历史交付与审批记录。

## 执行记录

| 日期 | 任务 | 结果 | 证据 | 备注 |
| --- | --- | --- | --- | --- |
| 2026-12-14 | 规格与立项 | 需求/方案已确认 | 本 `spec.md`、`tasks.md`、`docs/tasks/SPEC-05-01-transactions-idempotency-outbox.md` | 进入 Dev |
| 2026-12-14 | T05-01 幂等键与依赖 | DONE | `docs/delivery/SPEC-05-01/implementation.md` | 单元 16、集成 4、API 5 通过；后端全量 285 passed/1 skipped；Ruff、mypy 通过 |
