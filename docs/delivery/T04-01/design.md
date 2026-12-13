# T04-01 附件上传核心 技术方案

| 项目 | 内容 |
| --- | --- |
| 任务号 | T04-01 |
| Revision | 1 |
| Spec | SPEC-04-attachments-and-audit |
| 阶段 | 技术设计（design） |
| 角色 | TL |
| 状态 | 待用户 `确认技术方案` |
| 依赖 | SPEC-02、SPEC-03 |
| 日期 | 2026-12-13 |

> 本文基于已确认需求 `docs/delivery/T04-01/requirements.md`（SHA-256 `9ab36266…`）。只覆盖 T04-01「上传意图 → 完成确认 → 元数据」；下载授权、业务绑定、撤销和审计查询属于 T04-02/T04-03/T04-04。

## 1. 架构与边界

新增两个后端横切模块：

```text
api/attachments.py
  → platform/doc/service.py        用例编排、权限/范围判断、审计
  → platform/doc/repository.py     附件与扫描结果持久化
  → platform/doc/storage.py        对象存储协议 + S3 实现 + 测试实现
  → platform/doc/validation.py     文件头嗅探、MIME/大小/SHA-256 校验
  → platform/doc/scan.py           扫描协议 + 结构校验默认实现
  → platform/doc/permissions.py    权限注册与角色授权
```

约束：

- 业务层不依赖 boto3 类型；API 只依赖 `DocService` 和 `Principal`。
- 文件正文不经过应用内存以外的持久化；服务端只在完成确认时流式读取对象计算 SHA-256 和文件头。
- 对象存储调用通过 `asyncio.to_thread` 包装同步 boto3 客户端；测试使用内存实现，无网络依赖。
- `attachment_link`、下载 URL、撤销、审计查询不在本任务创建，避免一次任务跨两个业务能力。

## 2. 数据库设计

新增迁移 `20261213_0004_doc`，`down_revision = "20261212_0003"`。

### 2.1 `doc.attachment`

| 字段 | 类型 | 约束 |
| --- | --- | --- |
| `id` | UUID | PK `pk_attachment` |
| `org_id` | UUID | NOT NULL，FK → `iam.organization.id` `ON DELETE RESTRICT` |
| `object_key` | varchar(512) | NOT NULL，UNIQUE `uq_attachment_object_key` |
| `file_name` | varchar(255) | NOT NULL，`btrim(file_name) <> ''` |
| `content_type` | varchar(127) | NOT NULL |
| `size_bytes` | bigint | NOT NULL，`size_bytes > 0` |
| `sha256` | char(64) | NOT NULL，`sha256 ~ '^[0-9a-f]{64}$'` |
| `upload_status` | varchar(32) | NOT NULL，默认 `PENDING` |
| `scan_status` | varchar(32) | NOT NULL，默认 `PENDING` |
| `declared_sha256` | char(64) | NOT NULL，创建意图时客户端声明值 |
| `declared_content_type` | varchar(127) | NOT NULL |
| `storage_backend` | varchar(32) | NOT NULL，默认 `S3` |
| `upload_expires_at` | timestamptz | NOT NULL |
| `completed_at` | timestamptz | 可空 |
| `rejected_reason` | varchar(64) | 可空 |
| `version` | integer | NOT NULL，默认 1 |
| `created_at` / `updated_at` | timestamptz | NOT NULL，默认 `now()` |
| `created_by` / `updated_by` | UUID | 可空 |

CHECK：

- `upload_status IN ('PENDING','UPLOADED','SCANNING','CLEAN','INFECTED','REJECTED','REVOKED')`
- `scan_status IN ('PENDING','SCANNING','CLEAN','INFECTED','SKIPPED')`
- `completed_at IS NULL OR completed_at >= created_at`

索引：

- `ix_attachment_org_status_created (org_id, upload_status, created_at DESC)`
- `ix_attachment_created_by_created (created_by, created_at DESC)`

### 2.2 `doc.file_scan`

| 字段 | 类型 | 约束 |
| --- | --- | --- |
| `id` | UUID | PK `pk_file_scan` |
| `attachment_id` | UUID | NOT NULL，FK → `doc.attachment.id` `ON DELETE RESTRICT` |
| `engine` | varchar(64) | NOT NULL |
| `result` | varchar(32) | NOT NULL，CHECK `result IN ('CLEAN','INFECTED','ERROR')` |
| `signature` | varchar(255) | 可空 |
| `scanned_at` | timestamptz | NOT NULL，默认 `now()` |

