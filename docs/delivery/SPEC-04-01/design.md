# SPEC-04-01 附件组件、审计页面与集成验收 技术方案

| 项目 | 内容 |
| --- | --- |
| 交付编号 | SPEC-04-01 |
| Revision | 1 |
| 阶段 | 技术设计（design） |
| 角色 | TL |
| 状态 | 待用户 `确认技术方案` |
| 日期 | 2026-12-13 |
| 基线 | `88b350d701a8489bcab04be8b0b962774390dbbc` |
| 依赖 | T04-01、T04-02、T04-03 |

## 1. 方案概述

本交付在现有前端应用中增加三类可观察能力。

- `AttachmentUploader` 完成浏览器端 SHA-256、创建上传意图、直传对象存储和确认上传。
- `AttachmentList` 展示附件元数据，并通过服务端授权换取短期下载地址。
- `AuditEventsPage` 提供组合筛选、游标分页、前后值查看和当前筛选结果 CSV 导出。

后端上传、绑定、下载授权、撤销、审计查询和导出接口已经合入 `main`。本方案不新增后端
业务接口、不修改 Alembic revision，也不改变后端权限或数据范围。T04-05 增加跨模块 API
工作流测试、可选真实 MinIO 冒烟和可复核的验收文档。

## 2. 备选方案与取舍

| 方案 | 优点 | 问题 | 结论 |
| --- | --- | --- | --- |
| 通用附件管理页直接承载上传、列表、绑定和撤销 | 用户入口集中 | 需要业务对象选择器，会引入本 Spec 明确排除的业务页面 | 不采用 |
| 可复用组件加独立审计页 | 边界清晰，可嵌入后续业务页面，覆盖当前必需能力 | 组件调用方必须提供业务上下文 | 采用 |
| 浏览器把文件提交到业务后端再转存 | 前端实现简单 | 违反已批准的对象存储直传和短期上传 URL 设计 | 不采用 |
| 审计导出先落异步任务 | 可处理大范围导出 | 属于 SPEC-17，当前 API 已实现有界同步 CSV | 不采用 |

## 3. 数据模型与迁移

- 不新增或修改数据库表、索引和 Alembic revision。
- 现有 `doc.attachment`、`doc.attachment_link`、`doc.file_scan` 和
  `audit.audit_event` 作为唯一数据来源。
- T04-05 只验证现有迁移从空库升级到 head、回退一步和再次升级，不修改已应用迁移。
- 浏览器不持久化附件或审计数据。令牌继续由现有 OIDC 会话层保存于 `sessionStorage`。

## 4. API 契约

### 4.1 附件

前端复用已有 camelCase JSON。

```text
POST /api/v1/attachments/upload-intents
Content-Type: application/json

{
  "fileName": string,
  "contentType": string,
  "sizeBytes": number,
  "sha256": string,
  "orgId": string | null
}
```

```text
Attachment {
  id: string
  orgId: string
  fileName: string
  contentType: string
  sizeBytes: number
  sha256: string
  uploadStatus: "PENDING" | "UPLOADED" | "REJECTED" | "REVOKED" | string
  scanStatus: string
  version: number
  createdBy: string | null
  createdAt: string
  completedAt: string | null
  uploadUrl: string | null
  uploadExpiresAt: string | null
}
```

拿到 `uploadUrl` 后，浏览器直接执行。

```text
PUT <uploadUrl>
Content-Type: <file.type>
Body: File
```

该请求不附加业务 API 的 `Authorization` 和 `X-Trace-Id`。成功后调用
`POST /api/v1/attachments/{id}/complete`，确认响应中的 `uploadStatus` 和
`scanStatus`。

```text
POST /api/v1/attachments/{id}/download-url
{
  "subjectType": string | null,
  "subjectId": string | null
}

{
  "downloadUrl": string,
  "expiresAt": string,
  "fileName": string,
  "contentType": string,
  "sha256": string
}
```

未绑定附件由调用方省略 subject。已绑定附件必须由调用方传入与列表上下文一致的
`subjectType` 和 `subjectId`。后端仍是授权与数据范围判断的权威。

### 4.2 审计查询

```text
GET /api/v1/audit-events
  ?aggregateType=&aggregateId=&actorId=&action=
  &occurredFrom=&occurredTo=&limit=&cursor=
```

空筛选项不进入查询字符串。时间值使用 ISO 8601 UTC 字符串。成功响应如下。

