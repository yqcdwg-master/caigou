# T04-02 附件绑定与下载授权 技术方案

| 项目 | 内容 |
| --- | --- |
| 任务号 | T04-02 |
| Revision | 1 |
| Spec | SPEC-04-attachments-and-audit |
| 阶段 | 技术设计（design） |
| 角色 | TL |
| 状态 | 待用户 `确认技术方案` |
| 依赖 | T04-01（已合并） |
| 日期 | 2026-12-13 |

> 本文基于已确认需求 `docs/delivery/T04-02/requirements.md`（SHA-256 `8aca54b3…`），覆盖绑定、下载授权、撤销、不可变与审计；不覆盖审计查询/导出和前端页面。

## 1. 架构

在 T04-01 `platform/doc/` 上扩展：

```text
api/attachments.py
  → DocService.bind / download_url / revoke / list_links
  → DocRepository（attachment、attachment_link）
  → SubjectAuthorizer 注册表（platform/doc/subjects.py）
  → ObjectStorage.create_download_url
  → SecurityAuditSink
```

不依赖任何采购业务表；业务 Spec 通过 `register_subject_authorizer(subject_type, authorizer)` 注册读/写/不可变判断。

## 2. 数据库设计

新增迁移 `20261213_0005_attachment_link`，`down_revision = "20261213_0004"`。

### 2.1 修改 `doc.attachment`

新增列：

| 字段 | 类型 | 约束 |
| --- | --- | --- |
| `revoked_at` | timestamptz | 可空 |
| `revoked_by` | UUID | 可空 |
| `revoke_reason` | varchar(500) | 可空 |

CHECK：`upload_status = 'REVOKED'` 时 `revoked_at`、`revoke_reason` 非空；其他状态允许为空。

### 2.2 `doc.attachment_link`

| 字段 | 类型 | 约束 |
| --- | --- | --- |
| `id` | UUID | PK `pk_attachment_link` |
| `attachment_id` | UUID | NOT NULL，FK → `doc.attachment.id` `ON DELETE RESTRICT` |
| `subject_type` | varchar(80) | NOT NULL，`btrim(subject_type) <> ''` |
| `subject_id` | UUID | NOT NULL |
| `file_role` | varchar(64) | NOT NULL，`btrim(file_role) <> ''` |
| `immutable` | boolean | NOT NULL，默认 `false` |
| `version` | integer | NOT NULL，默认 1 |
| `created_at` / `updated_at` | timestamptz | NOT NULL，默认 `now()` |
| `created_by` / `updated_by` | UUID | 可空 |

唯一约束：

- `uq_attachment_link_role (attachment_id, subject_type, subject_id, file_role)`：同一附件同一对象同一角色只绑定一次（幂等）。
- `uq_attachment_link_subject_role (subject_type, subject_id, file_role)`：同一业务对象同一角色只能指向一个附件（默认拒绝冲突）。

索引：

- `ix_attachment_link_subject (subject_type, subject_id)`
- `ix_attachment_link_attachment (attachment_id)`

回滚：先删除 `attachment_link`，再删除 `attachment` 新增列。

## 3. 业务对象授权策略

```python
class SubjectAuthorizer(Protocol):
    async def can_read(
        self, principal: Principal, subject_type: str, subject_id: UUID
    ) -> bool: ...

    async def can_write(
        self, principal: Principal, subject_type: str, subject_id: UUID
    ) -> bool: ...

    async def is_immutable(
        self, subject_type: str, subject_id: UUID
    ) -> bool: ...
```

- 注册表：`register_subject_authorizer(subject_type, authorizer)`，重复注册抛错；`resolve_subject_authorizer(subject_type)` 未注册返回 `DenyAllSubjectAuthorizer`。
- 默认拒绝：没有业务 Spec 注册时，绑定/带业务上下文的下载一律拒绝（`ATTACHMENT_SUBJECT_FORBIDDEN`）。
- 测试替身：`tests/api/test_attachment_links.py` 注册 `TEST_CASE` 类型，按 `Principal.user_id` 返回可读/可写/不可变。
- 后续业务 Spec 在自身模块导入时注册；不得在附件模块硬编码业务权限。

## 4. API 契约

### 4.1 绑定附件

`POST /api/v1/attachments/{id}/links`

权限：`attachment:link`。

请求：

```json
{
  "subjectType": "TEST_CASE",
  "subjectId": "…",
  "fileRole": "SPECIFICATION"
}
```

流程：

1. 读取附件（`FOR UPDATE`）。
2. 附件必须存在、属于当前用户组织范围（否则 404）。
3. 附件必须 `CLEAN` 且未 `REVOKED`（否则 409）。
4. `authorizer.can_write(principal, subjectType, subjectId)` 为真（否则 403 / 404）。
5. 查询同一 `(attachment_id, subject, role)`：
   - 已存在：返回 200 既有关系（幂等）。
6. 查询同一 `(subject, role)` 的其他附件：
   - 存在且 `immutable` 或 `authorizer.is_immutable`：409 `ATTACHMENT_LINK_IMMUTABLE`。
   - 存在但可变：409 `ATTACHMENT_ROLE_CONFLICT`。
7. 插入关联，写审计 `attachment.linked`，返回 201。

响应：

```json
{
  "id": "…",
  "attachmentId": "…",
  "subjectType": "TEST_CASE",
  "subjectId": "…",
  "fileRole": "SPECIFICATION",
  "immutable": false,
  "createdBy": "…",
  "createdAt": "…"
}
```