索引：`ix_file_scan_attachment_scanned (attachment_id, scanned_at DESC)`。

### 2.3 审计表

复用 `audit.audit_event`。本任务不新增表，只通过现有 `SecurityAuditSink` 写入。T04-03 负责查询索引。

### 2.4 迁移回滚

`downgrade()` 先删 `doc.file_scan`，再删 `doc.attachment`；不触碰 `iam`、`base`、`audit` 既有表。

## 3. 对象存储

### 3.1 对象键

```text
org/{org_id}/{yyyy}/{MM}/{attachment_id}
```

- `org_id` 取请求中的组织，服务端校验它属于当前 `Principal.org_ids`；未传时取 `Principal.org_ids[0]`。
- 客户端不能提交 `bucket`、`object_key`、`acl` 或公开访问策略。
- 对象键生成在创建附件记录之后，使用附件 UUID，保证唯一且不可枚举。

### 3.2 适配器协议

```python
class ObjectStorage(Protocol):
    async def create_upload_url(
        self, *, object_key: str, content_type: str, expires_in: int
    ) -> str: ...

    async def stat(self, *, object_key: str) -> StoredObject: ...

    async def read_bytes(self, *, object_key: str) -> bytes: ...

    async def delete(self, *, object_key: str) -> None: ...
```

`StoredObject`：`size_bytes`、`content_type`、`sha256`（若存储侧有元数据）。

### 3.3 S3 实现

- 新增依赖 `boto3`；`mypy` 对 `boto3.*` 设置 `ignore_missing_imports = true`，避免引入大型 stub 包。
- `boto3.client("s3", endpoint_url, aws_access_key_id, aws_secret_access_key, region_name, config=Config(s3={"addressing_style": "path"}))`。
- 预签名上传使用 `generate_presigned_url("put_object", Params={Bucket, Key, ContentType}, ExpiresIn=upload_url_ttl)`。
- 完成确认：`head_object` 得到大小和 Content-Type，`get_object` 流式读取；只读取前 8 KB 做文件头嗅探，同时流式计算 SHA-256，最大读取 `max_upload_bytes + 1`，超限即 `ATTACHMENT_TOO_LARGE`。
- 同步 boto3 调用全部通过 `asyncio.to_thread` 执行。

### 3.4 测试实现

`InMemoryObjectStorage`：

- `put_object(key, data, content_type)` 供测试写入。
- 返回 `https://storage.test/upload/{key}?expires=...` 作为上传地址。
- `stat/read_bytes` 直接读内存字典；对象不存在抛 `ObjectNotFoundError`。

### 3.5 本地开发

`compose.yaml` 增加 `minio` 服务：

```yaml
minio:
  image: minio/minio:RELEASE.2025-04-22T22-12-26Z
  command: ["server", "/data", "--console-address", ":9001"]
  environment:
    MINIO_ROOT_USER: caigou
    MINIO_ROOT_PASSWORD: caigou-dev-secret
  ports: ["9000:9000", "9001:9001"]
```

新增 `infra/minio/init.sh` 或 compose `mc` 一次性 job 创建 bucket `caigou-attachments`。本地凭据只用于开发，生产必须使用 KMS/最小权限角色。

## 4. 状态机

```text
PENDING --complete(对象存在/校验通过)--> UPLOADED --> SCANNING --> CLEAN
PENDING --complete(哈希/类型/大小失败)--> REJECTED
SCANNING --scanner: INFECTED--> INFECTED
CLEAN --T04-02 revoke--> REVOKED
```

- 重复 `complete`：若已 `CLEAN`，直接返回当前元数据（幂等）；若 `REJECTED`，返回原错误码；若 `PENDING` 且对象不存在，返回 `ATTACHMENT_NOT_READY`。
- `complete` 在单一数据库事务内更新附件和扫描结果；对象读取在事务外完成，避免长时间持有连接。
- `PENDING` 超过 `upload_expires_at` 不再允许完成，返回 `ATTACHMENT_NOT_READY`；后台清理任务留给后续 Spec。

## 5. 文件校验

### 5.1 允许类型

| 规范类型 | 扩展名提示 | 文件头 |
| --- | --- | --- |
| `application/pdf` | `.pdf` | `%PDF-` |
| `image/png` | `.png` | `\x89PNG\r\n\x1a\n` |
| `image/jpeg` | `.jpg/.jpeg` | `\xff\xd8\xff` |
| `application/vnd.openxmlformats-officedocument.wordprocessingml.document` | `.docx` | ZIP + `[Content_Types].xml` + `word/`，且无 `vbaProject.bin` |
| `application/vnd.openxmlformats-officedocument.spreadsheetml.sheet` | `.xlsx` | ZIP + `[Content_Types].xml` + `xl/`，且无 `vbaProject.bin` |

