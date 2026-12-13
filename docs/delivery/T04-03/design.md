# T04-03 审计查询与导出 技术方案

| 项目 | 内容 |
| --- | --- |
| 任务号 | T04-03 |
| Revision | 1 |
| Spec | SPEC-04-attachments-and-audit |
| 阶段 | 技术设计（design） |
| 角色 | TL |
| 状态 | 待用户 `确认技术方案` |
| 依赖 | T04-01、T04-02（已合并） |
| 日期 | 2026-12-13 |

> 本文基于已确认需求 `docs/delivery/T04-03/requirements.md`（SHA-256 `6717b08a…`），只覆盖审计查询和有界 CSV 导出；审计页面与通用异步导出不在本任务。

## 1. 架构

```text
api/audit_events.py
  → platform/audit/service.py   过滤校验、游标分页、CSV、导出审计
  → platform/audit/repository.py  audit.audit_event 查询
  → platform/audit/cursor.py    不透明游标编码/解码
  → platform/audit/permissions.py audit:read / audit:export
```

复用 `audit.audit_event`，不新增表；仅新增查询索引。

## 2. 数据库

新增迁移 `20261213_0006_audit_query_indexes`，`down_revision = "20261213_0005"`。

新增索引：

- `ix_audit_event_occurred`：`occurred_at DESC, id DESC`
- `ix_audit_event_action_occurred`：`action, occurred_at DESC, id DESC`
- `ix_audit_event_aggregate_occurred`：`aggregate_type, aggregate_id, occurred_at DESC, id DESC`

保留既有：
- `ix_audit_event_aggregate (aggregate_type, aggregate_id, occurred_at)`
- `ix_audit_event_actor_occurred (actor_id, occurred_at)`

不修改列、不更新历史数据。回滚删除新增索引。

## 3. 游标分页

游标为 base64url(JSON)：

```json
{"occurredAt": "2026-12-13T12:00:00+00:00", "id": "…"}
```

查询条件：

```sql
(occurred_at, id) < (:cursor_occurred_at, :cursor_id)
ORDER BY occurred_at DESC, id DESC
LIMIT :limit + 1
```

- `limit` 默认 50，最大 200。
- 返回 `page.nextCursor` 为下一页游标；没有更多时为 `null`。
- 无效/过期游标返回 422 `INVALID_CURSOR`。
- ID 参与排序保证同一时间戳下不重复、不遗漏。

## 4. API

### 4.1 查询

`GET /api/v1/audit-events`

权限：`audit:read`。

参数：

| 参数 | 类型 | 说明 |
| --- | --- | --- |
| `aggregateType` | string(80) | 业务对象类型，如 `ATTACHMENT`、`PURCHASE_REQUEST` |
| `aggregateId` | UUID | 业务对象 ID |
| `actorId` | UUID | 操作人 |
| `action` | string(120) | 审计动作 |
| `occurredFrom` / `occurredTo` | ISO 8601 | 时间范围，含边界 |
| `limit` | int | 1～200，默认 50 |
| `cursor` | string | 上一页 `nextCursor` |

响应：

```json
{
  "data": [
    {
      "id": "…",
      "traceId": "…",
      "actorId": "…",
      "action": "attachment.upload_completed",
      "aggregateType": "ATTACHMENT",
      "aggregateId": "…",
      "beforeJson": null,
      "afterJson": {"uploadStatus": "CLEAN"},
      "reason": null,
      "ipAddress": "127.0.0.1",
      "occurredAt": "2026-12-13T12:00:00+00:00"
    }
  ],
  "page": {"nextCursor": "…"}
}
```

`ipAddress` 属于审计必要字段，但不得包含其他敏感信息。

### 4.2 导出

`GET /api/v1/audit-events/export`

权限：`audit:export`；过滤参数与查询一致，忽略 `cursor`/`limit`。

流程：

