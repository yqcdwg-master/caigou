# SPEC-04 附件与审计

| 项目 | 内容 |
| --- | --- |
| Spec 编号 | SPEC-04 |
| 状态 | DONE（已合入 `main`：PR #9～#12，最终 `90e9e4d`） |
| 负责人 | Codex（开发经理） |
| 目标完成日 | 2026-12-20 |
| 预计人日 | 5.0，必须小于等于 10 |
| 上游任务 | E01-05、E11-03 部分 |
| 依赖 Spec | SPEC-02（已完成） |
| 被依赖 Spec | SPEC-05、SPEC-08、SPEC-11、SPEC-13、SPEC-14、SPEC-17 |
| 覆盖 AC/NFR | NFR-004、NFR-009、AC-010、REQ-AUD-001、REQ-PR-005 |

## 1. 结果

完成后：

- 任何已认证用户可以通过“创建上传意图 → 对象存储直传 → 确认完成”的流程安全上传文件；数据库只保存元数据、对象键和 SHA-256，附件正文不进入业务库。
- 服务端在确认完成时校验文件大小、MIME 类型、文件头和 SHA-256；不合法文件进入 `REJECTED`，不进入可绑定状态。
- 附件经过扫描/校验后进入 `CLEAN` 才允许绑定业务对象；扫描发现恶意内容进入 `INFECTED`，禁止访问和绑定。
- 附件元数据可查询；未授权用户无法读取元数据、获取下载地址或下载文件；越权返回 404，不泄露对象存在性。
- 已绑定业务对象的附件可以通过短期签名 URL 下载；每次下载都重新做对象级权限校验；撤销后的附件不能继续下载。
- 审计用户和管理员可以按案件/单据、操作人、动作和时间范围查询审计事件，并导出指定范围的审计记录；导出行为本身进入审计。
- 审计事件只追加，不允许业务代码更新或删除；附件上传完成、扫描结果、绑定、下载授权、下载拒绝和撤销均进入审计。

本 Spec 交付附件平台与审计查询能力，不交付采购申请、材料审核、报价导入等具体业务页面和业务状态机。

## 2. 范围

- `doc` schema 迁移、附件元数据、附件与业务对象关联、扫描结果记录。
- 对象存储适配器：S3 兼容对象存储（本地 MinIO）以及测试用内存/临时目录实现；对象键由服务端生成。
- 上传意图 API、上传完成确认、附件元数据查询。
- 文件校验：字节数、声明 MIME、文件头嗅探、SHA-256 比对、允许/禁止格式、单文件大小上限。
- 扫描流水线：可插拔扫描接口，默认实现执行文件头/结构校验并把结果写入 `doc.file_scan`；外部杀毒引擎作为配置项接入。
- 附件与业务对象关联、不可变规则、撤销（`REVOKED`）和下载授权。
- 短期下载 URL、下载准入校验和下载审计。
- 审计查询 API：按案件/单据、操作人、动作、时间范围过滤，游标分页。
- 审计导出：有界同步 CSV 导出（行数上限可配置），导出内容不含附件正文。
- 权限注册：`attachment:create`、`attachment:read`、`attachment:download`、`attachment:revoke`、`audit:read`、`audit:export`。
- 前端可复用附件上传/列表组件，以及审计查询页面（筛选、分页、导出）。
- 单元、集成、API、前端测试与验收证据。

## 3. 非目标

- 不实现采购申请、材料审核、报价、授标、订单、验收和财务业务表或页面；业务方通过 `attachment_link` 和主体授权接口接入。
- 不实现通用异步导出任务、导出 Worker、对象存储生命周期策略；`SPEC-17` 负责通用异步导出与查询模型。
- 不接入真实公司杀毒引擎、KMS、对象存储生产凭据；本 Spec 提供适配接口和本地可用实现。
- 不实现附件全文检索、OCR、预览、在线编辑或文件转换。
- 不实现法律保留、档案保留期自动清理和对象存储对账任务；只保留状态和设计接口。
- 不修改 SPEC-02 已应用的 IAM 迁移，不修改 `20261212_0001`、`0002`、`0003`。
- 不实现文件去重后的跨组织复用授权；相同 SHA-256 允许复用对象内容，但每个附件保留独立元数据和权限关系。
- 不在本 Spec 改变业务单据状态、通知和 Outbox 规则。