### 5.2 规则

- 服务端以文件头为准；声明 Content-Type 必须与嗅探结果一致（忽略参数如 `; charset=`）。
- 文件名只用于展示和下载响应头，不能决定类型；禁止路径分隔符和控制字符。
- 不允许 HTML、SVG、JavaScript、可执行文件、宏启用文档和未知二进制。
- 默认 `max_upload_bytes = 50 * 1024 * 1024`；创建意图和完成确认都校验。
- SHA-256 是 64 位小写十六进制；服务端计算值必须等于 `declared_sha256`。
- DOCX/XLSX 使用 `zipfile.ZipFile` 检查条目；拒绝压缩炸弹特征（条目数 > 2048、解压总大小 > 200 MB、压缩比 > 100）。

### 5.3 扫描

```python
class FileScanner(Protocol):
    async def scan(self, *, content: bytes, content_type: str) -> ScanResult: ...
```

默认 `StructuralFileScanner`：复用文件头/结构校验，返回 `CLEAN`，`engine="structural"`。该结果表示“结构与格式校验通过”，不冒充杀毒引擎。生产通过配置 `CAIGOU_FILE_SCANNER=external` 接入真实引擎；未知值启动失败。

## 6. API 契约

所有响应使用 camelCase；错误使用 problem+json，并带 `traceId`。

### 6.1 创建上传意图

`POST /api/v1/attachments/upload-intents`

请求：

```json
{
  "fileName": "规格书.pdf",
  "contentType": "application/pdf",
  "sizeBytes": 1048576,
  "sha256": "9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08",
  "orgId": "00000000-0000-0000-0000-0000000000a1"
}
```

校验：文件名 1～255、类型在允许列表、大小 1～上限、SHA-256 格式、组织属于当前用户。

响应 `201`：

```json
{
  "id": "…",
  "orgId": "…",
  "fileName": "规格书.pdf",
  "contentType": "application/pdf",
  "sizeBytes": 1048576,
  "sha256": "…",
  "uploadStatus": "PENDING",
  "scanStatus": "PENDING",
  "uploadUrl": "https://minio.local/…",
  "uploadExpiresAt": "2026-12-13T08:20:00Z",
  "version": 1,
  "createdAt": "…"
}
```

副作用：写审计 `attachment.upload_intent_created`。

### 6.2 确认上传完成

`POST /api/v1/attachments/{id}/complete`

请求：空对象或 `{}`。幂等。

响应 `200`：附件元数据（同 GET），`uploadStatus=CLEAN`、`scanStatus=CLEAN`。

错误：

| HTTP | code | 场景 |
| --- | --- | --- |
| 404 | `ATTACHMENT_NOT_FOUND` | 附件不存在或不在当前用户范围 |
| 409 | `ATTACHMENT_NOT_READY` | 对象不存在、意图过期、尚未上传 |
| 409 | `ATTACHMENT_HASH_MISMATCH` | 服务端 SHA-256 与声明不一致 |
| 422 | `ATTACHMENT_TYPE_NOT_ALLOWED` | 文件头类型不允许或与声明不符 |
| 413 | `ATTACHMENT_TOO_LARGE` | 实际或声明大小超过上限 |
| 409 | `ATTACHMENT_REVOKED` | 已撤销（T04-02 后） |

### 6.3 查询附件元数据

`GET /api/v1/attachments/{id}`

响应 `200`：元数据；未绑定业务对象的附件仅 `created_by == principal.user_id` 可读。响应不包含 `objectKey`，只包含 `id`、文件名、类型、大小、SHA-256、状态、时间、创建人。

`404`：不存在、跨组织或无权读取。

### 6.4 分页

本任务不提供附件列表；T04-03/T04-04 如需要再增加。

## 7. 权限与角色

新增权限：

| 编码 | 说明 |
| --- | --- |
| `attachment:create` | 创建上传意图 |
| `attachment:read` | 读取附件元数据 |

角色授权：

| 角色 | 权限 |
| --- | --- |
| APPLICANT | create、read |
| BUYER | create、read |
| PURCHASE_MANAGER | read |
| RECEIVER | create、read |
| FINANCE_CLERK | read |
| AUDITOR | read |
| ADMIN | 不授予业务附件权限（遵守管理员默认不访问业务数据） |
| INTEGRATION | 不授予 |