```text
{
  "data": AuditEvent[],
  "page": { "nextCursor": string | null }
}

AuditEvent {
  id: string
  traceId: string
  actorId: string | null
  action: string
  aggregateType: string
  aggregateId: string
  beforeJson: object | null
  afterJson: object | null
  reason: string | null
  ipAddress: string | null
  occurredAt: string
}
```

### 4.3 审计导出

`GET /api/v1/audit-events/export` 复用查询筛选项，不接受客户端游标和行数覆盖。
成功响应为 `text/csv`，浏览器从 `Content-Disposition` 获取文件名，缺少文件名时使用
`audit-events.csv`。`403`、`422 EXPORT_TOO_LARGE` 和网络错误按现有 Problem Details
显示，不下载空文件。

## 5. 权限、数据范围与错误

| 界面动作 | 权限门禁来源 | 后端仍是权威 |
| --- | --- | --- |
| 显示附件上传控件 | `/me.allowedActions` 含 `attachment:create` | 上传意图和完成接口再次校验 |
| 显示附件下载按钮 | `/me.allowedActions` 含 `attachment:download` | 下载地址接口再次校验附件和业务对象 |
| 显示审计菜单和允许打开页面 | `/me.allowedActions` 含 `audit:read` | 查询接口再次校验 `ALL_AUDIT` 或授权范围 |
| 显示审计导出按钮 | `/me.allowedActions` 含 `audit:export` | 导出接口校验权限、范围和行数上限 |

不得依据角色代码、角色名称或组织名称推断动作。直接访问无权限路由由现有
`RequireAction` 阻止。服务端 `403`、`404`、`409`、`413`、`422`、`503` 都由
`ProblemAlert` 显示 `code`、`detail` 和 `traceId`。

重要错误行为如下。

| 场景 | 前端行为 |
| --- | --- |
| 上传意图、完成确认或下载被拒绝 | 退出加载状态、保留已选文件名、显示 Problem Details、允许重试 |
| 文件哈希计算失败 | 不创建上传意图，显示本地错误 |
| 签名上传失败 | 不调用完成确认，显示重试提示 |
| 导出超限或非法筛选 | 保留当前查询结果，显示 `EXPORT_TOO_LARGE` 或 `VALIDATION_FAILED` |
| 非法游标 | 显示错误，保留筛选条件，用户可重新查询 |

## 6. 前端模块与状态

### 6.1 类型化 API client

新增 `frontend/src/shared/api/attachments.ts`。

- 导出附件、上传意图、下载授权类型。
- `createUploadIntent`、`completeUpload`、`getAttachment`、`createDownloadUrl`。
- `uploadFileToSignedUrl` 使用原始 `fetch` 上传，不经过业务 API 授权头。
- `sha256File` 使用 `crypto.subtle.digest("SHA-256", await file.arrayBuffer())`。

新增 `frontend/src/shared/api/auditEvents.ts`。

- 导出审计事件、筛选和分页类型。
- `listAuditEvents` 通过 `apiRequest` 获取 JSON。
- `exportAuditEvents` 通过新增的 `apiBlobRequest` 获取 CSV 与响应头，错误使用现有
  `parseProblemResponse` 转成 `ApiError`。

现有 `client.ts` 提取共享请求执行逻辑，同时保留 `apiRequest` 行为，并增加
`apiBlobRequest`。两者共享 base URL、鉴权、trace ID、超时、401 会话清理和错误解析。

### 6.2 AttachmentUploader

新增 `frontend/src/shared/ui/AttachmentUploader.tsx`。

```text
Props {
  orgId?: string
  disabled?: boolean
  onCompleted?: (attachment: Attachment) => void
}
```

组件从 `useSession` 读取动作。无 `attachment:create` 时不渲染上传控件。状态机为

```text
idle -> hashing -> intent -> uploading -> confirming -> complete
                                               \-> error
```

同一时刻只允许一个上传。选择新文件会清理上一轮错误。成功后展示文件名、大小、扫描状态和
色盲友好的文字标签，并调用 `onCompleted`。错误处理不清空已选文件和可操作区域。

### 6.3 AttachmentList

新增 `frontend/src/shared/ui/AttachmentList.tsx`。

```text
Props {
  attachments: readonly Attachment[]
  subject?: { type: string; id: string }
  onDownloadError?: (error: ApiError) => void
}
```