## 4. 业务规则

| 编号 | 规则 | 来源 |
| --- | --- | --- |
| BR-01 | 附件正文保存在对象存储，数据库只保存元数据、对象键和 SHA-256。 | NFR-004 |
| BR-02 | 客户端不能指定 bucket、对象键、ACL 或公开访问策略；对象键由服务端按组织、年月和附件 ID 生成。 | docs/06 §8.1 |
| BR-03 | 业务提交只接受 `CLEAN` 且属于当前组织、当前用户可用的附件；未就绪返回 `FILE_NOT_READY`。 | docs/06 §8.2 |
| BR-04 | 文件类型以文件头嗅探为准，不信任扩展名和浏览器声明的 Content-Type；禁止 HTML、SVG、脚本、可执行文件和宏文档。 | docs/06 §8.3 |
| BR-05 | 每次下载都必须校验用户状态、业务对象读权限和数据范围、附件状态；案件关闭后仍允许有权限的只读访问。 | docs/06 §8.4、NFR-001 |
| BR-06 | 签名下载 URL 默认 5 分钟有效；下载响应强制 `Content-Disposition: attachment` 和 `nosniff`。 | docs/06 §8.3、§8.4 |
| BR-07 | 业务对象提交、审核、发布、锁定、关闭后，相关附件关联不可变；替换文件必须新建附件，不覆盖原对象或哈希。 | docs/06 §8.5 |
| BR-08 | 文件删除采用 `REVOKED`，保留元数据和审计，不物理删除数据库记录。 | NFR-007、docs/06 §8.5 |
| BR-09 | 审计事件只追加，不允许更新或删除；关键字段变更记录前后值、操作人、时间、来源单据和原因。 | REQ-AUD-001、BR-017、docs/06 §4.6 |
| BR-10 | 审计导出只能包含请求者有权查看的记录，导出行为本身写入审计；导出不含附件正文，只列附件 ID、文件名、哈希和访问记录。 | NFR-009、AC-010、docs/06 §7.4 |
| BR-11 | 越权读取附件、附件元数据或审计记录返回 404 或 403，不泄露对象存在性；拒绝访问写入安全审计。 | AC-007、docs/06 §7.6 |
| BR-12 | 日志和审计不得记录完整令牌、密码、身份证号、银行账号和文件正文。 | docs/06 §13.6 |

## 5. 数据变化

本节为需求边界；字段、约束、索引和 revision 名称由 TL 在 `design.md` 中确认。

| 项 | 内容 |
| --- | --- |
| 新增 schema | `doc` |
| 新增表 | `doc.attachment`、`doc.attachment_link`、`doc.file_scan` |
| 复用表 | `audit.audit_event`（已存在，追加查询索引；禁止更新/删除由应用层和数据库约束保证） |
| 关键唯一键 | 附件对象键唯一；`attachment_link` 对同一 `(attachment_id, subject_type, subject_id, file_role)` 唯一 |
| 关键约束 | 状态使用 `varchar + CHECK`；`size_bytes > 0`；`sha256` 64 位十六进制；外键限制删除 |
| Alembic | 新增 revision，`down_revision` 指向 `20261212_0003`；不得修改 `0001`、`0002`、`0003` |
| 历史数据 | 无生产附件数据；开发环境通过 MinIO 初始化和测试夹具准备对象 |
| 回滚 | 按外键逆序删除 `doc` 表；`audit.audit_event` 不删除，新增索引可回退 |

待 TL 确认：

- 本地对象存储使用 MinIO 容器的具体版本、bucket 初始化和签名方式。
- 扫描接口的默认实现边界：结构校验算不算 `CLEAN`，生产如何接入真实杀毒引擎。
- 审计导出的同步上限和 CSV 字段集合。