T04-02 再注册 `attachment:download`、`attachment:revoke`、`attachment:link`。

## 8. 审计

使用现有 `SecurityAuditSink`，`aggregate_type = "ATTACHMENT"`：

| action | 触发 | after_json |
| --- | --- | --- |
| `attachment.upload_intent_created` | 创建意图 | `fileName`、`contentType`、`sizeBytes`、`sha256` |
| `attachment.upload_completed` | 完成确认成功 | 同上 + `uploadStatus`、`scanStatus` |
| `attachment.upload_rejected` | 校验失败 | `reason`、`fileName`、`sizeBytes` |
| `attachment.metadata_denied` | 元数据越权 | `reason` |

不写文件正文、完整令牌、对象存储凭据。

## 9. 配置

新增 `Settings` 字段（全部带 `CAIGOU_` 前缀）：

| 字段 | 默认 | 说明 |
| --- | --- | --- |
| `s3_endpoint_url` | `http://localhost:9000` | 本地 MinIO；生产使用内网地址 |
| `s3_bucket` | `caigou-attachments` | 存储桶 |
| `s3_region` | `us-east-1` | S3 区域 |
| `s3_access_key_id` | `""` | 开发环境从 `.env` 读取 |
| `s3_secret_access_key` | `""` | 禁止提交真实值 |
| `attachment_upload_url_ttl_seconds` | `900` | 上传 URL 有效期 |
| `attachment_max_upload_bytes` | `52428800` | 50 MB |
| `file_scanner` | `structural` | `structural` 或 `external` |

生产启动守卫：若 `is_production` 且未配置真实 S3 凭据或 scanner 仍为 `structural`，启动失败或明确标记不满足生产基线；本任务先实现“生产缺少配置时启动失败”，具体异常类型与 SPEC-02 配置守卫一致。

## 10. 测试策略

- `tests/unit/test_doc_storage.py`：对象键生成、内存适配器、预签名 URL 形状、对象不存在。
- `tests/unit/test_doc_validation.py`：PDF/PNG/JPEG/DOCX/XLSX 嗅探、伪装扩展名、HTML/SVG/EXE 拒绝、大小上限、SHA-256 格式、DOCX 宏拒绝、压缩炸弹阈值。
- `tests/api/test_attachments.py`：
  - 创建意图 201、权限 403、跨组织 403；
  - 完成确认成功、重复 complete 幂等、哈希不匹配 409、类型不符 422、超限 413、对象缺失 409；
  - 元数据 200、他人未绑定附件 404、无权限 403；
  - 审计写入断言（内存 sink）。
- `tests/integration/test_doc_migration.py`：空库 `upgrade head`、`downgrade -1`、再升级；CHECK/唯一约束。
- 全部使用 `CAIGOU_TEST_DATABASE_URL`；无数据库时自动跳过，不影响单元测试。

## 11. 与后续任务的接口

- T04-02 新增 `doc.attachment_link`，通过 `DocService.ensure_readable(principal, attachment)` 复用对象级授权。
- T04-03 直接查询 `audit.audit_event`；本任务写入的事件字段满足 AC-010 的材料/状态追溯最小集合。
- T04-04 前端只依赖本任务 API 和 T04-02 的下载 API。

## 12. 风险与决策

| 编号 | 决策 | 理由 |
| --- | --- | --- |
| D-01 | 使用 boto3 + MinIO，不引入 aioboto3 | 减少依赖复杂度；上传/下载/HEAD 频率低，`to_thread` 足够 |
| D-02 | 默认 `StructuralFileScanner` 返回 CLEAN | 本地无杀毒引擎；明确 engine 名称，生产替换，不伪造病毒扫描 |
| D-03 | 完成确认服务端读取对象计算哈希 | 不信任客户端声明；50 MB 上限使内存/流式成本可控 |
| D-04 | 本任务不创建 `attachment_link` | 保持任务单能力、单分支、单 PR |
| D-05 | 审计复用 `audit.audit_event` | 已存在且符合追加写模型；不重复建表 |
| D-06 | 管理员不授予附件业务权限 | 遵守 SPEC-02 BR-03“管理员默认不能访问业务数据” |

残余风险：

- 生产杀毒引擎、KMS、对象版本化未接入，需在 SPEC-20 前完成。
- 同步读取 50 MB 对象会占用工作线程和内存；后续可改为流式临时文件。
- 未实现上传意图过期清理；残留 `PENDING` 记录需后续任务处理。