1. 校验过滤条件。
2. `SELECT count(*)`；超过 `audit_export_max_rows`（默认 10000）返回 422 `EXPORT_TOO_LARGE`，不生成文件。
3. 按时间倒序查询全部命中记录。
4. 生成 CSV，UTF-8 BOM 可选（本任务不加 BOM），列固定：
   `occurredAt,traceId,actorId,action,aggregateType,aggregateId,reason,beforeJson,afterJson`
5. 写审计 `audit.exported`，`aggregateType=AUDIT`，`aggregateId=principal.user_id`，`afterJson={filters, rowCount}`。
6. 返回 `text/csv; charset=utf-8`，`Content-Disposition: attachment; filename*=UTF-8''audit-events-<timestamp>.csv`。

CSV 使用 Python `csv` 模块转义引号、逗号和换行；JSON 字段使用紧凑 `json.dumps(..., ensure_ascii=False, separators=(",", ":"))`。

错误：

| HTTP | code | 场景 |
| --- | --- | --- |
| 403 | `ACCESS_DENIED` | 无权限 |
| 422 | `VALIDATION_FAILED` | 参数/时间范围非法 |
| 422 | `INVALID_CURSOR` | 游标损坏 |
| 422 | `EXPORT_TOO_LARGE` | 超过导出行数上限 |
| 503 | `AUDIT_UNAVAILABLE` | 查询/写入异常 |

## 5. 权限

新增 `platform/audit/permissions.py`：

| 编码 | 角色 |
| --- | --- |
| `audit:read` | AUDITOR |
| `audit:export` | AUDITOR |

- ADMIN 不自动获得审计权限。
- 其他业务角色不授予。
- 客户端传入 `orgId`/`scope` 等参数一律 403（本任务不接受范围覆盖）。

## 6. 配置

| 字段 | 默认 | 说明 |
| --- | --- | --- |
| `audit_query_default_limit` | 50 | 默认页大小 |
| `audit_query_max_limit` | 200 | 最大页大小 |
| `audit_export_max_rows` | 10000 | 同步导出行数上限 |

启动校验：均为正数，默认 ≤ 最大。

## 7. 测试策略

- `tests/unit/test_audit_query.py`：
  - 游标编码/解码/损坏；
  - 过滤条件校验（UUID、时间范围、action 长度）；
  - CSV 转义（逗号、引号、换行、JSON）；
  - 行数上限判断。
- `tests/api/test_audit_events.py`：
  - 用 `base_session_factory` 直接插入 `audit.audit_event` 记录；
  - 组合过滤、时间倒序、游标分页不重不漏；
  - 无 `audit:read` 403；导出无权限 403；
  - CSV 内容与查询一致；不含敏感正文；
  - 超限 422 `EXPORT_TOO_LARGE`；
  - 导出写 `audit.exported`（通过 `audit_sink` 断言）。
- `tests/integration/test_migrations.py`：revision 到 `20261213_0006`。
- 全量回归由 QA 执行。

## 8. 风险与决策

| 编号 | 决策 | 理由 |
| --- | --- | --- |
| D-01 | 仅 AUDITOR 拥有审计权限 | docs/06 权限表；ADMIN 默认不查审计 |
| D-02 | 游标使用 `(occurred_at, id)` 复合排序 | 事件可能同毫秒，ID 保证稳定分页 |
| D-03 | 导出同步、有界 10k 行 | 满足 AC-010 且避免引入 SPEC-17 的异步导出基础设施 |
| D-04 | 导出写 `audit.exported` 但不修改原事件 | 审计追加写原则 |
| D-05 | 不新增 org_id 到 audit_event | 现有表已应用；关联范围待后续 Spec 设计 |

残余风险：

- 审计事件无组织归属，无法支持“按关联范围”查询；本任务只服务全量审计角色。
- 同步导出 10k 行会占用请求线程；后续 SPEC-17 改为异步。
- `beforeJson/afterJson` 只以 JSON 文本导出，不做字段级解析。