### 4.2 查询关联

`GET /api/v1/attachments/{id}/links`

权限：`attachment:read`；仅创建人或对任一关联对象有读权限者可见（本任务默认仅创建人，业务授权注册后扩展）。

### 4.3 获取下载地址

`POST /api/v1/attachments/{id}/download-url`

权限：`attachment:download`。

请求（可选业务上下文）：

```json
{
  "subjectType": "TEST_CASE",
  "subjectId": "…"
}
```

规则：

- 附件必须 `CLEAN`、未撤销；否则 409 `ATTACHMENT_NOT_READY` / `ATTACHMENT_REVOKED`。
- 提供业务上下文时：必须存在对应 `attachment_link`，且 `authorizer.can_read` 为真；否则 404 `ATTACHMENT_LINK_NOT_FOUND` 或 403。
- 未提供业务上下文时：仅附件创建人可下载（需求 Q-04）。
- 组织范围必须匹配 `Principal.org_ids`。
- 每次授权写审计 `attachment.download_authorized`；拒绝写 `attachment.download_denied`。

响应：

```json
{
  "downloadUrl": "https://…",
  "expiresAt": "2026-12-13T08:20:00Z",
  "fileName": "规格书.pdf",
  "contentType": "application/pdf",
  "sha256": "…"
}
```

下载 URL 由 S3 预签名 GET 生成，`ResponseContentDisposition` 强制 `attachment`，有效期 `attachment_download_url_ttl_seconds`（默认 300 秒）。

### 4.4 撤销附件

`POST /api/v1/attachments/{id}/revoke`

权限：`attachment:revoke`（仅 ADMIN）。

请求：

```json
{"reason": "误传，需重新提交"}
```

规则：

- 附件不存在或不在授权组织范围：404。
- 已撤销：幂等返回 200。
- 任一关联 `immutable` 或 `authorizer.is_immutable`：409 `ATTACHMENT_LINK_IMMUTABLE`。
- 设置 `upload_status=REVOKED`、`revoked_at`、`revoked_by`、`revoke_reason`，版本 +1，写审计 `attachment.revoked`。
- 不删除任何关联或元数据。

## 5. 权限与角色

新增：

| 编码 | 说明 |
| --- | --- |
| `attachment:link` | 绑定附件到业务对象 |
| `attachment:download` | 获取附件短期下载地址 |
| `attachment:revoke` | 撤销附件访问 |

角色授权：

| 角色 | 新增权限 |
| --- | --- |
| APPLICANT | `attachment:link`、`attachment:download` |
| BUYER | `attachment:link`、`attachment:download` |
| PURCHASE_MANAGER | `attachment:download` |
| RECEIVER | `attachment:link`、`attachment:download` |
| FINANCE_CLERK | `attachment:download` |
| AUDITOR | 无（只读审计，不下载正文） |
| ADMIN | `attachment:revoke` |
| INTEGRATION | 无 |

## 6. 审计

| action | 触发 | after_json |
| --- | --- | --- |
| `attachment.linked` | 绑定成功 | `subjectType`、`subjectId`、`fileRole`、`immutable` |
| `attachment.link_denied` | 无写权限/未注册策略 | `subjectType`、`subjectId`、`reason` |
| `attachment.download_authorized` | 下载授权成功 | `subjectType`、`subjectId`、`fileRole` |
| `attachment.download_denied` | 下载拒绝 | `reason` |
| `attachment.revoked` | 撤销成功 | `reason`、`revokedAt` |

不记录下载 URL、对象键、文件正文、令牌或存储凭据。

## 7. 测试策略

- `tests/unit/test_doc_link_policy.py`：默认拒绝、注册/重复注册、权限谓词。
- `tests/api/test_attachment_links.py`：
  - 绑定成功、幂等、角色冲突、非 CLEAN、已撤销、跨组织、无权限；
  - 下载：创建人无上下文成功、业务读者成功、业务写者/无关用户 404、无读权限 403、撤销后 409；
  - 撤销：成功、幂等、不可变拒绝、无权限 403；
  - 审计动作断言。
- `tests/integration/test_migrations.py`：revision 到 `20261213_0005`，表清单包含 `doc.attachment_link`。
- 全量回归由 QA 执行。

## 8. 配置

新增 `attachment_download_url_ttl_seconds` 已存在（T04-01 预置），本任务启用；无新增必填配置。

## 9. 风险与决策

| 编号 | 决策 | 理由 |
| --- | --- | --- |
| D-01 | 业务授权默认拒绝，业务 Spec 注册 | 附件模块不能推断业务权限；默认拒绝避免越权 |
| D-02 | 同一业务对象同一文件角色只允许一个附件 | 需求 Q-03 默认；替换必须新建角色或先撤销旧关系 |
| D-03 | 撤销仅 ADMIN | 平台管理动作，不代表业务读取；管理员仍无附件读取权限 |
| D-04 | 未提供业务上下文时仅创建人可下载 | Q-04；避免未绑定附件泄露 |
| D-05 | 不可变由关联 `immutable` 或业务 authorizer 判断 | 兼顾问/写解耦和业务状态 |

残余风险：

- 真实业务授权策略尚未注册，绑定/带上下文下载在 SPEC-06 前默认拒绝。
- 不可变状态没有独立冻结 API，依赖业务 Spec 调用 authorizer 或直接更新关联；后续可增加服务方法。
- 撤销不删除对象存储内容，保留期和清理由后续任务处理。