## 6. API 变化

已批准技术基线中的候选入口：

| 方法 | 路径 | 说明 | 幂等 |
| --- | --- | --- | --- |
| `POST` | `/api/v1/attachments/upload-intents` | 创建上传意图和短期签名 URL | 否 |
| `POST` | `/api/v1/attachments/{id}/complete` | 确认上传完成，触发校验和扫描 | 是 |
| `GET` | `/api/v1/attachments/{id}` | 文件元数据、扫描状态和关联对象 | 是 |
| `POST` | `/api/v1/attachments/{id}/download-url` | 授权后签发短期下载 URL | 否 |
| `POST` | `/api/v1/attachments/{id}/links` | 绑定业务对象（内部/后续业务 Spec 使用） | 是 |
| `POST` | `/api/v1/attachments/{id}/revoke` | 撤销附件访问 | 是 |
| `GET` | `/api/v1/audit-events` | 按案件、单据、用户、动作和时间查询 | 是 |
| `GET` | `/api/v1/audit-events/export` | 导出有界审计 CSV | 否 |

错误码：

- `VALIDATION_FAILED`
- `ATTACHMENT_NOT_FOUND`
- `ATTACHMENT_NOT_READY`
- `ATTACHMENT_HASH_MISMATCH`
- `ATTACHMENT_TYPE_NOT_ALLOWED`
- `ATTACHMENT_TOO_LARGE`
- `ATTACHMENT_REVOKED`
- `ATTACHMENT_LINK_IMMUTABLE`
- `EXPORT_TOO_LARGE`

## 7. 权限与数据范围

| 动作 | 角色 | 数据范围 | 额外限制 |
| --- | --- | --- | --- |
| 创建上传意图 | 有 `attachment:create` 的采购相关角色 | 当前组织 | 只能为本人可访问的业务上下文上传 |
| 读取附件元数据 | 有 `attachment:read` 且对关联业务对象有读权限 | 关联对象范围 | 未绑定业务对象的附件仅创建人可读 |
| 下载附件 | 有 `attachment:download` 且对关联业务对象有读权限 | 关联对象范围 | 附件必须 `CLEAN` 且未撤销 |
| 撤销附件 | 有 `attachment:revoke` 的管理员 | 授权范围 | 不可撤销已不可变的历史关联 |
| 查询审计 | 有 `audit:read` 的审计用户/管理员 | `ALL_AUDIT` 或关联范围 | 不接受客户端扩大范围 |
| 导出审计 | 有 `audit:export` 的审计用户/管理员 | 与查询相同 | 导出行为写审计 |

页面动作只能来自 `/me.allowedActions`；隐藏按钮不是安全控制。

## 8. 审计、事件与通知

- 审计动作：`attachment.upload_intent_created`、`attachment.upload_completed`、`attachment.scan_finished`、`attachment.linked`、`attachment.download_authorized`、`attachment.download_denied`、`attachment.revoked`、`audit.exported`、`audit.access_denied`。
- 案件事件：本 Spec 不创建业务案件事件；业务 Spec 绑定附件时自行写案件事件。
- Outbox 事件：本 Spec 不新增 Outbox；扫描可作为同步校验或后续 Worker 接入点。
- 通知：无。

## 9. 文件与模块

- 后端：`platform/doc/`、`platform/audit/`、`api/attachments.py`、`api/audit_events.py`、权限注册、配置项。
- 前端：`shared/ui/AttachmentUploader`、`shared/ui/AttachmentList`、`shared/api/attachments.ts`、`shared/api/auditEvents.ts`、`app/pages/AuditEventsPage.tsx`。
- 数据库：`doc` schema 迁移、`audit` 查询索引迁移。
- 测试：后端单元/集成/API，前端组件/页面测试。
- 文档：本 Spec、`tasks.md`、交付目录、README。

## 10. 验收场景

### AC-01 上传意图与完成确认