- 使用无排序、无本地分页的表格展示文件名、大小、上传状态、扫描状态和创建时间。
- 无 `attachment:download` 时不渲染下载按钮。
- 下载先调用授权接口。成功后创建临时 `<a download>` 导航到短期 URL，并立即移除节点。
- 不把签名 URL、完整 trace payload 或对象键写入状态持久层和日志。

### 6.4 AuditEventsPage

新增 `frontend/src/app/pages/AuditEventsPage.tsx`，路由为 `/audit/events`。

- 导航项标签为“审计记录”，`requiredAction = "audit:read"`。
- 筛选表单包含业务对象类型、对象 ID、操作人 ID、动作、开始时间和结束时间。
- “查询”把表单值应用为查询条件并重置游标。“重置”恢复无筛选条件。
- React Query key 包含已应用筛选和当前游标。
- 游标历史栈支持返回上一页。下一页使用服务端 `nextCursor`，没有下一页时禁用。
- 当前已应用的查询结果用于导出，导出不读取尚未提交的表单值。
- `beforeJson`、`afterJson` 在表格中展示为有最大高度的只读 JSON 文本，完整内容可通过
  详情抽屉查看。
- 页面不实现本地数据范围过滤。`403` 和 `404` 直接显示服务端结果。

## 7. 并发、幂等与安全

- 上传状态机用同步 `submitting` 防护，避免双击创建两个意图。
- 完成确认沿用后端幂等语义。完成失败不自动无限重试，用户可手动重试。
- 查询请求由 React Query 取消或忽略旧 key 的展示结果，不把旧筛选结果覆盖到新筛选。
- 翻页只使用服务端游标，不从时间字段计算下一游标。
- 所有业务请求继续由现有 client 自动附加 OIDC token。令牌不写入浏览器持久存储，
  不记录到控制台或测试快照。
- 对象存储直传请求不带业务 token。签名 URL 不在成功提示、README、测试报告或审计中输出。
- CSV 下载只消费服务端内容，不拼接或补全审计记录。

## 8. 模块边界与实现拆分

| 子任务 | 允许路径 | 预计文件数 | 独立结果 |
| --- | --- | --- | --- |
| T04-04a | `frontend/src/shared/api/client.ts`、`attachments.ts` 及测试，`shared/ui/Attachment*` 及测试 | 8 | 上传和下载组件可用 |
| T04-04b | `frontend/src/shared/api/auditEvents.ts` 及测试，`AuditEventsPage`、router、navigation 及测试 | 9 | 审计查询、翻页和导出页面可用 |
| T04-05a | `backend/tests/api/test_spec04_workflow.py`、`frontend/src/test/` 必要 fixtures、Spec/tasks | 4 | AC-01～07 端到端自动化证据 |
| T04-05b | `backend/tests/api/test_spec04_minio_smoke.py`、README、Spec/tasks、交付测试与发布材料 | 6 | 真实 PostgreSQL、MinIO 和全量回归证据 |

Dev 可以分次提交 T04-04a 和 T04-04b，但使用同一分支和 PR。T04-05 在 TL 审查
T04-04 后执行。

## 9. 测试策略

### 9.1 前端单元与组件

- `attachments.ts` 测试成功响应、camelCase、上传头、哈希和 Problem Details。
- `auditEvents.ts` 测试空参数省略、查询参数、CSV 文件名和 403/422 错误。
- `apiBlobRequest` 测试不尝试 JSON 解析、共享鉴权/超时/401 行为。
- `AttachmentUploader` 测试无权限隐藏、成功状态顺序、哈希/直传/确认失败、双击阻断和重试。
- `AttachmentList` 测试权限、状态展示、授权后锚点下载和错误回调。
- `AuditEventsPage` 测试无权限路由、筛选参数、倒序结果、下一页/上一页、重置、
  导出按钮门禁、当前筛选导出、错误和空状态。
- 导航测试验证审计项和 `audit:read`。

组件测试使用 MSW 和现有 OIDC mock，不固定 `sleep`，以查询完成、按钮状态和请求记录
为断言依据。单文件目标低于 10 秒。

### 9.2 后端工作流

新增 API 测试，以现有真实 PostgreSQL 夹具和内存储存替身执行以下链路。