```text
Given 已登录用户具备附件上传动作
When 创建上传意图并通过签名 URL 上传文件，再确认完成
Then 返回附件元数据，SHA-256 与客户端声明一致，状态从 UPLOADED 进入 CLEAN
And 数据库只保存元数据、对象键和哈希，不保存文件正文
```

### AC-02 非法文件被拒绝

```text
Given 上传内容字节数与声明不一致、哈希不匹配、类型不在允许列表或超过大小上限
When 确认完成
Then 返回明确错误，附件进入 REJECTED 或保持不可绑定状态
And 不产生可被业务绑定的 CLEAN 附件
```

### AC-03 越权读取和下载被拒绝

```text
Given 用户没有附件读取/下载动作，或对关联业务对象无读权限
When 查询附件元数据或请求下载地址
Then 返回 403/404，不返回对象键或可下载地址
And 拒绝行为写入安全审计
```

### AC-04 扫描与撤销

```text
Given 附件已完成校验并进入 CLEAN
When 扫描结果为 INFECTED 或管理员撤销附件
Then 附件不能下载或绑定，元数据保留，审计记录可查询
```

### AC-05 绑定与不可变

```text
Given 附件已被绑定到不可变业务对象
When 尝试撤销、替换或重复绑定到冲突角色
Then 操作被拒绝，原附件关系和哈希保持不变
```

### AC-06 审计查询

```text
Given 审计用户具备 audit:read
When 按单据、操作人、动作和时间范围查询
Then 返回按时间倒序的游标分页结果，越权范围不可见
And 结果包含前后值、操作人、时间和来源单据
```

### AC-07 审计导出

```text
Given 审计用户具备 audit:export 且筛选范围内存在审计记录
When 导出
Then 返回 CSV，内容不包含附件正文
And 导出行为本身产生审计事件
```

## 11. 测试计划

- 单元测试：文件头嗅探、哈希、状态机、对象键生成、权限谓词、CSV 序列化。
- 集成测试：迁移升级/回退、唯一约束、附件状态迁移、审计只追加、对象存储适配器。
- API 测试：上传意图、完成确认、元数据、下载授权、绑定、撤销、审计查询/导出、权限负例。
- 前端测试：上传组件状态机、错误提示、审计页筛选/分页/导出、权限门禁。
- E2E：本 Spec 不依赖业务页面；用测试夹具模拟业务对象授权接口。
- 权限负例：无动作、跨组织、未绑定附件他人读取、撤销后下载、审计范围外。
- 并发/幂等：重复 `complete`、重复 `link`、并发撤销与下载。

## 12. 迁移、回滚和兼容

- 升级步骤：`alembic upgrade head` 创建 `doc` schema 和表；启动时校验对象存储配置；初始化 bucket（开发环境）。
- 回滚或前滚方案：`alembic downgrade` 按外键逆序删除 `doc` 表和新增索引；对象存储对象保留，由后续清理任务处理。
- 历史数据兼容：`audit.audit_event` 已有数据不受影响；新增索引可在线创建。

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

最终证据（2026-12-14，交付 `T04-01`～`T04-03` 与 `SPEC-04-01`，PR #9～#12，最终 `90e9e4d`）：

- 后端：Ruff、mypy 通过；全量 `pytest` 260 passed、1 optional skipped；MinIO 显式冒烟 1 passed。
- 迁移：真实 PostgreSQL 完成 `0006 → 0005 → 0006` 往返。
- 前端：`pnpm lint`、`pnpm typecheck`、`pnpm test`、`pnpm build` 全部通过；31 个测试文件、182 个测试通过。
- 链路验收：上传意图 → 直传 → 完成确认 → 绑定 → 下载授权 → 撤销 → 撤销后拒绝；审计查询与 CSV 导出不含正文；AC-01～AC-10 全部通过，见 [`docs/delivery/SPEC-04-01/test-report.md`](../../delivery/SPEC-04-01/test-report.md)。
- 发布：`dry-run`；`release.md` 记录发布步骤与回滚方案。
- 遗留事项：真实杀毒引擎、生产对象存储凭据、通用异步导出；由后续 Spec 或运维接入。