1. 创建上传意图并上传合法 PDF。
2. 完成确认进入 `CLEAN`。
3. 使用测试 `SubjectAuthorizer` 绑定业务对象。
4. 获取下载地址并验证业务读权限。
5. 审计用户查询上传、绑定、下载和撤销事件。
6. 撤销后下载和绑定返回预期错误。
7. 无动作返回 `403`，跨组织对象保持隐藏。
8. 导出当前范围 CSV，断言不含正文、签名 URL 或凭证，并产生 `audit.exported`。

现有上传、绑定、审计专项测试继续保留，工作流测试只补集成缺口，不复制全部负例。

### 9.3 真实 MinIO 冒烟

新增可选 API 测试，仅在以下环境同时满足时收集执行。

```text
CAIGOU_S3_SMOKE=1
CAIGOU_S3_ENDPOINT_URL=http://localhost:9000
CAIGOU_S3_BUCKET=caigou-attachments
CAIGOU_S3_ACCESS_KEY_ID=caigou
CAIGOU_S3_SECRET_ACCESS_KEY=<local development value>
```

测试把 `get_object_storage` 覆盖为真实 `S3ObjectStorage`，使用测试 PostgreSQL 完成上传意图、
预签名 PUT、服务端 HEAD/读取、完成确认、预签名 GET、授权下载和撤销。最终删除测试对象。
该测试默认跳过，T04-05 QA 在本地 MinIO 可用时必须显式执行并记录，不能用内存替身代替。

### 9.4 质量门禁

定向门禁按以下顺序执行。

```bash
cd backend
uv run ruff check .
uv run mypy src
uv run pytest tests/api/test_attachments.py \
  tests/api/test_attachment_links.py tests/api/test_audit_events.py \
  tests/api/test_spec04_workflow.py

cd ../frontend
pnpm lint
pnpm typecheck
pnpm test Attachment AuditEvents navigation allowedActions
```

全量门禁。

```bash
cd backend
CAIGOU_TEST_DATABASE_URL=postgresql+asyncpg://caigou:caigou@localhost:5432/caigou_test \
  uv run pytest

cd ../frontend
pnpm test
pnpm build
```

迁移演练在本地 PostgreSQL 上执行 `upgrade head -> downgrade -1 -> upgrade head`，
并由现有 CI 从空库验证 `downgrade base -> upgrade head`。

## 10. CI 与稳定性

- 无新增网络依赖进入常规 CI。真实 MinIO 测试采用显式环境门禁，避免命名 CI runner 的偶发失败。
- Antd DatePicker 测试只操作可确定控件，不在动画、tooltip 或固定延时上做断言。
- 上传测试拦截签名 URL 请求并等待确认 API 请求，使用同步状态阻断验证双击。
- 不在测试中输出真实签名 URL。MSW 固定 URL 只用于断言请求存在。
- 新增 frontend 测试必须进入现有 `pnpm test` 全量套件。
- 任何 flaky 现象先修复确定性，不通过重跑、放宽超时或跳过用例解决。

## 11. 发布、回滚与兼容

- 前端 API 依赖均为已合并后端接口，不要求数据库和对象存储配置变化。
- 发布顺序为后端现有 head 就绪、执行迁移检查、部署前端、按发布清单做 dry-run。
- 前端回滚只撤回新增页面和组件，不影响已写入的附件、审计数据或对象存储。
- 后端版本回滚沿用 T04-01～T04-03 的发布清单。对象存储对象不因前端回滚删除。
- 兼容性风险低于新增 API 方案，因为本交付不改变现有响应结构或数据模型。
- 本轮不执行真实生产部署或生产数据操作。

## 12. 风险与未决问题

| 风险 | 级别 | 处理 |
| --- | --- | --- |
| MinIO 镜像拉取或端口不可用 | 中 | QA 早期启动，记录 Docker 错误。不能完成时任务保持 QA/发布阻塞，不伪造通过 |
| 签名上传的浏览器 CORS | 中 | 本地 MinIO 已允许默认 S3 请求；真实冒烟立即验证 PUT，前端错误展示覆盖失败 |
| 大段前后 JSON 破坏表格 | 低 | 表格截断，详情抽屉展示只读完整文本 |
| CSV 头部文件名兼容 | 低 | 解析 `filename*` 和普通 `filename`，均缺失时使用固定名 |
| 接口限值变化导致页面分页假设失效 | 低 | 只依赖 `nextCursor`，不根据页面行数推测是否还有下一页 |

技术方案无未决问题。需要改变业务范围、AC 或技术边界时提升 Revision 并重新确认。
